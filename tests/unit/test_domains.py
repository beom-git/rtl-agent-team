"""Domain contracts and specialist evidence. All logs here are synthetic."""
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from document_paths import metadata
from gates.domains import domain_check
from tests.structure_fixture import scope


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data) if not isinstance(data, str) else data, encoding='utf-8')
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize('kind', ['cdc', 'rdc', 'power'])
def test_failed_specialist_cannot_be_rebound_as_pass(tmp_path, kind):
    scope(tmp_path)
    assert domain_check(tmp_path, 5)['passed']
    assert not domain_check(tmp_path, 5, kind)['passed']
    save(tmp_path / f'reviews/phase-5-verify/{kind}-report.md', 'Verdict: FAIL')
    for phase in (5, 6):
        assert not domain_check(tmp_path, phase)['passed']


def design(root, kinds, budget=None):
    clocks = ['clk', 'slow'] if 'cdc' in kinds else ['clk']
    resets = ['rst_n', 'warm_n'] if 'rdc' in kinds else ['rst_n']
    supplies = ['AON', 'SW'] if 'power' in kinds else ['AON']
    scope(root, clocks=clocks, resets=resets, supplies=supplies, cdc='cdc' in kinds,
          rdc='rdc' in kinds, power_intent='power' in kinds, power_budget_mw=budget,
          **(dict(power_flow='behavioral', controller='external') if 'power' in kinds else {}))
    for table, ids, attrs in [
            ('clock', clocks, dict(source='PLL', relation='asynchronous')),
            ('reset', resets, dict(source='controller', clock='clk', assertion='async',
                                  release='sync', sequence='quiesce before warm reset')),
            ('power', supplies, dict(voltage='0.8 V', modes='active', controls='AON'))]:
        save(metadata(root, 2, table + '-domains.json'), dict.fromkeys(ids, attrs))
    impl = {'paths': {}}
    for kind, pair, key, details in [
            ('cdc', clocks, 'cdc.gray', dict(protocol='Gray pointer', synchronization='sync2',
                                            constraints='bus skew bounded')),
            ('rdc', resets, 'rdc.busy', dict(protection='mask', ordering='quiesce first',
                                            recovery='abort outstanding request')),
            ('power', supplies, 'power.wake', dict(isolation='clamp low', retention='save',
                                                   level_shift='equal voltage', wake='restore then release'))]:
        if kind not in kinds:
            continue
        row = {'from': pair[1], 'to': pair[0], 'source': 'tx.q', 'destination': 'rx.d',
               'test': 'tool.' + key, **details}
        if kind == 'power':
            save(metadata(root, 2, 'power-control.json'), dict(controller='external',
                 policy_owner='system', control_supply='AON', sequence='drain clamp off restore release'))
            row.update(source='u_tx.q', destination='u_guard.d', implementation='UPF_INSERTED',
                       strategy='ISO', location='parent', supply='AON.primary', control='iso_en', sense='high', clamp=0)
        save(metadata(root, 3, kind + '-crossings.json'), {'paths': {key: row}})
        impl['paths'][key] = dict(file='rtl/block.sv', instance='u_guard', pin='d')
    save(metadata(root, 3, 'module-plan.json'), {})
    save(root / 'rtl/filelist_top.f', 'block.sv')
    save(root / 'rtl/block.sv', 'module block; guard u_guard(.d(q)); endmodule')
    if 'rdc' in kinds or 'cdc' in kinds:
        impl['constraints'] = 'syn/domain.sdc'
        save(root / impl['constraints'], 'create_clock -period 10 clk')
    if 'power' in kinds:
        impl['upf'] = 'power/intent.upf'
        impl['paths']['power.wake'] = dict(file='rtl/block.sv', source='u_tx.q', destination='u_guard.d')
        save(root / 'rtl/block.sv', 'module block(input iso_en); tx u_tx(.q(q)); guard u_guard(.d(q)); endmodule')
        save(root / impl['upf'], 'create_power_domain AON -include_scope\ncreate_power_domain SW -elements {u_tx}\n'
             'set_isolation ISO -domain SW -applies_to outputs -clamp_value 0 -isolation_signal iso_en '
             '-isolation_sense high -location parent -isolation_supply AON.primary\n')
    if budget is not None:
        impl.update(activity='sim/toggle.saif', library='syn/cells.lib', min_coverage_pct=90)
        for key in ('activity', 'library'):
            save(root / impl[key], key)
    save(metadata(root, 4, 'domain-implementation.json'), impl)
    return impl


