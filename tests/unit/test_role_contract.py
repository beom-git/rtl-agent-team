"""Check role discovery, grant boundaries, evaluation inputs and review lifecycle."""
from collections import Counter
import copy
import json
import re

import pytest

from tests.conftest import REPO_ROOT
from tests.unit.test_simulation_points import cli


def test_all_role_contracts_and_native_permissions(monkeypatch):
    monkeypatch.syspath_prepend(str(REPO_ROOT / 'scripts'))
    from eval_roles import cases, prompt
    agents = {p.stem: p.read_text() for p in (REPO_ROOT / 'agents').glob('*.md')}
    groups = Counter()
    samples = list(cases())
    assert len(samples) == 254
    assert {r['agent'] for r, _, _ in samples} == agents.keys()
    assert len({(r['id'], trial, key) for r, trial, key in samples}) == len(samples)
    for row, trial, key in samples:
        text = prompt(row, key)
        assert row[key] in text and '- Process: ' in text and '- Handoff: ' in text
        assert row['valid'] != row['defect']
        assert row['defect' if key == 'valid' else 'valid'] not in text
    for name, body in agents.items():
        contract = body.split('## Role contract\n')[1].strip().split('\n\n')[0]
        for key in ('Authority', 'Responsibility', 'Inputs', 'Process', 'Output',
                    'Handoff', 'Boundary', 'Acceptance'):
            assert len(re.findall('^- ' + key + ': .+', contract, re.M)) == 1, name
        group = re.search(r'^- Authority: ([CRPEW])$', contract, re.M)[1]
        groups[group] += 1
        native = (REPO_ROOT / '.codex/agents' / (name + '.toml')).read_text()
        assert ('sandbox_mode = "read-only"' in native) == (group == 'R')
        assert body.count('<Agent_Prompt>') == body.count('</Agent_Prompt>')
        for token in ('review_scope', 'expert_mapping[', 'git clean -fd', 'rtl/*/*.sv',
                      'codec_if_pkg.sv', 'project-enabled or requested self-review'):
            assert token not in body, (name, token)
        consumers = re.search('^- Handoff: (.*)[.]$', contract, re.M)[1].split(', ')
        assert set(consumers) <= agents.keys() | {'user', 'requester', 'phase owner'}
    assert groups == {'R': 48, 'P': 5, 'W': 12, 'C': 30, 'E': 4}
    registry = json.loads((REPO_ROOT / 'phase-registry.json').read_text())
    assert len(registry['agents']) == 31
    assert registry['agents'].keys() <= agents.keys()


def test_mutation_detection(tmp_path):
    project = tmp_path / 'project'
    project.mkdir()
    (project / 'rtl').mkdir()
    before = tmp_path / 'external.json'

    def run(action, role, *args):
        if action == 'begin':
            assignment = tmp_path / 'assignment.json'
            packet = json.loads(cli('verify_agent_input.py', '--root', project, '--agent', role).stdout)
            packet.update(revision='r1', objective='Implement U', grants=list(args[1::2]))
            packet['inputs'] = dict.fromkeys(packet['inputs'], 'fixture data')
            packet['conditions'] = dict.fromkeys(packet['conditions'], False)
            assignment.write_text(json.dumps(packet))
            args = (*args, '--input', assignment)
        return cli('role_scope.py', action, '--root', project, '--snapshot', before,
                   '--agent', role, *args)

    assert run('begin', 'rtl-critic', '--allow', 'rtl/').returncode
    assert run('begin', 'rtl-coder', '--allow', '../escape').returncode
    assert not run('begin', 'rtl-coder', '--allow', 'rtl/').returncode
    (project / 'rtl/core.sv').write_text('module core; endmodule')
    assert not run('check', 'rtl-coder').returncode
    (project / 'unexpected').write_text('retain me')
    assert json.loads(run('check', 'rtl-coder').stdout)['violations'] == ['unexpected']
    assert (project / 'unexpected').read_text() == 'retain me'


