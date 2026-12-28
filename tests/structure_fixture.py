"""Minimal P1-P4 hierarchy for gate and checkpoint tests."""
import json


def put(root, path, value):
    file = root / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(value if isinstance(value, str) else json.dumps(value))


def architecture(root):
    if not (root / 'docs/01_SPEC/metadata/iron-requirements.json').exists():
        put(root, 'docs/01_SPEC/metadata/iron-requirements.json', [{'id': 'REQ-F-001'}])
    put(root, 'docs/02_ARCH/metadata/functional-groups.json', {
        'ip': 'clip', 'groups': [dict(name='clip_limit', responsibility='Saturate',
                                     states=[], interface='x to y', requirements=['REQ-F-001'])]})


def partition(root):
    put(root, 'docs/03_uARCH/metadata/module-plan.json', {
        'modules': [dict(name='clip_limit', group='clip_limit', rationale='Atomic clamp', requirements=['REQ-F-001'],
                         interface='x to y', timing='combinational')], 'models': []})


def implement(root):
    put(root, 'rtl/clip_top_wrapper.sv', 'module clip_top_wrapper; clip_limit u_limit(); endmodule')
    put(root, 'rtl/clip_top_pkg.sv', 'package clip_top_pkg; endpackage')
    put(root, 'rtl/clip_limit/clip_limit.sv', 'module clip_limit; endmodule')
    put(root, 'rtl/filelist_clip_limit.f', 'rtl/clip_limit/clip_limit.sv')
    put(root, 'rtl/filelist_top.f', 'rtl/clip_top_pkg.sv\n-f rtl/filelist_clip_limit.f\nrtl/clip_top_wrapper.sv\n')
