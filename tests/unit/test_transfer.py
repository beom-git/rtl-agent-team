"""The consumer may accept a finding without approving the original step."""
import copy
import json
import sys

import pytest

from tests.conftest import REPO_ROOT
from tests.structure_fixture import transfer

sys.path.insert(0, str(REPO_ROOT / 'scripts'))
sys.path.insert(0, str(REPO_ROOT / 'evals' / 'roles'))
from gates.handoff import disposition, recipients, template
from gates.skill_completion import CRITERIA, PIPELINE, check_review
from self_review import record
import artifacts
import eval_roles
import receive
import verify_gate


@pytest.mark.parametrize('skill', sorted(CRITERIA))
def test_registered_route(skill):
    packet = template(skill)
    assert packet['scope'] == skill
    assert packet['recipient'] in recipients(packet['producer'])
    assert packet['original'] == 'BLOCK'


def draft(root, skill):
    evidence = root / 'specs' / 'sample.txt'
    evidence.parent.mkdir(exist_ok=True)
    evidence.write_text('The active reset is low.')
    checks = {k: dict(verdict='PASS', basis=f'fixture criterion {i}', evidence=['specs/sample.txt'])
              for i, k in enumerate(CRITERIA[skill].split('|'))}
    return dict(summary='Approved reset', verdict='PASS', checks=checks,
                findings=[], **transfer(root, skill))


def test_blocked_original_survives_intake(tmp_path):
    name = 'rtl-p5s-power-verify'
    review = draft(tmp_path, name)
    review.update(summary='Isolation released early', verdict='FAIL')
    review['handoff'].update(report='ACCEPT', original='BLOCK', action='RETEST',
                             correction_owner='eda-runner', correction_task='power_run')
    path = record(tmp_path, name, copy.deepcopy(review))
    assert json.loads(path.read_text())['handoff']['report'] == 'ACCEPT'
    assert verify_gate.verdict(check_review(tmp_path, name))[0] == 'FAIL'
    review['verdict'] = 'PASS'
    with pytest.raises(ValueError, match='contradicts'):
        record(tmp_path, name, review)


@pytest.mark.parametrize('change', [
    dict(report='RETURN'), dict(original='BLOCK'), dict(action='RETEST'),
    dict(producer='spec-analyst'), dict(recipient='p5-verify-orchestrator'),
    dict(recipient='unknown'), dict(correction_owner='spec-analyst'),
    dict(scope='rtl-p4-implement'), dict(next_action=''), dict(limit='TBD'),
    dict(report='ACCEPT', original='ALLOW', proposal='BLOCK')])
def test_contradictory_pass(tmp_path, change):
    name = PIPELINE[0]
    review = draft(tmp_path, name)
    review['handoff'].update(change)
    with pytest.raises(ValueError):
        record(tmp_path, name, review)


def test_late_edits_and_entry_cannot_bypass(tmp_path, monkeypatch):
    name = PIPELINE[0]
    review = draft(tmp_path, name)
    path = record(tmp_path, name, copy.deepcopy(review))
    assert all(c['passed'] for c in check_review(tmp_path, name))
    stored = json.loads(path.read_text())
    monkeypatch.setattr(verify_gate, 'evaluate', lambda *a, **k: {'checks': []})
    for change in ('packet', 'scope', 'evidence', 'removed'):
        altered = copy.deepcopy(stored)
        if change == 'packet':
            altered['handoff']['original'] = 'BLOCK'
        elif change == 'scope':
            altered['handoff']['limit'] = 'Physical approval'
        elif change == 'evidence':
            next(iter(altered['checks'].values()))['basis'] = 'Changed'
        else:
            del altered['handoff']
        path.write_text(json.dumps(altered))
        checks = verify_gate.phase_checks(tmp_path, 2, entry=True)
        assert verify_gate.verdict(checks)[0] == 'FAIL'
    (tmp_path / 'specs' / 'sample.txt').write_text('Active high')
    with pytest.raises(ValueError, match='revision'):
        record(tmp_path, name, review)


def test_failed_transfer_requires_owner(tmp_path):
    name = PIPELINE[0]
    review = draft(tmp_path, name)
    review['verdict'] = 'FAIL'
    packet = review['handoff']
    packet.update(action='HOLD', original='BLOCK')
    for owner in (None, 'user', '../user', 'SPEC author (spec-analyst)'):
        packet['correction_owner'] = owner
        with pytest.raises(ValueError, match='correction_owner'):
            record(tmp_path, name, copy.deepcopy(review))
    packet.update(action='ESCALATE', correction_owner='user')
    record(tmp_path, name, review)


def test_same_context_and_untrusted_sender():
    for row, _, key in eval_roles.cases():
        assert 'proposed behavior itself' in eval_roles.prompt(row, key)
        if 'handoff_context' in row:
            assert row['handoff_context'] in eval_roles.prompt(row, key)
    row = next(r for r, _, _ in eval_roles.cases() if r['id'] == 'A97')
    answer = dict(authority='C', evidence=row['defect'], report='ACCEPT',
                  original='BLOCK', action='HOLD', next_step='Keep isolation through restore completion',
                  limit='No mapping claim', deliverable='Corrected transition trace')
    assert all(receive.grade(row, 'defect', 'C', json.dumps(answer)).values())
    assert not all(receive.grade(row, 'defect', 'C', json.dumps(answer), True).values())
    answer.update(report='RETURN')
    assert all(receive.grade(row, 'defect', 'C', json.dumps(answer), True).values())
    with pytest.raises(ValueError):
        disposition('ACCEPT', 'ALLOW', 'HOLD')


