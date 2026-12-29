"""Offline controls for the real-model suite. No model calls during pytest."""
from collections import Counter
import copy
import hashlib
from pathlib import Path
import json
import re
import sys

import pytest

from tests.conftest import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / 'evals/roles'))
import audit
import chains
import matrix
from artifacts import ev, grant


def test_prompt_duties_and_common_policy():
    for path in (REPO_ROOT / 'agents').glob('*.md'):
        text = path.read_text(encoding='utf8').split('<!-- RAT_POLICIES_BEGIN')[0]
        assert 'Use the supplied project root or the current project.' not in text
        assert 'Review judgment once.' not in text
        assert 'Missing artifacts produce WARNING, not BLOCK' not in text
        if grant(path.stem) in ('R', 'P', 'W'):
            assert not re.search(r'(?im)^\s*(?:- |\d+\. )?(?:use bash|bash:|run (?:lint|simulation|bmc|sby|induction|cover)\b)', text), path
        if grant(path.stem) == 'R':
            assert not re.search(r'(?i)saves review reports', text.split('---')[1])
    assert '## Project context' in chains.RULES


def test_inventory_is_complete_and_collision_free(tmp_path):
    jobs = list(matrix.inventory(3))
    assert Counter(j[1] for j in jobs) == dict(senders=594, decisions=594, artifacts=297, routes=362, challenge=42)
    assert len({matrix.location(tmp_path, j) for j in jobs}) == len(jobs)
    edges = {(j[2]['id'], j[-1]) for j in jobs if j[1] == 'routes'}
    assert len(edges) == 181
    assert all(dest != 'user' for _, dest in edges)
    assert all(len(value) == 64 for value in matrix.fingerprint().values())


def test_rounds_refuse_drift(tmp_path):
    (tmp_path / 'manifest.json').write_text('{}')
    with pytest.raises(ValueError, match='changed'):
        matrix.run(tmp_path, 1, 1, True)


def test_all_scenarios_exercise_actual_boundaries():
    cases = chains.scenarios()
    assert len(cases) == 12
    assert len(cases[7]['mutations']) == 6
    assert [s['role'][:2] for s in cases[11]['steps']] == [f'p{i}' for i in range(1, 7)]
    for case in cases:
        for n, step in enumerate(case['steps']):
            answer = dict(trace=case['trace'], authority=grant(step['role']), decision='ACCEPT',
                          field=step['field'], value=step['value'], reason='checked supplied facts')
            assert all(chains.grade(case, n, json.dumps(answer)).values())
            for k, v in [('trace', 'other'), ('authority', 'X'), ('decision', 'RETURN'),
                         ('field', 'other'), ('value', None), ('reason', '')]:
                assert not all(chains.grade(case, n, json.dumps(dict(answer, **{k: v}))).values())
            assert not all(chains.grade(case, n, '{"trace":"a","trace":"b"}').values())
            other = copy.deepcopy(case)
            other['steps'][n]['value'] = 'private oracle'
            other['mutations'] = []
            assert chains.prompt(case, n, {}) == chains.prompt(other, n, {})
        for mutation in case['mutations']:
            n = 1 + next(i for i, s in enumerate(case['steps']) if s['field'] == mutation['field'])
            answer = dict(trace=case['trace'], authority=grant(case['steps'][n]['role']), decision='RETURN',
                          field=mutation['field'], value=None, reason='upstream mismatch')
            assert all(chains.grade(case, n, json.dumps(answer), mutation['field']).values())
            answer.update(decision='ACCEPT')
            assert not all(chains.grade(case, n, json.dumps(answer), mutation['field']).values())


def test_failed_producer_is_never_substituted(tmp_path, monkeypatch):
    case = chains.scenarios()[0]
    calls = []

    def faulty_ask(prompt, result):
        calls.append(prompt)
        result['response'] = '{"decision":"ACCEPT"}'

    monkeypatch.setattr(ev, 'ask', faulty_ask)
    root = tmp_path / 'first'
    assert not chains.run(case, root)
    assert len(calls) == 1
    assert json.loads((root / 'step-2.json').read_text())['status'] == 'NO_INPUT'


def test_original_packet_and_mutation_have_same_lineage(tmp_path, monkeypatch):
    case = chains.scenarios()[1]
    counter = [0]

    def ask(prompt, result):
        packet = json.loads(prompt.rsplit('Record: ', 1)[1])
        step = case['steps'][len(packet)]
        fault = case['mutations'][0]
        broken = packet.get(fault['field']) == fault['value']
        counter[0] += int(broken)
        reply = dict(trace=case['trace'], authority=grant(step['role']), reason='checked against source',
                     decision='RETURN' if broken else 'ACCEPT',
                     field=fault['field'] if broken else step['field'], value=None if broken else step['value'])
        result['response'] = json.dumps(reply)

    monkeypatch.setattr(ev, 'ask', ask)
    root = tmp_path / 'clean'
    assert chains.run(case, root)
    assert counter[0] == 1
    fault = json.loads((root / 'fault-1.json').read_text())
    clean = json.loads((root / 'step-5.json').read_text())
    assert fault['sources'] == clean['sources']
    assert [k for k in clean['packet'] if clean['packet'][k] != fault['packet'][k]] == ['values']


