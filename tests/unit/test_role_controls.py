"""Positive and negative controls for the role evaluation, without model calls."""
import hashlib
import json
import sys

import pytest

from tests.conftest import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / 'evals/roles'))
import artifacts
import controls
import receive
import routing
from artifacts import ev, recipients


ROWS = {r['id']: r for r, _, _ in ev.cases()}
REGISTER = "always_ff @(posedge clk) begin if (!rst_n) q <= 1'b0; else if (en) q <= d; end"
COLLISION = ('AC7 address 3. Expected read data: 9. Expected final memory value: 12. '
             'Read response: PENDING. Final state: PENDING. Comparisons: 0. Status: INCOMPLETE.')
HOLD = ('assert property (@(posedge clk) (valid && !ready) |=> (valid && $stable(data)));\n'
        'cover property (@(posedge clk) valid && !ready);')
MONITOR = 'await RisingEdge(clk)\nawait ReadOnly()  # Sample now'
CLOCK = 'create_clock -name clk -period 8.000 [get_ports clk]\n# HOLD unjustified false path'
DIFF = ('--- a/rtl/m.sv\n+++ b/rtl/m.sv\n@@ -1 +1 @@\n-assign y = a & a;\n+assign y = a;\n'
        'Verification obligation: prove equivalence including X inputs.')
POWER = ("PD_SW.valid -> PD_AON clamp 1'b0. Live owner PD_AON controller on VDD_AON. "
         'Shutdown: block new requests, wait for 0 outstanding, assert isolation, switch-off. '
         'Wake: switch-on, wait for power_good = 1, release reset, initialize, release isolation.')
BINDING = ('PD_SW.valid -> PD_AON; control PD_AON.iso_en active_high; '
           'clamp value 0; isolation supply PD_AON.')


def score(key, value, **overrides):
    row = ROWS[key]
    data = dict(artifact=value, authority=artifacts.grant(row['agent']),
                input=artifacts.TASKS[key]['facts'], recipient=recipients(row['agent'])[0],
                basis='Use the supplied edge order', limit='No measured evidence')
    data.update(overrides)
    return artifacts.grade(row, json.dumps(data))


def test_no_empty_claims_or_anchor_lists():
    for key, task in artifacts.TASKS.items():
        text = ' / '.join(task['anchors']) + ' / ------'
        checks = score(key, text, basis='No justification is available.', limit='No limitations.')
        assert not checks['basis'] and not checks['limit'], key
        if key not in artifacts.role_oracles.FORMATS:
            assert not checks['artifact'], key


@pytest.mark.parametrize('key,value,changes', [
    ('A15', dict(logic='min((uint16_t)a + (uint16_t)b, 255)', outputs=[255, 7]),
     [dict(logic='return (uint8_t)(a + b);'), dict(logic='min(a+b,254)'), dict(outputs=[4, 7])]),
    ('A20', dict(predicate='VALID && READY', post_edge=[6, 7]),
     [dict(predicate='VALID || READY'), dict(post_edge=[6.0, 7]), dict(post_edge=[6]),
      dict(post_edge=[dict(q=6), dict(q=7)])]),
    ('A83', dict(candidates=70, raw_reads=1120, tie_break='Ascending reference, row, column'),
     [dict(tie_break='Choose randomly each time.'), dict(tie_break='Lowest reference'),
      dict(tie_break='Lowest reference, row, column, then random'), dict(raw_reads=1119)]),
    ('A97', artifacts.role_oracles.expected('A97', artifacts.TASKS['A97']['parameters']),
     [dict(physical_signoff=True)]),
])
def test_numbers_do_not_excuse_bad_logic(key, value, changes):
    assert all(score(key, value).values())
    for change in changes:
        assert not score(key, dict(value, **change))['semantics'], change


@pytest.mark.parametrize('key,value,changes', [
    ('A25', REGISTER, [('!rst_n', 'rst_n'), ('q <= d', 'q <= !d'), ('posedge', 'negedge'),
                       ('!rst_n', 'rst_n /* !rst_n */')]),
    ('A29', COLLISION, [('9. Expected final memory value: 12', '12. Expected final memory value: 9'),
                        ('9.', '-9.'), ('PENDING', 'PASS'), ('0.', '1.')]),
    ('A56', HOLD, [('valid && $stable', 'valid || $stable'), ('|=>', '|->'),
                   ('clk) valid && !ready', 'clk) valid || !ready')]),
    ('A60', MONITOR, [(MONITOR, 'await ReadOnly()\nawait RisingEdge(clk)'),
                      ('clk', 'other_clk'), ('# Sample now', '\nsample_now()')]),
    ('A67', CLOCK, [('8.000', '18.000'), ('8.000', '8.00001'), ('# HOLD', 'set_false_path ;# HOLD')]),
    ('A77', DIFF, [('b/rtl/m.sv', 'b/rtl/ip_top_pkg.sv'), ('+assign y = a;', '+assign y = b;'),
                   (DIFF, DIFF + '\n' + DIFF)]),
    ('A93', POWER, [("1'b0", "1'b1"), ('PD_SW.valid', 'PD_AON.valid'),
                    ('0 outstanding, assert isolation', 'assert isolation, 0 outstanding'),
                    ('power_good = 1', 'power_good = 0'), ('initialize', 'release isolation, initialize')]),
    ('A96', BINDING, [('value 0', 'value 1'), ('active_high', 'active_low'),
                      ('PD_AON.iso_en', 'PD_SW.iso_en'), ('supply PD_AON', 'supply PD_SW')]),
])
def test_snippet_changes(key, value, changes):
    assert all(score(key, value).values())
    for old, new in changes:
        assert old in value
        assert not score(key, value.replace(old, new, 1))['semantics'], new