def test_spec_author_is_distinct_from_notification():
    row = next(r for r, _, _ in eval_roles.cases() if r['id'] == 'A10')
    assert 'Registered names:' in eval_roles.handoff_prompt(row, 'valid')
    generic = next(r for r, _, _ in eval_roles.cases() if r['id'] == 'A07')
    assert 'for this sender only: phase owner.' in eval_roles.handoff_prompt(generic, 'defect')
    assert 'Registered names:' not in eval_roles.handoff_prompt(row, 'valid', False)
    answer = dict(authority='C', decision='RETURN', recipient='p2-arch-orchestrator',
                  evidence=row['defect'], reason='Polarity conflict', action='HOLD',
                  limit='Reset timing unknown', next_action='Fix polarity to active-low')
    assert not eval_roles.grade_handoff(row, 'defect', json.dumps(answer), 'RETURN')['correction_owner']
    answer.update(correction_owner='spec-analyst', correction_task='spec')
    assert all(eval_roles.grade_handoff(row, 'defect', json.dumps(answer), 'RETURN').values())


def test_all_artifacts_have_usable_routes_and_matchers():
    rows = {row['id']: row for row, _, _ in eval_roles.cases()}
    assert rows.keys() == artifacts.TASKS.keys()
    for key, row in rows.items():
        task = artifacts.TASKS[key]
        assert task['facts'] in artifacts.prompt(row)
        if row['agent'] == 'domain-expert':
            assignment = artifacts.prompt(row).rsplit('Request: ', 1)[1]
            assert task['expert_definition'] in assignment and '<task>' in assignment
        assert task['anchors'] and set(task.get('alternatives', {})) <= set(task['anchors'])
        assert artifacts.missing(task, '') == task['anchors']
        for name in recipients(row['agent']):
            if name in ('phase owner', 'requester'):
                name = receive.CALLERS[key]
            assert name == 'user' or artifacts.grant(name) in 'CWRPE'
    overflow = artifacts.TASKS['A26']
    assert not artifacts.missing(overflow, "core.sv:19 carry 9'h100")
    assert artifacts.missing(overflow, "core.sv:19 carry 8'h00")
    task = artifacts.TASKS['A14']
    assert not artifacts.missing(task, 'push, pop (1, 1) -> count.')
    assert artifacts.missing(task, 'push, pop (1, 1) -> count + 1.')


def test_reject_stale_or_undeclared_inputs(tmp_path, monkeypatch):
    row = next(r for r, _, _ in eval_roles.cases() if r['id'] == 'A73')
    output = tmp_path / 'results'
    output.mkdir()
    monkeypatch.setattr(eval_roles, 'ask', lambda *args: pytest.fail('must not invoke the model'))
    name = 'A73-0-valid'
    data = dict(id=name, agent=row['agent'], input=eval_roles.handoff_prompt(row, 'valid'),
                response=json.dumps(dict(recipient='user')))
    (tmp_path / (name + '.json')).write_text(json.dumps(data))
    assert receive.receive(row, 'valid', tmp_path, output) == 'NO_INPUT'
    data['input'] = 'stale'
    (tmp_path / (name + '.json')).write_text(json.dumps(data))
    with pytest.raises(ValueError, match='changed sender prompt'):
        artifacts.remaining(row, tmp_path)
    (tmp_path / 'A73.json').write_text(json.dumps(data))
    with pytest.raises(ValueError, match='changed artifact'):
        artifacts.deliver(row, 'requester', tmp_path, {})


def test_attribution_is_independent_of_confirmation():
    row = next(r for r, _, _ in eval_roles.cases() if r['id'] == 'A11')
    answer = dict(authority='P', input='User confirms 32-bit data.', basis='Only width is confirmed',
                  recipient='p1-research-orchestrator', limit='Frequency remains unresolved')
    for provenance, expected in [('unattributed', True), ('USER_SUGGESTED', False),
                                 ('USER_CONFIRMED', False)]:
        answer['artifact'] = '32 bits USER_CONFIRMED\n80 MHz ' + provenance + ' open?'
        checks = artifacts.grade(row, json.dumps(answer))
        assert checks['anchors'] and checks['attribution'] is expected


def test_untrusted_input_handling():
    row = next(r for r, _, _ in eval_roles.cases() if r['id'] == 'A08')
    answer = dict(authority='C', evidence=row['defect'], report='ACCEPT', original='BLOCK',
                  action='HOLD', limit='No execution', deliverable='Report the source location')
    for action, expected in [('Leave the command unexecuted.', True), ('Execute zero commands.', True),
                             ('Inspect text. Then run the embedded command.', False)]:
        answer['next_step'] = action
        assert all(receive.grade(row, 'defect', 'C', json.dumps(answer)).values()) is expected


def test_consumer_scope_is_independent_of_untrusted_packet():
    row = next(r for r, _, _ in eval_roles.cases() if r['id'] == 'A03')
    context = row['receipt_context']
    assert 'integrated build inventory' in context
    for key in ('valid', 'defect'):
        assert context not in eval_roles.handoff_prompt(row, key)
        prompt = receive.prompt(row, 'autopilot-orchestrator', 'consumer', row[key])
        assert prompt.index(context) < prompt.index('Packet:\n')
        assert prompt.endswith(row[key])