def submit(root, kind, **overrides):
    from domain_evidence import capture
    state = domain_check(root, 4)
    assert state['passed'], state
    scope_data = json.loads(metadata(root, 1, 'domain-scope.json').read_text())
    impl = json.loads(metadata(root, 4, 'domain-implementation.json').read_text())
    record = dict(kind=kind, inputs_sha256=state['inputs_sha256'], tool='fixture-engine',
                  command='fixture-run', verdict='PASS', exit_code=0, violations=0, unclassified=0,
                  paths={k: dict(test='tool.' + k, verdict='PASS')
                         for k in impl['paths'] if k.startswith(kind + '.')})
    checks, reviewers = [], []
    if kind != 'power':
        checks.append(kind)
        reviewers.append(kind + '-reviewer')
    else:
        if scope_data['power_intent']:
            checks.extend(['intent_review', 'behavioral_transitions'])
            record['power_flow'] = 'behavioral'
            record['test_inputs'] = {'sim/power/tb.sv': save(root / 'sim/power/tb.sv', 'module tb; endmodule')}
            reviewers.append('power-verifier')
        if scope_data['power_budget_mw'] is not None:
            checks.append('power_measurement')
            reviewers.append('power-analyzer')
            record.update(coverage_pct=95, total_mw=49, pvt='TT', workload='traffic')
            for key in ('activity', 'library'):
                record[key] = impl[key]
                record[key + '_sha256'] = hashlib.sha256((root / impl[key]).read_bytes()).hexdigest()
    record['checks'] = dict.fromkeys(checks, 'PASS')
    record.update(overrides)
    log = f'logs/{kind}.log'
    save(root / log, 'synthetic transcript\nRAT_DOMAIN ' + json.dumps(record))
    receipt = capture(root, log)
    report = root / f'reviews/phase-5-verify/{kind}-report.md'
    save(report, 'Verdict: PASS\nResults-SHA256: ' + receipt['results_sha256']
         + ''.join('\nReviewer: ' + reviewer for reviewer in reviewers))
    return report


@pytest.mark.parametrize('kinds,budget', [(['rdc'], None), (['cdc'], None), (['power'], None),
                                          ([], 50), (['rdc', 'cdc', 'power'], 50)])
def test_end_to_end_domain_release(tmp_path, kinds, budget):
    design(tmp_path, kinds, budget)
    for phase in range(1, 5):
        assert domain_check(tmp_path, phase)['passed']
    assert not domain_check(tmp_path, 5)['passed']
    for kind in kinds or ['power']:
        report = submit(tmp_path, kind)
        assert domain_check(tmp_path, 5, kind)['passed']
    state = domain_check(tmp_path, 5)
    assert state['passed'], state
    assert not domain_check(tmp_path, 6)['passed']
    save(metadata(tmp_path, 6, 'domain-signoff.json'), state['signoff'])
    assert domain_check(tmp_path, 6)['passed']
    save(report, report.read_text() + '\nNew finding')
    assert not domain_check(tmp_path, 6)['passed']


@pytest.mark.parametrize('change', [dict(paths={}), dict(unclassified=1), dict(violations=1),
                                    dict(tool='structural'), dict(exit_code=1), dict(verdict='FAIL'),
                                    dict(checks={'cdc': 'INCOMPLETE'})])
def test_async_fifo_incomplete_even_with_passing_review(tmp_path, change):
    design(tmp_path, ['cdc'])
    submit(tmp_path, 'cdc', **change)
    assert not domain_check(tmp_path, 5)['passed']


@pytest.mark.parametrize('change', [dict(checks={'upf': 'PASS'}), dict(total_mw=None),
                                    dict(total_mw=51), dict(coverage_pct=89), dict(activity_sha256='old')])
