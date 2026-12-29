"""Contradictory submissions must fail even with current review hashes."""
import hashlib
import json
import sys
import pytest

from tests.conftest import REPO_ROOT
from tests.structure_fixture import put, architecture, partition, implement


@pytest.fixture(autouse=True)
def scripts(monkeypatch):
    monkeypatch.syspath_prepend(str(REPO_ROOT / 'scripts'))


@pytest.mark.parametrize('audit', [None, 'Verdict: FAIL', 'Verdict: PASS with exceptions', 'Verdict: PASS\nAC10',
    'Verdict: PASS\n<!-- AC1 -->', 'Verdict: PASS\n| AC1 | FAIL |',
    'Verdict: PASS\nAC1 nonexistent run compared 0 vectors.'])
def test_audit_required_for_release(tmp_path, audit):
    from gates.phase_gate import evaluate
    from tests.structure_fixture import scope
    scope(tmp_path)
    put(tmp_path, 'reviews/phase-5-verify/final-compliance.md', 'Verdict: PASS')
    put(tmp_path, 'docs/03_uARCH/metadata/iron-requirements.json',
        [dict(id='R1', acceptance_criteria=[dict(ac_id='AC1')])])
    put(tmp_path, 'docs/05_DV/metadata/verification-tracker.json',
        [dict(status='PASS', req_ids=['R1'], ac_ids=['AC1'])])
    path = 'reviews/phase-5-verify/traceability-audit.md'
    if audit:
        put(tmp_path, path, audit)
    assert evaluate(tmp_path, 6, entry=True)['verdict'] == 'FAIL'
    from trace_audit import render
    put(tmp_path, 'reviews/formal.md', 'Verdict: PASS\nAC1 proved by induction.')
    put(tmp_path, path, 'Verdict: PASS\n' + render(tmp_path) + '\n| AC1 | report | reviews/formal.md | - | - |')
    assert evaluate(tmp_path, 6, entry=True)['verdict'] == 'PASS'
    put(tmp_path, 'reviews/formal.md', 'Verdict: PASS\n<!-- AC1 -->')
    assert evaluate(tmp_path, 6, entry=True)['verdict'] == 'FAIL'


def test_split_gate_cannot_promote_partial_or_missing_closure(tmp_path, monkeypatch):
    import verify_gate as gate
    from gates.skill_completion import CRITERIA
    from self_review import record
    from tests.structure_fixture import transfer
    a, b = 'rtl-p5a-functional-closure', 'rtl-p5b-silicon-validation'
    from tests.structure_fixture import scope
    scope(tmp_path)
    # Isolate the split policy. The real simulator path has separate integration tests.
    ok = {'check': 'fixture', 'passed': True}
    for fn in ['verify', 'coverage', 'structure_check', 'release_check']:
        monkeypatch.setattr(gate, fn, lambda *args, **kwargs: ok)
    monkeypatch.setattr(gate, 'simulation_point_checks', lambda root: [ok])
    put(tmp_path, 'docs/03_uARCH/metadata/iron-requirements.json',
        [dict(id='REQ-U-1', acceptance_criteria=[dict(ac_id='AC1')])])
    tracker = 'docs/05_DV/metadata/verification-tracker.json'
    state = '.rat/state/p5a-state.json'
    def bind():
        for skill in [a, b]:
            checks = {k: dict(basis=f'fixture bound to {k.split("-")[0]}', verdict='PASS', evidence=[tracker])
                      for k in CRITERIA[skill].split('|')}
            report = dict(verdict='PASS', summary='fixture', checks=checks, findings=[])
            record(tmp_path, skill, report | transfer(tmp_path, skill))
    def verdict(name):
        return gate.verdict(gate.skill_checks(tmp_path, name))[0]
    for status in ['PARTIAL', 'PASS']:
        put(tmp_path, tracker, [dict(status=status, req_ids=['REQ-U-1'], ac_ids=['AC1'])])
        bind()
        assert verdict(b) != 'PASS'
        put(tmp_path, state, dict(status='completed', gates=dict(p5a_exit=dict(
            verdict='pass', functional_pass=True, coverage_pass=True, traceability_pass=True))))
        bind()
        for skill in [a, b]:
            assert (verdict(skill) == 'PASS') == (status == 'PASS')
        new_state = json.loads((tmp_path / state).read_text())
        new_state['run_id'] = 'different-completed-run'
        put(tmp_path, state, new_state)
        checks = gate.skill_checks(tmp_path, b)
        assert any(c['check'] == 'P5A exit state' and not c['passed'] for c in checks)
        assert verdict(b) != 'PASS'
        put(tmp_path, state, dict(status='blocked', gates=dict(p5a_exit=dict(verdict='fail'))))
        bind()
        assert verdict(b) != 'PASS'


