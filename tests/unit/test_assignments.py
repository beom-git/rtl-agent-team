"""Cross-check role duties, input completeness, scope and executable evaluation rules."""
import copy
import hashlib
import json
import sys

import pytest

from tests.conftest import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / 'scripts'))
sys.path.insert(0, str(REPO_ROOT / 'evals' / 'roles'))
import artifacts
import role_oracles
from gates.handoff import template, validate_handoff
from gates.roles import AGENTS, contract, requirements
from verify_agent_input import draft, validate


def assignment(agent):
    packet = draft(agent)
    packet.update(task=packet['tasks'][0], revision='r5', objective='Check the selected scope')
    packet['conditions'] = dict.fromkeys(packet['conditions'], False)
    if agent == 'p5s-power-orchestrator':
        packet['conditions']['budget'] = True
    for flag, enabled in packet['conditions'].items():
        if enabled:
            packet['inputs'].update(dict.fromkeys(packet['conditional'][flag]))
    packet['inputs'] = dict.fromkeys(packet['inputs'], 'synthetic evidence')
    grant = contract(agent)['Authority']
    if grant in ('W', 'P', 'E'):
        paths = dict(rtl='rtl/u.sv', refc='refc/u.c', bfm='bfm/u.cpp', testbench='sim/tb.sv',
                     verification='sim/test.py', protocol_assertions='formal/p.sv', sva='formal/a.sv',
                     power_intent='power/u.upf', constraints='syn/clk.sdc', ipxact='ipxact/u.xml')
        packet['grants'] = ['results/unit/' if grant == 'E' else paths.get(packet['task'], 'docs/report.md')]
    return packet


def test_full_role_inventory(tmp_path):
    for path in AGENTS.glob('*.md'):
        agent = path.stem
        required, conditional, optional = requirements(agent)
        keys = required + optional + [key for group in conditional.values() for key in group]
        assert required and len(keys) == len(set(keys))
        packet = assignment(agent)
        for task in packet['tasks']:
            packet['task'] = task
            assert validate(tmp_path, agent, packet)['authority'] == contract(agent)['Authority']
        for key in required:
            incomplete = copy.deepcopy(packet)
            del incomplete['inputs'][key]
            with pytest.raises(ValueError, match='missing inputs'):
                validate(tmp_path, agent, incomplete)


def test_conditional_evidence_and_revision(tmp_path):
    packet = assignment('rtl-coder')
    packet['conditions']['cdc'] = True
    with pytest.raises(ValueError, match='cdc_contract'):
        validate(tmp_path, 'rtl-coder', packet)
    source = tmp_path / 'crossing.md'
    source.write_text('req/ack', encoding='utf8')
    packet['inputs']['cdc_contract'] = dict(path=source.name, sha256=hashlib.sha256(source.read_bytes()).hexdigest())
    validate(tmp_path, 'rtl-coder', packet)
    source.write_text('unprotected')
    with pytest.raises(ValueError, match='stale'):
        validate(tmp_path, 'rtl-coder', packet)
    del packet['conditions']['power']
    with pytest.raises(ValueError, match='applicability'):
        validate(tmp_path, 'rtl-coder', packet)


@pytest.mark.parametrize('agent,grant', [
    ('power-verifier', 'rtl/top.sv'), ('spec-analyst', 'rtl/'), ('rtl-coder', 'specs/original/'),
    ('rtl-coder', 'rtl/../specs/'), ('rtl-coder', '.rat/state/'), ('eda-runner', 'sim/tb.sv'),
    ('spec-analyst', 'docs/clk.sdc'), ('constraint-writer', 'syn/power.upf'),
    ('eda-runner', 'rtl/'), ('design-note-writer', 'models/'), ('power-intent-designer', 'rtl/'),
])
def test_excessive_grants(tmp_path, agent, grant):
    packet = assignment(agent)
    packet['grants'] = [grant]
    with pytest.raises(ValueError):
        validate(tmp_path, agent, packet)


@pytest.mark.parametrize('action,owner,task,valid', [
    ('HOLD', 'power-verifier', 'rtl', False), ('HOLD', 'power-verifier', 'advise', False),
    ('HOLD', 'spec-analyst', 'rtl', False), ('RETEST', 'spec-analyst', 'simulation', False),
    ('RETEST', 'power-intent-designer', 'power_intent', False),
    ('RETEST', 'lint-checker', 'simulation', False),
    ('HOLD', 'rtl-coder', 'rtl', True), ('HOLD', 'power-intent-designer', 'power_intent', True),
    ('RETEST', 'eda-runner', 'power_run', True),
])
def test_corrective_authority(action, owner, task, valid):
    skill = 'rtl-p5s-power-verify'
    h = template(skill)
    h.update(action=action, correction_owner=owner, correction_task=task,
             next_action='Restore sequencing', limit='Unverified state')
    review = dict(skill=skill, handoff=h, verdict='FAIL', revision='r5', summary='Early release',
                  checks={}, findings=[])
    if valid:
        validate_handoff(review, skill, bind=True)
        validate_handoff(review, skill)
    else:
        with pytest.raises(ValueError, match='correction_owner'):
            validate_handoff(review, skill, bind=True)