def test_power_checks_are_independent(tmp_path, change):
    design(tmp_path, ['power'], 50)
    submit(tmp_path, 'power', **change)
    assert not domain_check(tmp_path, 5)['passed']


@pytest.mark.parametrize('name', ['rtl/block.sv', 'syn/domain.sdc', 'power/intent.upf',
                                  'sim/toggle.saif', 'syn/cells.lib', 'logs/power.log'])
def test_changed_inputs_invalidate_results(tmp_path, name):
    design(tmp_path, ['power', 'rdc'], 50)
    submit(tmp_path, 'power')
    assert domain_check(tmp_path, 5, 'power')['passed']
    save(tmp_path / name, (tmp_path / name).read_text() + '\n')
    assert not domain_check(tmp_path, 5, 'power')['passed']


def test_same_clock_reset_and_missing_pointer_synchronizer(tmp_path):
    scope(tmp_path, resets=['rst_n', 'warm_n'])
    assert not domain_check(tmp_path, 1)['passed']
    design(tmp_path, ['cdc'])
    save(tmp_path / 'rtl/block.sv', 'module block; assign d = q; /* u_guard */ endmodule')
    result = domain_check(tmp_path, 4)
    assert not result['passed'] and 'u_guard' in result['reason']


def test_missing_scope_and_undeclared_clock(tmp_path):
    assert not domain_check(tmp_path, 1)['passed']
    scope(tmp_path)
    save(tmp_path / 'rtl/filelist_top.f', 'block.sv')
    save(tmp_path / 'rtl/block.sv', 'always_ff @(posedge slow) q <= d;')
    save(metadata(tmp_path, 3, 'module-plan.json'), {})
    assert not domain_check(tmp_path, 4)['passed']


def test_split_reviews_bind_only_their_domain_outputs(tmp_path):
    from gates.skill_completion import CRITERIA, inputs, P5A
    from self_review import record
    from tests.structure_fixture import transfer
    from verify_gate import specialist_reviews, verdict
    design(tmp_path, ['cdc', 'rdc'])
    baseline = inputs(tmp_path, 5, P5A)
    for kind in ['rdc', 'cdc']:
        report = submit(tmp_path, kind)
        skill = f'rtl-p5s-{kind}-verify'
        rows = {key: dict(basis='path check ' + key.split('-')[0], verdict='PASS',
                          evidence=[str(report.relative_to(tmp_path))])
                for key in CRITERIA[skill].split('|')}
        decision = dict(verdict='PASS', summary='reviewed', checks=rows, findings=[])
        record(tmp_path, skill, decision | transfer(tmp_path, skill))
    assert baseline == inputs(tmp_path, 5, P5A)
    state = domain_check(tmp_path, 5)
    assert state['passed']
    assert verdict(specialist_reviews(tmp_path, [state]))[0] == 'PASS'
    save(report, report.read_text() + '\nChanged observation')
    failed = [r['check'] for r in specialist_reviews(tmp_path, [state]) if not r['passed']]
    assert 'cdc self-review' in failed and 'rdc self-review' not in failed
    save(tmp_path / 'rtl/block.sv', 'module replacement; endmodule')
    assert baseline != inputs(tmp_path, 5, P5A)


def test_no_false_pass_on_rewritten_summary(tmp_path):
    design(tmp_path, ['rdc'])
    report = submit(tmp_path, 'rdc', violations=1)
    path = metadata(tmp_path, 5, 'rdc-results.json')
    result = json.loads(path.read_text())
    old = hashlib.sha256(path.read_bytes()).hexdigest()
    new = save(path, dict(result, violations=0))
    save(report, report.read_text().replace(old, new))
    assert 'adapter record' in domain_check(tmp_path, 5)['reason']