def test_failed_synthesis_is_not_module_evidence(tmp_path):
    from gates.documents import check_modules
    architecture(tmp_path)
    partition(tmp_path)
    implement(tmp_path)
    path = 'results/synth.log'
    log = 'ERROR: clip_limit failed synthesis. Exit code 1.'
    put(tmp_path, path, log)
    put(tmp_path, 'docs/04_RTL/metadata/synthesis.json', {'clip_limit': dict(
        log=path, method='Yosys', verdict='PASS', sha256=hashlib.sha256(log.encode()).hexdigest())})
    with pytest.raises(ValueError):
        check_modules(tmp_path, 4)


def test_synthesis_receipt_binds_exit_top_scope_and_inputs(tmp_path):
    from run_synthesis import execute, validate, reached
    architecture(tmp_path)
    partition(tmp_path)
    implement(tmp_path)
    hierarchy = 'RAT_SYNTH_TOP clip_top_wrapper\nRAT_SYNTH_MODULE clip_limit'
    with pytest.raises(ValueError):
        reached('adapter', 'clip_top_wrapper', hierarchy)
    valid = 'RAT_SYNTH_STAGE synthesis PASS\nRAT_SYNTH_STAGE check PASS\n' + hierarchy
    for i, (output, code) in enumerate([(valid, 1), (valid + '\nERROR: failed', 0),
                                        (valid.replace('clip_top', 'another_top'), 0),
                                        (valid.replace('clip_limit', 'removed'), 0)]):
        with pytest.raises(ValueError):
            execute(tmp_path, f'results/fail{i}.log', [sys.executable, '-c',
                    f'print({output!r});raise SystemExit({code})'])
    execute(tmp_path, 'results/synth.log', [sys.executable, '-c', f'print({valid!r})'])
    rows = json.loads((tmp_path / 'docs/04_RTL/metadata/synthesis.json').read_text())
    validate(tmp_path, rows)
    put(tmp_path, 'rtl/clip_limit/clip_limit.sv', 'module clip_limit; wire y; endmodule')
    with pytest.raises(ValueError):
        validate(tmp_path, rows)
    with pytest.raises(ValueError):
        reached('yosys', 'clip_top_wrapper', 'read clip_limit.sv\nEnd of script.')


def test_consumer_must_distinguish_hold_and_reset():
    from evals.roles.consume import check_vectors
    vectors = [dict(rst_n=r, enable=e, data=d, expected=q)
               for r, e, d, q in [(0, 0, 0, 0), (1, 1, 8, 8), (1, 0, 3, 8), (0, 1, 4, 0)]]
    data = dict(decision='ACCEPT', sample='post_rising_edge', vectors=vectors)
    check_vectors(data)
    for bad in [dict(sample='pre_rising_edge'), dict(vectors=vectors[:-1]),
                dict(vectors=vectors[:-1] + [dict(vectors[-1], expected=4)])]:
        with pytest.raises(ValueError):
            check_vectors(dict(data, **bad))


@pytest.mark.parametrize("raw,accepted", [
    ("RAT_CHECK_POINT test.q 256 0", True),
    ("RAT_CHECK_POINT test.q 256 1", False),
    ("RAT_CHECK_POINT test.q 0 0", False),
    ("RAT_CHECK_POINT test.q 255 0", False),
    ("RAT_CHECK_POINT other 256 0", False),
    ("RAT_CHECK_POINT test.q 256 0\nRAT_CHECK_POINT test.q 256 0", False),
    ("RAT_CHECK_POINT test.q 256 0\nRAT_CHECK_POINT other 2 1", False),
    ("RAT_CHECK_POINT test.q 256 0\n%Error: transaction mismatch", False),
    ("RAT_CHECK_POINT test.q 256 0\nRAT_RETEST_RUN old", False),
    ("No point evidence", False),
])
def test_measurement_must_match_raw_log(tmp_path, raw, accepted):
    from gates.findings import check_retest
    from gates.skill_completion import evidence_file
    from verify_evidence import digest
    put(tmp_path, 'rerun.log', 'RAT_RETEST_RUN fresh\n' + raw)
    put(tmp_path, 'retest.json', dict(kind='measurement', finding_id='F2', run_id='fresh',
        log='rerun.log', sha256=digest(tmp_path/'rerun.log'), revision='rev', verdict='PASS',
        exit_code=0, comparisons=256, mismatches=0, point_id='test.q'))
    row = dict(id='F2', failed_run_id='old', point_id='test.q', change_revision='rev',
               retest='retest.json', evidence=['retest.json', 'rerun.log'])
    if accepted:
        assert check_retest(tmp_path, row, 'rev', evidence_file)[0] == 'fresh'
    else:
        with pytest.raises(ValueError):
            check_retest(tmp_path, row, 'rev', evidence_file)