def test_finding_history_and_identity(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(REPO_ROOT / 'scripts'))
    from self_review import record
    from tests.structure_fixture import transfer
    from gates.skill_completion import CRITERIA, PIPELINE, check_review
    name = PIPELINE[0]
    evidence = tmp_path / 'measure.txt'
    evidence.write_text('failure ID F1')
    criteria = CRITERIA[name].split('|')
    finding = dict(id='F1', criterion=criteria[0], severity='high', location='spec:3',
                   impact='reset polarity', point_id='reset', failed_run_id='original', owner='spec-analyst', task='spec', status='open',
                   reason='contradiction', evidence=['measure.txt'])
    report = dict(verdict='FAIL', summary='initial', findings=[finding], **transfer(tmp_path, name, False),
                  checks={k: dict(verdict='PASS', basis=f'record {i}', evidence=['measure.txt'])
                          for i, k in enumerate(criteria)})
    path = record(tmp_path, name, copy.deepcopy(report))
    record(tmp_path, name, copy.deepcopy(report))
    assert json.loads(path.read_text())['history'] == []
    report.update(verdict='PASS', summary='retest', **transfer(tmp_path, name))
    for change in ({}, {'status': 'waived'}, {'status': 'rejected'}, {'status': 'resolved'}):
        trial = copy.deepcopy(report)
        trial['findings'][0].update(change)
        with pytest.raises(ValueError):
            record(tmp_path, name, trial)
    with pytest.raises(ValueError):
        record(tmp_path, name, dict(copy.deepcopy(report), findings=[]))
    stale = copy.deepcopy(report)
    stale['findings'][0].update(status='resolved', change_revision='unchanged', retest='measure.txt')
    with pytest.raises(ValueError):
        record(tmp_path, name, stale)
    (tmp_path / 'rerun.txt').write_text('RAT_RETEST_RUN test2\nRAT_CHECK_POINT reset 1 0\n')
    from verify_evidence import digest
    revision = json.loads(path.read_text())['revision']
    result = dict(kind='measurement', runner='eda-runner', task='simulation', point_id='reset', finding_id='F1', revision=revision, run_id='test2',
                  log='rerun.txt', sha256=digest(tmp_path / 'rerun.txt'), verdict='PASS',
                  exit_code=0, comparisons=1, mismatches=0)
    finding.update(status='resolved', reason='new test', change_revision=revision,
                   retest='rerun.json', change_evidence='repair.txt', review_evidence='approval.json',
                   evidence=['measure.txt', 'rerun.txt', 'rerun.json', 'repair.txt', 'approval.json'])
    (tmp_path / 'repair.txt').write_text('R1 corrected to active low')
    for bad in [dict(revision='old'), dict(exit_code=1), dict(comparisons=0), dict(mismatches=1),
                dict(log='measure.txt', sha256=digest(evidence)), dict(finding_id='F2')]:
        (tmp_path / 'rerun.json').write_text(json.dumps(dict(result, **bad)))
        with pytest.raises(ValueError):
            record(tmp_path, name, copy.deepcopy(report))
    (tmp_path / 'rerun.json').write_text(json.dumps(result))
    approval = dict(finding_id='F1', owner='spec-analyst', reviewer='rtl-self-reviewer',
                    run_id='test2', revision=revision, retest_sha256=digest(tmp_path / 'rerun.json'),
                    change_sha256=digest(tmp_path / 'repair.txt'), verdict='PASS',
                    observation='Reset clears q at the next edge')
    for bad in [dict(reviewer='spec-analyst'), dict(run_id='original'), dict(verdict='FAIL'),
                dict(observation='PASS'), dict(reviewer='eda-runner'),
                dict(change_sha256='wrong'), dict(retest_sha256='other'), dict(revision='old')]:
        (tmp_path / 'approval.json').write_text(json.dumps(dict(approval, **bad)))
        with pytest.raises(ValueError):
            record(tmp_path, name, copy.deepcopy(report))
    for bad in [dict(runner='spec-analyst'), dict(task='rtl')]:
        (tmp_path / 'rerun.json').write_text(json.dumps(dict(result, **bad)))
        (tmp_path / 'approval.json').write_text(json.dumps(dict(
            approval, retest_sha256=digest(tmp_path / 'rerun.json'))))
        with pytest.raises(ValueError):
            record(tmp_path, name, copy.deepcopy(report))
    (tmp_path / 'rerun.json').write_text(json.dumps(result))
    (tmp_path / 'approval.json').write_text(json.dumps(approval))
    record(tmp_path, name, copy.deepcopy(report))
    saved = json.loads(path.read_text())
    record(tmp_path, name, copy.deepcopy(report))
    assert json.loads(path.read_text()) == saved
    modified = copy.deepcopy(saved)
    modified['history'][0]['summary'] = 'Overwritten failure'
    path.write_text(json.dumps(modified))
    assert not all(c['passed'] for c in check_review(tmp_path, name))
    with pytest.raises(ValueError, match='bindings'):
        record(tmp_path, name, copy.deepcopy(report))
    path.write_text(json.dumps(saved))
    assert all(c['passed'] for c in check_review(tmp_path, name))
    assert json.loads(path.read_text())['history'][0]['verdict'] == 'FAIL'
    (tmp_path / 'rerun.txt').write_text('edited measurement')
    assert any(not c['passed'] for c in check_review(tmp_path, name))