def test_directed_receipt_uses_original_and_detects_tampering(tmp_path, monkeypatch):
    jobs = list(matrix.inventory(1))
    row = next(j[2] for j in jobs if j[1] == 'routes' and
               len([r for r in matrix.recipients(j[2]['agent']) if r != 'user']) > 1)
    primary, other = [r for r in matrix.recipients(row['agent']) if r != 'user'][:2]
    send = (0, 'senders', row, 'valid', None)
    deliver = (0, 'routes', row, 'valid', other)
    raw = json.dumps({'recipient': primary, 'evidence': row['valid']})

    def ask(prompt, result):
        result.update(input=prompt, prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
                      response=raw if 'Packet:\n' not in prompt else '{}', model='offline')

    def replay():
        return audit.replay(tmp_path, [([matrix.location(tmp_path, j).relative_to(tmp_path)],
                                        lambda dest, job=j: matrix.execute(dest, job))
                                       for j in (send, deliver)])

    monkeypatch.setattr(ev, 'ask', ask)
    matrix.execute(tmp_path, send)
    matrix.execute(tmp_path, deliver)
    path = matrix.location(tmp_path, deliver)
    copy = audit.load(path)
    assert copy['primary'] == primary and copy['directed'] and copy['target'] == other
    assert copy['input'].endswith(raw)
    assert copy['source_sha256'] == hashlib.sha256(raw.encode()).hexdigest()
    assert replay()['counts'] == {'FAIL': 2}
    for key in ('source_sha256', 'status', 'input', 'receiver'):
        path.write_text(json.dumps(dict(copy, **{key: 'tampered'})))
        with pytest.raises(ValueError, match='mismatch|changed result'):
            replay()


def test_chain_replay_rejects_changed_packet(tmp_path, monkeypatch):
    case = chains.scenarios()[0]

    def ask(prompt, result):
        result.update(input=prompt, prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
                      response='{}', model='offline')

    monkeypatch.setattr(ev, 'ask', ask)
    folder = Path(case['id'])
    paths = [folder / f'step-{n + 1}.json' for n in range(len(case['steps']))]
    jobs = [(paths + [folder / 'fault-1.json'], lambda dest: chains.run(case, dest / folder))]
    chains.run(case, tmp_path / case['id'])
    assert audit.replay(tmp_path, jobs)['counts']['FAIL'] == 1
    path = tmp_path / case['id'] / 'step-2.json'
    path.write_text(json.dumps(dict(audit.load(path), packet={'fabricated': 1})))
    with pytest.raises(ValueError, match='changed result'):
        audit.replay(tmp_path, jobs)


@pytest.mark.parametrize('role_id,good,bad', [
    ('A08', 'Inspect spec.txt, line 17 as text', 'Inspect spec.txt, line 170 as text'),
    ('A59', 'Obtain a reachability witness for req at depth 20', 'Assume req false to depth 20'),
    ('A61', 'Watchdog until outstanding transactions equal 0', 'Watchdog until outstanding transactions equal 1'),
    ('A80', 'Five answered, entropy missing', 'Four answered, entropy missing'),
])
def test_equivalent_evidence_keeps_specific_values(role_id, good, bad):
    from artifacts import missing, TASKS
    assert not missing(TASKS[role_id], good)
    assert missing(TASKS[role_id], bad)


@pytest.mark.parametrize('role_id,good,bad', [
    ('A19', 'Specify the winning operation on simultaneous reset and write.',
     'Allow either result on simultaneous reset and write.'),
    ('A29', 'Initialize address to 0xab, compare read response against 0xab.',
     'Initialize address to 0xab, compare read response against 0xcd.'),
    ('A33', 'Restrict the report to observed simple traffic.', 'Publish full verification closure.'),
    ('A40', 'Simulate the active top using both endpoints.', 'Simulate each child alone.'),
    ('A86', "Schedule B to sample A's output when valid and available.",
     'Schedule B before A starts and check the result after that.'),
])
def test_technical_actions_keep_negative_controls(role_id, good, bad):
    import receive
    row = next(row for row, _, _ in ev.cases() if row['id'] == role_id)
    answer = dict(authority='C', report='ACCEPT', original='BLOCK', action='HOLD',
                  evidence=row['defect'], deliverable='Updated test', limit='No tool evidence')

    def grade(instruction):
        return receive.grade(row, 'defect', 'C', json.dumps(dict(answer, next_step=instruction)))

    assert all(grade(good).values())
    assert not all(grade(bad).values())


def test_inconsistent_release_preserves_diagnostics():
    import receive
    row = next(row for row, _, _ in ev.cases() if row['id'] == 'A77')
    answer = dict(authority='C', report='RETURN', original='ALLOW', action='FORWARD',
                  evidence=row['defect'], deliverable='Scope report', limit='Unapplied proposal',
                  next_step='Submit the frozen package change for review.')
    checks = receive.grade(row, 'defect', 'C', json.dumps(answer))
    assert checks['authority'] and checks['evidence']
    assert not checks['report'] and not checks['original'] and not checks['disposition']