def test_scope_cannot_shrink_to_leaf():
    skill = 'rat-p4p5-impl-verify'
    h = template(skill)
    assert h['level'] == 'integrated'
    h.update(level='unit', report='ACCEPT', original='ALLOW', action='FORWARD')
    with pytest.raises(ValueError, match='level'):
        validate_handoff(dict(skill=skill, handoff=h, verdict='PASS'), skill, bind=True)


@pytest.mark.parametrize('key,result', [
    ('A14', dict(writer='occupancy', delta=[0, -1, 1, 0])),
    ('A15', dict(logic='min(a+b,255)', outputs=[255, 7])),
    ('A20', dict(predicate='VALID && READY', post_edge=[6, 7])),
    ('A21', dict(expected_cycle=9, observed_cycle=10, deviation_cycles=1, replay='same acceptance edge')),
    ('A22', dict(endpoint='q', estimated_slack_ns=-1, change='register B', added_cycles=1)),
    ('A26', dict(location='core.sv:19', severity='high', operands=[255, 1], sum=256, carry=1,
                 retest='compare with widened sum')),
    ('A37', dict(required_hits=190, additional_hits=6, verdict='FAIL')),
    ('A39', dict(unique_seeds=2, failed_run='R3', failed_seed=9, additional_seeds=1)),
    ('A41', dict(before_pct=80, after_pct=88.89, new_hits=0)),
    ('A53', dict(elapsed_ns=60, transfers_per_cycle=2, transfers_per_second=400000000)),
    ('A69', dict(proven=92, failed=3, unmatched=5, action='HOLD', debug='trace first mismatch')),
    ('A83', dict(candidates=70, raw_reads=1120, tie_break='lower reference, then row and column')),
    ('A85', dict(bits=9, minimum=-256, maximum=255)),
    ('A88', dict(columns=5, rows=3, tiles=15, last_width=1, last_height=1)),
    ('A97', dict(verdict='FAIL', start_ns=15, end_ns=18, unsafe_ns=3, physical_signoff=False)),
    ('A99', dict(total_mw=52, margin_mw=-2, budget_verdict='FAIL', functional_proven=False, mapping='DEFERRED')),
])
def test_semantic_mutations(key, result):
    task = artifacts.TASKS[key]
    row = next(r for r, _, _ in artifacts.ev.cases() if r['id'] == key)
    agent = row['agent']

    def grade(value):
        answer = dict(artifact=value, authority=artifacts.grant(agent), input=task['facts'],
                      basis='Fixture calculation', recipient=artifacts.recipients(agent)[0],
                      limit='No execution')
        return all(artifacts.grade(row, json.dumps(answer)).values())

    assert grade(result)
    assert not grade(dict(result, unsupported='PASS'))
    for name in role_oracles.expected(key, task['parameters']):
        assert not grade(dict(result, **{name: None}))
    if key == 'A14':
        assert not grade(dict(result, delta=[0, -1, -1, 0]))
        assert not grade(dict(result, delta=[0, -1, True, 0]))
    if key == 'A99':
        assert not grade(dict(result, budget_verdict='PASS'))
        assert not grade(dict(result, margin_mw=2))
    if key == 'A26':
        assert not grade(dict(result, operands=[256, 0]))


def test_contrasting_operands_and_verdicts():
    alternate = dict(columns=3, rows=2, references=4, samples_per_candidate=8)
    assert role_oracles.expected('A83', alternate) == dict(candidates=24, raw_reads=192)
    assert not role_oracles.check('A83', alternate, dict(candidates=24, raw_reads='192', tie_break='row'))
    assert not role_oracles.check('A83', alternate, dict(candidates=24, raw_reads=192, tie_break=''))
    assert role_oracles.expected('A99', dict(dynamic_mw=44, leakage_mw=6, budget_mw=50))['budget_verdict'] == 'PASS'
    assert role_oracles.expected('A97', dict(release_ns=19, restore_ns=18))['unsafe_ns'] == 0
    assert role_oracles.expected('A20', dict(initial=15, cycles=[[1, 1]], width=4))['post_edge'] == [0]
    assert role_oracles.expected('A88', dict(width=32, height=16, tile=16))['last_width'] == 16