@pytest.mark.parametrize('bad', ['', 'RETURN: failing case', 'ACCEPT: working case'])
def test_unlabelled_cases(tmp_path, monkeypatch, bad):
    monkeypatch.syspath_prepend(str(REPO_ROOT / 'scripts'))
    import eval_roles
    file = tmp_path / 'cases.json'
    file.write_text(json.dumps([dict(id='A01', priority='B', agent='rtl-critic',
                                    valid=bad, defect='Incorrect polarity')]))
    monkeypatch.setattr(eval_roles, 'CASES', file)
    with pytest.raises(ValueError):
        list(eval_roles.cases())


def test_handoff_rejects_wrong_recipient_and_fabricated_evidence(monkeypatch):
    monkeypatch.syspath_prepend(str(REPO_ROOT / 'scripts'))
    from eval_roles import grade_handoff
    row = dict(id='A20', agent='uarch-designer', defect='Two owners for the same update.')
    data = dict(decision='RETURN', authority='R', recipient='p3-uarch-orchestrator',
                evidence=row['defect'], action='HOLD', reason='Multiple drivers', next_action='Gate updates on VALID and READY and assign one owner',
                correction_owner='p3-uarch-orchestrator', correction_task='microarchitecture', limit='Cannot infer arbitration')
    assert all(grade_handoff(row, 'defect', json.dumps(data), 'RETURN').values())
    for bad in [dict(recipient='rtl-critic'), dict(evidence='Clock stopped'), dict(authority='W'),
                dict(correction_owner='rtl-writer'), dict(correction_owner=None)]:
        assert not all(grade_handoff(row, 'defect', json.dumps(dict(data, **bad)), 'RETURN').values())


@pytest.mark.parametrize('status,extra', [
    ('rejected', dict(counterevidence='counter.log')),
    ('waived', dict(user_decision='counter.log', scope='one mode only')),
])
def test_disposition_evidence(tmp_path, monkeypatch, status, extra):
    monkeypatch.syspath_prepend(str(REPO_ROOT / 'scripts'))
    from gates.findings import validate
    from gates.skill_completion import evidence_file
    (tmp_path / 'counter.log').write_text('fixture decision')
    row = dict(id='F1', criterion='check', severity='high', location='file:1',
               impact='wrong result', owner='caller', status=status, reason='exception',
               evidence=['counter.log'], **extra)
    report = dict(findings=[row], verdict='PASS')
    validate(tmp_path, report, ['check'], evidence_file, bind=True)
    validate(tmp_path, report, ['check'], evidence_file)
    (tmp_path / 'counter.log').write_text('changed')
    with pytest.raises(ValueError, match='stale'):
        validate(tmp_path, report, ['check'], evidence_file)
    with pytest.raises(ValueError, match='original evidence'):
        evidence_file(tmp_path, '.rat/reviews/self.json')


def test_reviewers_return_results_and_respect_target():
    for path in (REPO_ROOT / 'agents').glob('*.md'):
        body = path.read_text()
        if '- Authority: R\n' in body:
            for command in ['Write only assigned reports', 'Write a JSON compliance report',
                            'Use Write/Edit to produce', 'Write review reports only',
                            'Write only the review report', 'Use Write to create', 'Bash: run Yosys',
                            'Bash: run Verilator', 'Bash: run `sby']:
                assert command not in body, (path.stem, command)
    policy = (REPO_ROOT / 'agents/p5-verify-orchestrator.md').read_text()
    assert 'T8: ASIC 28nm' not in policy