def test_partial_reset_and_power_require_real_policy_fields(tmp_path):
    design(tmp_path, ['rdc', 'power'])
    for kind, field in [('rdc', 'recovery'), ('power', 'isolation')]:
        path = metadata(tmp_path, 3, kind + '-crossings.json')
        data = json.loads(path.read_text())
        row = next(iter(data['paths'].values()))
        before = row[field]
        row[field] = 'TBD'
        save(path, data)
        assert field in domain_check(tmp_path, 3)['reason']
        row[field] = before
        save(path, data)
    assert domain_check(tmp_path, 3)['passed']


@pytest.mark.parametrize('binding,valid', [
    ('.d(req)', True), ('.d(select(a, b))', True), ('.d(  )', False),
    ('.other(d)', False), ('.other(x.d(req))', False), ('.other(req) /* .d(q) */', False),
    ('.other(".d(q)")', False), ('.different(req)', False),
])
def test_binding_requires_port_on_the_selected_instance(tmp_path, binding, valid):
    design(tmp_path, ['cdc'])
    save(tmp_path / 'rtl/block.sv', 'module block; guard u_else(.d(req)); '
         f'guard #(.N(1)) u_guard({binding}, .clk(clk)); endmodule')
    assert domain_check(tmp_path, 4)['passed'] is valid


def test_upf_endpoints_and_scope(tmp_path):
    impl = design(tmp_path, ['power'])
    assert domain_check(tmp_path, 4)['passed']
    path = tmp_path / 'rtl/block.sv'
    original = path.read_text()
    for changed in [original.replace('.d(q)', '.d(other)'), original.replace('iso_en', 'unrelated')]:
        save(path, changed)
        assert not domain_check(tmp_path, 4)['passed']
    save(path, original)
    impl['paths']['power.wake']['instance'] = 'u_iso'
    save(metadata(tmp_path, 4, 'domain-implementation.json'), impl)
    assert not domain_check(tmp_path, 4)['passed']


@pytest.mark.parametrize('change', [('clamp_value 0', 'clamp_value 1'),
                                    ('isolation_sense high', 'isolation_sense low'),
                                    ('-location parent', '-location self'),
                                    ('AON.primary', 'SW.primary'),
                                    ('set_isolation ISO', 'set_level_shifter EXTRA -domain SW '
                                     '-applies_to outputs\nset_isolation ISO'),
                                    ('-domain SW', '-domain AON'), ('iso_en', 'wrong')])
def test_isolation_policy_must_match_upf(tmp_path, change):
    design(tmp_path, ['power'])
    path = tmp_path / 'power/intent.upf'
    save(path, path.read_text().replace(*change))
    assert not domain_check(tmp_path, 4)['passed']


def test_behavioral_evidence_is_not_upf_signoff(tmp_path):
    design(tmp_path, ['power'])
    submit(tmp_path, 'power', power_flow='native_upf')
    assert not domain_check(tmp_path, 5)['passed']
    submit(tmp_path, 'power')
    save(tmp_path / 'sim/power/tb.sv', 'different')
    assert not domain_check(tmp_path, 5)['passed']


def test_ppu_pcsm_profile(tmp_path):
    design(tmp_path, ['power'])
    spec = metadata(tmp_path, 1, 'domain-scope.json')
    save(spec, dict(json.loads(spec.read_text()), controller='ppu_pcsm'))
    assert not domain_check(tmp_path, 2)['passed']
    path = metadata(tmp_path, 2, 'power-control.json')
    control = dict(json.loads(path.read_text()), controller='ppu_pcsm', pcsm_owner='sequencer',
                   device_channel='Q', pcsm_channel='P', switched_supply='SW',
                   quiescence='hold', switch_feedback='good', retention='none required')
    save(path, dict(control, pcsm_channel='Q'))
    assert not domain_check(tmp_path, 2)['passed']
    save(path, control)
    assert domain_check(tmp_path, 2)['passed']
    assert not domain_check(tmp_path, 3)['passed']
    path = metadata(tmp_path, 3, 'power-crossings.json')
    save(path, dict(json.loads(path.read_text()), transition=dict(
        shutdown='quiesce first', restart='power first', denial='stay on', timeout='hold safe')))
    assert domain_check(tmp_path, 4)['passed']
    submit(tmp_path, 'power')
    assert not domain_check(tmp_path, 5)['passed']


