"""Minimal P1-P4 hierarchy for gate and checkpoint tests."""
import json


def put(root, path, value):
    file = root / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(value if isinstance(value, str) else json.dumps(value))


def physical_plan(root):
    put(root, 'docs/02_ARCH/metadata/physical-plan.json', {
        key: dict(owner='integration', tool=key + ' engine', site_inputs=['technology library'],
                  acceptance='No unresolved violations', reason='RTL scope only')
        for key in ('mapping', 'place_route', 'sta', 'ppa')})


def release_status(root):
    put(root, 'docs/05_DV/metadata/release-status.json', dict(
        functional='PASS', synthesis='PASS', cdc='NOT_APPLICABLE', rdc='NOT_APPLICABLE',
        power='NOT_APPLICABLE', cdc_signoff='NOT_APPLICABLE', rdc_signoff='NOT_APPLICABLE',
        low_power_cells='NOT_APPLICABLE', mapping='DEFERRED', place_route='DEFERRED',
        sta='DEFERRED', ppa='DEFERRED'))


def architecture(root):
    physical_plan(root)
    if not (root / 'docs/01_SPEC/metadata/iron-requirements.json').exists():
        put(root, 'docs/01_SPEC/metadata/iron-requirements.json', [{'id': 'REQ-F-001'}])
    put(root, 'docs/02_ARCH/metadata/functional-groups.json', {
        'ip': 'clip', 'connections': [['ext_input', 'clip_limit', 'i_x', 'async', 'sample operand']], 'groups': [dict(name='clip_limit', responsibility='Saturate',
                                     states=[], interface='x to y', requirements=['REQ-F-001'])]})


def partition(root):
    put(root, 'docs/03_uARCH/metadata/module-plan.json', {
        'stateless_reason': 'Pure combinational clamp', 'modules': [dict(name='clip_limit', group='clip_limit', rationale='Atomic clamp', requirements=['REQ-F-001'],
                         interface='x to y', timing='combinational', ports={'i_x': 'input logic'},
                         reset='stateless', priority='carry first', latency='zero')], 'models': []})


def implement(root):
    put(root, 'rtl/clip_top_wrapper.sv', 'module clip_top_wrapper; clip_limit u_limit(); endmodule')
    put(root, 'rtl/clip_top_pkg.sv', 'package clip_top_pkg; endpackage')
    put(root, 'rtl/clip_limit/clip_limit.sv', 'module clip_limit(input logic i_x); endmodule')
    put(root, 'rtl/filelist_clip_limit.f', 'rtl/clip_limit/clip_limit.sv')
    put(root, 'rtl/filelist_top.f', 'rtl/clip_top_pkg.sv\n-f rtl/filelist_clip_limit.f\nrtl/clip_top_wrapper.sv\n')


def scope(root, **changes):
    data = dict(required_physical=[], clocks=['clk'], resets=['rst_n'], supplies=['VDD'], power_budget_mw=None,
                cdc=False, rdc=False, power_intent=False,
                rationale=dict(cdc='Inputs synchronous', rdc='Common reset tree',
                               power_intent='Always on at one voltage', budget='No power target'))
    data.update(changes)
    put(root, 'docs/01_SPEC/metadata/domain-scope.json', data)


def handoff(root, n, main='REQ-F-001: output includes carry.', req='REQ-F-001', count=1):
    import hashlib
    name = ('SPEC', 'ARCH', 'uARCH', 'RTL', 'DV', 'REVIEW')[n - 1]
    d = f'docs/0{n}_{name}/'
    put(root, d + 'agent/handoff.md', '## Decision\nUse carry\n## Challenge\nTest [carry](../../01_SPEC/metadata/iron-requirements.json)\n## Transfer\nCheck overflow')
    rows = {
        2: (2, 'REQ-F-001 | Clamp | Wrap | Preserve monotonicity | Carry logic'),
        3: (3, 'clip | 0 | cycles | Apply operand | Combinational result'),
        4: (2, 'clip_limit | i_x | Carry check | unreported | Adapter lacks local statistics'),
        5: (1, f'clip.compare | {count} | Overflow | Saturate | Wrap'),
        6: (4, f'clip.compare | {count} | Low / Boundary only | DV | Sweep all operands'),
    }
    index, row = rows.get(n, (0, ''))
    table = '\n| A | B | C | D | E |\n|---|---|---|---|---|\n| ' + row + ' |\n'
    links = ['', '', 'figures/interfaces.md', 'timing/sequence.md', 'modules/clip_limit.md',
             'testcases/index.md', 'figures/quality.md']
    if n > 1:
        main += f' [Details]({links[n]})'
    if n == 3:
        main += ' ![Timing](timing/sequence.svg)'
    put(root, d + f'CHIP_{name}_v1.0.md', main + '\n' + ''.join(
        f'## {i}. Topic\nObservation {i} [spec](../01_SPEC/metadata/iron-requirements.json)\n' + (table if i == index else '')
        for i in range(1, 6 if n in (1, 6) else 5)))
    if n == 3:
        put(root, 'reviews/phase-3-uarch/uarch-review.md', 'Verdict: PASS\nCombinational response')
        put(root, d + 'metadata/wavedrom.json', {'signal': [
            dict(name='x', wave='1'), dict(name='out', wave='1')]})
        record = dict(vector='clip', response='out', active='1', model='bfm/clip.cpp', oracle=d + 'timing/reference.txt', log='results/bfm.log',
                      derivation='combinational', unit='cycles')
        put(root, record['oracle'], 'clip 0')
        put(root, record['log'], 'RAT_TIMING clip 0\nRAT_TIMING_FAULT clip 1')
        record['sha256'] = {record[k]: hashlib.sha256((root / record[k]).read_bytes()).hexdigest()
                            for k in ['oracle', 'log', 'model']}
        put(root, d + 'metadata/timing-checks.json', record)
    if n == 4:
        page = root / d / 'CHIP_RTL_v1.0.md'
        page.write_text(page.read_text() + '\n[Inputs](metadata/physical-inputs.json)\n')
        put(root, d + 'metadata/logic.json', dict(clip_limit=dict(
            registers=[], registers_reason='Stateless', critical_path='Input to output',
            combinational=[['i_x', 'Overflow', 'Clamp']])))
    if n == 5:
        release_status(root)
        path = 'results/adverse.log'
        put(root, path, 'RAT_DETECTED carry overflow')
        put(root, d + 'metadata/adverse-tests.json', [dict(id='carry', point='clip.compare', kind='response', reason='Expected saturation', requirement=req,
            expected='overflow', log=path, sha256=hashlib.sha256((root / path).read_bytes()).hexdigest())])

    if n > 1 and (n != 5 or (root / 'sim/verification-points.json').exists()):
        publish_details(root, n)


def publish_details(root, n):
    import subprocess, sys
    from pathlib import Path
    cli = Path(__file__).resolve().parents[1] / 'scripts/render_details.py'
    subprocess.run([sys.executable, '-B', str(cli), '--root', str(root), '--phase', str(n)], check=True)


def transfer(root, skill, passed=True):
    """A fixture explicitly supplies the recipient decision for this revision."""
    from gates.handoff import template
    from gates.skill_completion import inputs, scope
    row = template(skill)
    row.update(report='ACCEPT', next_action='Reconcile current run', limit='Fixture scope only')
    if passed:
        row.update(original='ALLOW', action='FORWARD')
    else:
        row.update(correction_owner='spec-analyst', correction_task='spec')
    return dict(revision=inputs(root, scope(skill), skill), handoff=row)