def test_hierarchy_only_is_not_synthesis():
    from run_synthesis import reached
    log = ('1. Executing HIERARCHY pass.\n=== design hierarchy ===\n'
           '   clip_top_wrapper 1\n     clip_limit 1\n\n   Number of cells: 1\nEnd of script.\n')
    with pytest.raises(ValueError):
        reached('yosys', 'clip_top_wrapper', log)


@pytest.mark.parametrize("text", [
    "REQ-U-001. Details to follow.", "REQ-U-001. To be written.",
    "REQ-U-001. 추후 작성 예정", "```text\nREQ-U-001 Clamp to 15.\n```",
    "| REQ-U-001 | TBD |\n| REQ-U-002 | Clamp to 15. |",
])
def test_incomplete_contract(tmp_path, text):
    from gates.documents import check_observations
    with pytest.raises(ValueError):
        check_observations(text, ['REQ-U-001'])


def test_structured_condition_and_result_are_local():
    from gates.documents import check_observations
    specs = {'REQ-U-001': dict(acceptance_criteria=[dict(ac_id='AC-U-1')])}
    for text in ('REQ-U-001. Details to follow.', '| REQ-U-001 | reset | TBD |',
                 '| REQ-U-001 | TBD | low |\n| REQ-U-002 | load | high |'):
        with pytest.raises(ValueError):
            check_observations(text, specs, specs)
    for text in ('| REQ-U-001 | reset | low |', 'REQ-U-001. AC-U-1 clears q on reset.',
                 '**REQ-U-001** 리셋이면, 다음 에지에서 출력이 0으로 바뀐다.',
                 'REQ-U-001 If reset is asserted, q clears on the next edge.'):
        check_observations(text, specs, specs)


def test_native_synthesis_follows_expanded_filelist(tmp_path):
    from run_synthesis import synthesis_command
    architecture(tmp_path)
    partition(tmp_path)
    implement(tmp_path)
    top = 'clip_top_wrapper'
    cmd = synthesis_command(tmp_path, ['yosys'], top)
    assert cmd[3] == ('read_verilog -sv rtl/clip_top_pkg.sv rtl/clip_limit/clip_limit.sv '
                      'rtl/clip_top_wrapper.sv; synth -top clip_top_wrapper; check -assert; stat')
    assert synthesis_command(tmp_path, cmd, top) == cmd
    for change in ['hierarchy -check -top clip_top_wrapper; stat',
                   cmd[3].replace('check -assert; ', ''), cmd[3].replace('clip_limit.sv', 'other.sv')]:
        with pytest.raises(ValueError):
            synthesis_command(tmp_path, [*cmd[:3], change], top)


def test_sampling_reviewer_checks_correction_and_owner():
    from evals.roles.consume import check_sampling
    review = dict(decision='RETURN', recipient='p5s-func-verify-orchestrator',
                  events=['RisingEdge', 'ReadOnly', 'compare'])
    check_sampling(review, 'RETURN')
    for bad in [dict(events=['RisingEdge', 'compare', 'ReadOnly']),
                dict(recipient='func-verifier'), dict(decision='ACCEPT')]:
        with pytest.raises(ValueError):
            check_sampling(dict(review, **bad), 'RETURN')


def test_standalone_p6_entry_requires_bound_p5_review(tmp_path, monkeypatch):
    import verify_gate as gate
    from tests.structure_fixture import scope
    scope(tmp_path)
    monkeypatch.setattr(gate, 'evaluate', lambda *a, **k: {'checks': [{'check': 'audit', 'passed': True}]})
    # A missing release record fails independently of the missing P5 review.
    assert gate.verdict(gate.phase_checks(tmp_path, 6, entry=True))[0] == 'FAIL'
    monkeypatch.setattr(gate, 'release_check', lambda *a: {'check': 'release scope', 'passed': True})
    assert gate.verdict(gate.phase_checks(tmp_path, 6, entry=True))[0] == 'BLOCKED'