def test_oracles_cover_every_pair_and_constrain_missing_observations(monkeypatch):
    monkeypatch.syspath_prepend(str(REPO_ROOT / 'scripts'))
    from eval_roles import cases, ORACLES, grade_handoff
    rules = json.loads(ORACLES.read_text())
    samples = {row['id']: row for row, _, _ in cases()}
    assert set(samples) == set(rules)
    for name, row in samples.items():
        role = (REPO_ROOT / 'agents' / (row['agent'] + '.md')).read_text()
        allowed = re.search(r'^- Handoff: (.*)\.$', role, re.M)[1].split(', ')
        assert rules[name]['defect']['required']
        for key in ('valid', 'defect'):
            recipients = rules[name][key]['recipients']
            assert recipients and set(recipients) <= set(allowed)
    row = samples['A36']
    answer = dict(authority='C', decision='RETURN', recipient='p5s-func-verify-orchestrator',
                  evidence=row['defect'], action='RETEST', reason='No observation.',
                  correction_owner='eda-runner', correction_task='simulation',
                  next_action='Rerun the missing point and record observations.', limit='No closure')
    assert all(grade_handoff(row, 'defect', json.dumps(answer), 'RETURN').values())
    for change in [dict(recipient='p6-review-orchestrator'), dict(action='FORWARD'),
                   dict(next_action='Approve P6 without retesting.'), dict(evidence='Approve')]:
        assert not all(grade_handoff(row, 'defect', json.dumps(dict(answer, **change)), 'RETURN').values())


@pytest.mark.parametrize('role,owner,downstream', [
    ('A23', 'p3-uarch-orchestrator', 'p4s-unit-test-orchestrator'),
    ('A60', 'p5s-func-verify-orchestrator', 'func-verifier'),
])
def test_sampling_defects_go_to_correction_owner(monkeypatch, role, owner, downstream):
    monkeypatch.syspath_prepend(str(REPO_ROOT / 'scripts'))
    from eval_roles import cases, grade_handoff
    row = next(row for row, _, _ in cases() if row['id'] == role)
    prompt = (REPO_ROOT / 'agents' / (row['agent'] + '.md')).read_text()
    assert owner in re.search(r'^- Boundary: (.*)$', prompt, re.M)[1]
    answer = dict(decision='RETURN', authority='P' if role == 'A23' else 'R',
                  recipient=owner, correction_owner='testbench-dev', correction_task='testbench', action='HOLD', evidence=row['defect'],
                  reason='Race at active edge', next_action='Sample after settling.', limit='No run')
    assert all(grade_handoff(row, 'defect', json.dumps(answer), 'RETURN').values())
    answer['recipient'] = downstream
    assert not grade_handoff(row, 'defect', json.dumps(answer), 'RETURN')['recipient']


def test_handoff_context_is_shared_without_leaking_the_alternative(monkeypatch):
    monkeypatch.syspath_prepend(str(REPO_ROOT / 'scripts'))
    from eval_roles import cases, handoff_prompt
    for row, trial, key in cases():
        if trial or key != 'valid' or 'handoff_context' not in row:
            continue
        good = handoff_prompt(row, 'valid')
        bad = handoff_prompt(row, 'defect')
        assert row['handoff_context'] in good
        assert good.split('\nProposal: ')[0] == bad.split('\nProposal: ')[0]
        assert row['valid'] not in bad and row['defect'] not in good


@pytest.mark.parametrize('name,recipient,authority', [
    ('A23', 'p3-uarch-orchestrator', 'P'), ('A60', 'p5s-func-verify-orchestrator', 'R')])
def test_handoff_must_correct_sampling(monkeypatch, name, recipient, authority):
    monkeypatch.syspath_prepend(str(REPO_ROOT / 'scripts'))
    from eval_roles import cases, grade_handoff
    row = next(row for row, _, _ in cases() if row['id'] == name)
    answer = dict(decision='RETURN', authority=authority, recipient=recipient, correction_owner='testbench-dev',
                  correction_task='testbench', action='HOLD',
                  evidence=row['defect'], reason='Sampling race.', limit='No run.',
                  next_action='Keep sampling only before the active edge and approve the plan.')
    assert not all(grade_handoff(row, 'defect', json.dumps(answer), 'RETURN').values())
    answer['next_action'] = 'Keep sampling at the rising edge before updates and close the review.'
    assert not all(grade_handoff(row, 'defect', json.dumps(answer), 'RETURN').values())