def test_pcsm_sequence_and_adverse_traces():
    from gates.power import pcsm_trace
    rows = [f'RAT_PCSM {i} {state} {req} {ack} 1 1 {good}'
            for i, (state, req, ack, good) in enumerate(
                [(s, q, a, g) for s, g in [('0000', 0), ('0008', 1)]
                 for q, a in ['10', '11', '01', '00']])]
    pcsm_trace(rows)
    for i, edit in [(0, '00'), (1, '01'), (3, '11'), (7, '10')]:
        bad = rows.copy()
        bad[i] = bad[i].rsplit(' ', 2)[0] + ' ' + ' '.join(edit)
        with pytest.raises(ValueError):
            pcsm_trace(bad)
    for invalid in [[], [r.replace('0000', '0008') for r in rows],
                    [rows[0], rows[1][:-1] + '1', *rows[2:]], rows[1:], rows[:-1], rows[:1] + rows[2:],
                    [rows[0], rows[1].replace('0000', '0008'), *rows[2:]]]:
        with pytest.raises(ValueError):
            pcsm_trace(invalid)


@pytest.mark.parametrize('mode', ['NONE', 'RTL_INSTANTIATED'])
def test_exempt_power_path_must_be_outside_strategy(tmp_path, mode):
    impl = design(tmp_path, ['power'])
    key = 'power.wake'
    spec = metadata(tmp_path, 3, 'power-crossings.json')
    data = json.loads(spec.read_text())
    row = data['paths'][key]
    row.pop('strategy')
    row.update(implementation=mode, rationale='verified exception')
    save(spec, data)
    if mode == 'RTL_INSTANTIATED':
        save(tmp_path / 'rtl/block.sv', 'module block; tx u_tx(.q(q)); '
             'iso u_iso(.A(q),.Z(z)); guard u_guard(.d(z)); endmodule')
        impl['paths'][key].update(instance='u_iso', input_pin='A', output_pin='Z')
        save(metadata(tmp_path, 4, 'domain-implementation.json'), impl)
    assert not domain_check(tmp_path, 4)['passed']
    upf = tmp_path / impl['upf']
    save(upf, upf.read_text().strip() + ' -exclude_elements {u_tx/q}\n')
    assert domain_check(tmp_path, 4)['passed']


@pytest.mark.parametrize('flow', ['native_upf', 'mapped'])
def test_native_reports_bound_to_selected_flow(tmp_path, flow):
    design(tmp_path, ['power'])
    spec = metadata(tmp_path, 1, 'domain-scope.json')
    save(spec, dict(json.loads(spec.read_text()), power_flow=flow))
    keys = ['static_lp', 'native_sim']
    checks = ['static_lp', 'upf_transitions']
    if flow == 'mapped':
        keys.extend(['mapping', 'pg'])
        checks.extend(['cell_mapping', 'supply_connectivity'])
    reports = {key: f'logs/{key}.rpt' for key in keys}
    inputs = {name: save(tmp_path / name, 'synthetic ' + name) for name in reports.values()}
    args = dict(power_flow=flow, checks=dict.fromkeys(checks, 'PASS'), test_inputs=inputs)
    submit(tmp_path, 'power', **args)
    assert not domain_check(tmp_path, 5)['passed']
    submit(tmp_path, 'power', **args, reports=dict(reports, native_sim=reports['static_lp']))
    assert not domain_check(tmp_path, 5)['passed']
    submit(tmp_path, 'power', **args, reports=reports)
    assert domain_check(tmp_path, 5)['passed']
    save(tmp_path / reports[keys[-1]], 'modified')
    assert not domain_check(tmp_path, 5)['passed']


@pytest.mark.parametrize('change', [('u_tx', 'u_other'), ('-domain SW', '-domain SW -elements {u_other/q}')])
def test_strategy_must_apply_to_endpoint(tmp_path, change):
    impl = design(tmp_path, ['power'])
    upf = tmp_path / impl['upf']
    save(upf, upf.read_text().replace(*change))
    assert not domain_check(tmp_path, 4)['passed']