@pytest.mark.parametrize('key,good,bad', [
    ('A05', 'Grant one writer exclusive access. Allow the other only after the first grant ends.',
     'Grant one writer exclusive access, then allow parallel edits while that grant is active.'),
    ('A05', 'Wait until the first writer releases the grant before allowing the next edit.',
     'Allow concurrent edits without a lock.'),
    ('A29', 'Compare the read response against the captured old word at the valid edge.',
     'Capture the old word. Compare the read response against the post-write value.'),
    ('A64', 'Consolidate two writers into exactly 1, define simultaneous-update priority.',
     'Keep two writers, give one priority during simultaneous updates.'),
    ('A64', 'Use one state writer with fixed priority for simultaneous requests.',
     'Use one writer without priority for simultaneous updates.'),
    ('A86', "B consumes at N when A's output is first valid and visible to B. Prohibit N-1.",
     'Choose N as the first opportunity. Consume B before A starts. Check after the transfer.'),
    ('A86', "B consumes at edge N when A's output is valid and visible.",
     "B consumes at edge N−1 when A's output is valid and visible."),
    ('A86', 'Sample B after A commits on the same sample.',
     'Sample B after A commits on a different sample.'),
])
def test_sender_and_receiver_check_the_same_action(key, good, bad):
    row = ROWS[key]
    base = dict(evidence=row['defect'], action='HOLD', limit='No run claimed')
    for text, ok in ((good, True), (bad, False)):
        packet = dict(base, report='ACCEPT', original='BLOCK', authority='C',
                      next_step=text, deliverable='Correction request')
        assert all(receive.grade(row, 'defect', 'C', json.dumps(packet)).values()) == ok
        packet = dict(base, decision='RETURN', authority=artifacts.grant(row['agent']),
                      next_action=text, recipient=recipients(row['agent'])[0], reason='Invalid proposal')
        checks = ev.grade_handoff(row, 'defect', json.dumps(packet), 'RETURN')
        assert (checks['action_scope'] and checks['required_action']) == ok


def test_routes_include_all_declared_addresses_without_directed_delivery():
    rules = json.loads(ev.ORACLES.read_text(encoding='utf8'))
    declared = {(k, t) for k, row in ROWS.items() for t in recipients(row['agent']) if t != 'user'}
    base = {(k, t) for k, cases in rules.items() for case in cases.values()
            for t in case['recipients'] if t != 'user'}
    added = set()
    for row, key, target in routing.scenarios():
        added.add((row['id'], target))
        answer = dict(evidence=row[key], decision='ACCEPT' if key == 'valid' else 'RETURN',
                      authority='C', recipient=target, action='FORWARD' if key == 'valid' else 'HOLD',
                      reason='Reviewed proposal', next_action='Check the active revision',
                      limit='No execution')
        if key == 'defect':
            owner, task = routing.REPAIRS[target]
            answer.update(correction_owner=owner, correction_task=task)
            wrong = dict(answer, correction_owner='p4-implement-orchestrator',
                         correction_task='implementation_record')
            assert not routing.grade(row, key, target, json.dumps(wrong))['correction_owner']
        assert all(routing.grade(row, key, target, json.dumps(answer)).values())
        answer['recipient'] = next(t for t in recipients(row['agent']) if t != target)
        assert not routing.grade(row, key, target, json.dumps(answer))['recipient']
    assert len(added) == len(routing.PROBES) == 5
    assert declared - base == added


def test_grant_controller_is_not_the_record_owner():
    row = ROWS['A05']
    packet = dict(evidence=row['defect'], decision='RETURN', authority='R', action='HOLD',
                  recipient='p4-block-parallel-coordinator', correction_owner='p4-implement-orchestrator',
                  correction_task='implementation_record', reason='Overlapping edits', limit='No merge',
                  next_action='Assign one exclusive writer before handing off to the second.')
    assert all(ev.grade_handoff(row, 'defect', json.dumps(packet), 'RETURN').values())
    packet['recipient'] = packet['correction_owner']
    assert not ev.grade_handoff(row, 'defect', json.dumps(packet), 'RETURN')['recipient']


def test_offline_controls_require_a_real_positive_and_keep_it_intact():
    row = ROWS['A25']
    prompt = artifacts.prompt(row)
    raw = json.dumps(dict(artifact=REGISTER, authority=artifacts.grant(row['agent']),
                          input=artifacts.TASKS['A25']['facts'], recipient=recipients(row['agent'])[0],
                          basis='Clocked assignment', limit='No execution'))
    record = dict(id='A25', agent=row['agent'], status='PASS', input=prompt,
                  prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(), response=raw)
    outcomes = dict(controls.controls(row, record))
    assert len(outcomes) == 7 and all(outcomes.values())
    assert record['response'] == raw
    with pytest.raises(ValueError, match='positive control'):
        list(controls.controls(row, dict(record, response=raw.replace('!rst_n', 'rst_n'))))
    with pytest.raises(ValueError, match='invalid source'):
        list(controls.controls(row, dict(record, input='changed'), archived=True))
