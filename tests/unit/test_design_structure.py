"""Regression cases for ownership, model substitution and evidence boundaries."""
import json
import shutil
import subprocess

import pytest

from tests.conftest import REPO_ROOT
from tests.structure_fixture import architecture, partition, implement, put
from tests.unit.test_simulation_points import cli, plan, point, run_record

GROUPS = 'docs/02_ARCH/metadata/functional-groups.json'
PLAN = 'docs/03_uARCH/metadata/module-plan.json'


def check(root, number):
    result = cli('gates/phase_gate.py', '--root', root, '--phase', number)
    return json.loads(result.stdout)['checks'][-1]


def replace(root, file, before, after):
    path = root / file
    text = path.read_text()
    assert before in text
    path.write_text(text.replace(before, after))


def test_state_owner_and_p1_coverage(tmp_project):
    root = tmp_project
    architecture(root)
    assert check(root, 2)['passed']
    data = json.loads((root / GROUPS).read_text())
    group = data['groups'][0]
    group['states'] = ['pending']
    data['groups'].append(dict(group, name='clip_csr'))
    put(root, GROUPS, data)
    assert 'multiple owners' in check(root, 2)['reason']
    group['states'] = []
    put(root, GROUPS, data)
    put(root, 'docs/01_SPEC/metadata/iron-requirements.json', [{'id': 'REQ-F-001'}, {'id': 'REQ-F-002'}])
    assert 'unallocated' in check(root, 2)['reason']


def test_stateless_leaf_without_model_and_bad_rationale(tmp_project):
    root = tmp_project
    architecture(root)
    partition(root)
    implement(root)
    assert check(root, 4)['passed']
    replace(root, PLAN, 'Atomic clamp', ' ')
    assert 'rationale' in check(root, 3)['reason']


@pytest.fixture
def demo(tmp_project):
    root = tmp_project
    starter = REPO_ROOT / 'skills/rat-init-project/templates/starter'
    for tree in ('rtl', 'models'):
        shutil.copytree(starter / tree, root / tree)
    shutil.copy(REPO_ROOT / 'skills/systemverilog/templates/demo_ram_1rw.sv', root / 'models/rams')
    architecture(root)
    replace(root, GROUPS, 'clip', 'demo')
    replace(root, GROUPS, 'demo_limit', 'demo_buffer')
    replace(root, GROUPS, 'Saturate', 'Buffer data')
    replace(root, GROUPS, '"states": []', '"states": ["write_index"]')
    common = dict(interface='data', timing='sync', reset='async')
    resources = [dict(common, kind='cell', name=name, point='demo.words')
                 for name in ('demo_sync2', 'demo_icg')]
    resources.extend([
        dict(common, kind='primitive', name='demo_ram_1rw'),
        dict(common, kind='ram', name='demo_words_ram', ports='1rw', width=8, depth=16,
             latency=1, clocks='clk', mask='none', collision='old', point='demo.words')])
    put(root, PLAN, dict(modules=[dict(common, name=name, group='demo_buffer', rationale=why)
                                 for name, why in [('demo_buffer', 'own writes'),
                                                   ('demo_write_index', 'sequential addresses')]],
                         models=resources))
    plan(root, point('demo.words', 'scoreboard', inputs=[PLAN], source='P3 memory contract',
                     trigger='Enable writes after synchronization, read two words then disable',
                     expected_result='Addresses 0 and 1 hold 35 and ca hex, disabled reads hold',
                     basis='Readback through the gated clock exercises the full storage path'))
    return root


@pytest.mark.parametrize('file,old,new,message', [
    (PLAN, '"width": 8', '"width": 9', 'WIDTH=9'),
    (PLAN, '"collision": "old"', '"collision": ""', 'collision'),
    (PLAN, '"demo.words"', '"missing"', 'contract'),
    (PLAN, '"kind": "ram"', '"kind": "module"', 'models/rams'),
    ('rtl/demo_buffer/demo_buffer.sv', 'demo_words_ram', 'demo_ram_1rw', 'bypassed'),
    ('rtl/demo_top_wrapper.sv', 'demo_sync2', 'DW_sync', 'vendor'),
    ('rtl/demo_top_wrapper.sv', 'endmodule', 'always_ff @(posedge clk) a <= b; endmodule', 'state'),
    ('rtl/demo_top_wrapper.sv', 'demo_buffer u_buffer', 'demo_write_index u_index', 'boundary'),
    ('models/filelist_models.f', 'models/cells/demo_icg.sv', '', 'missing'),
    ('models/filelist_models.f', 'models/cells/demo_icg.sv', 'models/cells/demo_icg.sv\nmodels/cells/demo_icg.sv', 'duplicate'),
    ('models/rams/demo_words_ram.sv', 'module demo_words_ram', 'module words', 'declaration'),
])
def test_release_violations(demo, file, old, new, message):
    assert check(demo, 4)['passed']
    replace(demo, file, old, new)
    result = check(demo, 4)
    assert not result['passed'] and message in result['reason'], result


def test_models_cannot_be_attested_by_an_unrelated_run(demo):
    run = run_record(demo, 'other', 'RAT_CHECK_POINT demo.words 1 0')
    put(demo, 'docs/05_DV/metadata/judgment.json', {'simulation_runs': [run]})
    assert 'unverified' in check(demo, 5)['reason']


def test_optional_complete_replaceable_module(demo):
    design = json.loads((demo / PLAN).read_text())
    design['models'].append(dict(kind='module', name='demo_multiplier', point='demo.words',
                                 interface='unsigned', timing='one cycle', reset='zero'))
    put(demo, PLAN, design)
    put(demo, 'models/modules/demo_multiplier.sv', 'module demo_multiplier; endmodule')
    replace(demo, 'models/filelist_models.f', 'models/cells/demo_sync2.sv',
            'models/modules/demo_multiplier.sv\nmodels/cells/demo_sync2.sv')
    assert 'unused' in check(demo, 4)['reason']
    replace(demo, 'rtl/demo_buffer/demo_buffer.sv', 'endmodule',
            'demo_multiplier u_multiplier(); endmodule')
    assert check(demo, 4)['passed']


@pytest.mark.skipif(not shutil.which('iverilog'), reason='Icarus required')
def test_measured_model_contract_and_stale_binding(demo):
    bench = 'sim/top/tb_top_module.sv'
    put(demo, bench, (REPO_ROOT / 'skills/rat-init-project/templates/starter' / bench).read_text())
    replace(demo, bench, '$display("RAT_SIM_PASS")',
            '$display("RAT_CHECK_POINT demo.words 1 0"); $display("RAT_SIM_PASS")')
    subprocess.run(['bash', REPO_ROOT / 'scripts/run_sim.sh', '--sim', 'iverilog',
                    '--top', 'tb_top_module', '-f', 'rtl/filelist_top.f', bench],
                   cwd=demo, check=True)
    run = json.loads((demo / '.rat/state/verify-evidence.json').read_text())['runs'][-1]['run_id']
    put(demo, 'docs/05_DV/metadata/judgment.json', {'simulation_runs': [run]})
    result = check(demo, 5)
    assert result['passed'], result
    replace(demo, PLAN, '"latency": 1', '"latency": 2')
    assert 'unverified' in check(demo, 5)['reason']
