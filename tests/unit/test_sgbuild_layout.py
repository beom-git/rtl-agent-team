"""Exercise the native/sgbuild boundary without creating a platform DUT."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.conftest import SCRIPTS_DIR

sys.path.insert(0, str(SCRIPTS_DIR))
from project_layout import ProjectLayout
from gates.roles import check_grant
from gates.phase_gate import evaluate
from verify_evidence import point_plan
from gates.skill_completion import inputs, unit_results
from rtl_change_snapshot import snapshot


@pytest.fixture(autouse=True)
def isolated_project(monkeypatch):
    monkeypatch.delenv('SG_PROJECT_HOME', raising=False)


def put(root, name, value='test'):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value)
    return path


def block(root):
    put(root, '.sgbuild/design.cfg', 'SG_DESIGN_KEYWORD := sample\n')
    put(root, '01.rtl/filelist/package_rtl.f')
    put(root, '20.sim/10.run/Makefile')
    put(root, '20.sim/10.run/test.cfg', 'TC_CUSTOM_000')
    return root


def init(root, *args, code=0):
    p = subprocess.run([sys.executable, SCRIPTS_DIR / 'init_project.py', '--root', root, *args],
                       capture_output=True, text=True)
    assert p.returncode == code, p.stdout + p.stderr
    return p.stdout + p.stderr


def test_native_default_and_explicit(tmp_path):
    assert ProjectLayout.detect(tmp_path).name == 'native'
    assert 'layout=native' in init(tmp_path, '--layout', 'native', '--dry-run')
    assert not list(tmp_path.iterdir())


def test_attach_preserves_workspace_and_repeat(tmp_path):
    block(tmp_path)
    put(tmp_path, '10.sim/10.run/Makefile', 'old')
    put(tmp_path, 'AGENTS.md', 'Local guidance\n')
    put(tmp_path, 'rat_config.json', '{"custom": 42}')
    assert 'layout=sgbuild' in init(tmp_path, '--dry-run')
    assert not (tmp_path / '.rat').exists()
    init(tmp_path)
    init(tmp_path, '--update')
    assert (tmp_path / 'AGENTS.md').read_text().startswith('Local guidance\n')
    assert (tmp_path / 'AGENTS.md').read_text().count('RAT-CODEX:BEGIN') == 1
    assert (tmp_path / '20.sim/10.run/test.cfg').read_text() == 'TC_CUSTOM_000'
    assert (tmp_path / '10.sim/10.run/Makefile').read_text() == 'old'
    assert (tmp_path / '.rat/framework/scripts/project_layout.py').is_file()
    assert (tmp_path / '.rat/rules/rtl-verification-gate.md').is_file()
    assert (tmp_path / '.codex/agents/bfm-dev.toml').is_file()
    assert (tmp_path / '.agents/skills/ref-model/SKILL.md').is_file()
    assert json.loads((tmp_path / 'rat_config.json').read_text()) == {'custom': 42, 'project_layout': 'sgbuild'}
    for item in ('rtl', 'sim', 'bfm', 'refc', 'models', 'config.mk', 'Makefile', '20.sim/03.simModels'):
        assert not (tmp_path / item).exists()


def test_new_sgbuild(tmp_path, monkeypatch):
    root = tmp_path / 'example'
    tool = put(tmp_path, 'sgbuild', """#!/bin/sh
set -eu
test "$1" = create
mkdir -p "$2/.sgbuild" "$2/01.rtl" "$2/20.sim/10.run"
touch "$2/.sgbuild/design.cfg" "$2/20.sim/10.run/Makefile" "$2/20.sim/10.run/test.cfg"
printf '%s\\n' "$@" > "$2/create.args"
""")
    tool.chmod(0o755)
    monkeypatch.setenv('PATH', str(tmp_path))
    args = ('--layout', 'sgbuild', '--kind', 'riscv-cpu', '--design-name', 'dut_top')
    assert 'sgbuild create' in init(root, *args, '--dry-run')
    assert not root.exists()
    monkeypatch.setenv('PATH', str(tmp_path) + os.pathsep + os.defpath)
    init(root, *args)
    assert (root / 'create.args').read_text().splitlines() == [
        'create', str(root), '--kind', 'riscv-cpu', '--design-name', 'dut_top']
    assert not (root / 'bfm').exists()
    assert ProjectLayout.detect(root).name == 'sgbuild'


def test_refuse_conversion_partial_and_unrelated(tmp_path):
    root = block(tmp_path / 'block')
    init(root, '--layout', 'native', code=2)
    put(root, 'rat_config.json', '{"project_layout":"native"}')
    init(root, code=2)
    assert not (root / '.rat').exists()
    (tmp_path / '.sgbuild').mkdir()
    init(tmp_path, code=2)
    other = tmp_path / 'unrelated'
    put(other, 'rtl/top.sv')
    init(other, '--layout', 'sgbuild', code=2)
    assert not (other / '.sgbuild').exists()


def test_failed_generator_never_seeds_native(tmp_path, monkeypatch):
    tool = put(tmp_path, 'sgbuild', '#!/bin/sh\nexit 7\n')
    tool.chmod(0o755)
    monkeypatch.setenv('PATH', str(tmp_path))
    root = tmp_path / 'new'
    init(root, '--layout', 'sgbuild', code=2)
    assert not root.exists()


def test_model_and_tb_grants(tmp_path):
    root = block(tmp_path)
    for task, name in [
        ('refc', '20.sim/03.simModels/core_reference.c'),
        ('refc', '20.sim/05.uvmTestVector/core_vectors.c'),
        ('bfm', '20.sim/03.simModels/bfm/src/model.cpp'),
        ('testbench', '20.sim/04.uvmComponent/agent/x/driver.sv'),
        ('verification', '20.sim/04.uvmComponent/scoreboard/x_block_model.svh'),
        ('rtl', '01.rtl/verilog/wrapper/top.sv'),
    ]:
        check_grant(task, 'W', name, root)
        with pytest.raises(ValueError):
            check_grant(task, 'W', name, tmp_path.parent)
    for task, name in [
        ('bfm', '20.sim/04.uvmComponent/agent/x/driver.sv'),
        ('refc', '20.sim/03.simModels/bfm/adapter.h'),
        ('refc', '20.sim/03.simModels/'),
        ('verification', '20.sim/03.simModels/core_reference.c'),
        ('rtl', '20.sim/04.uvmComponent/agent/x/driver.sv'),
        ('testbench', '20.sim/10.run/test.cfg'),
        ('rtl', 'rtl/core.sv'),
        ('verification', '20.sim/10.run/compile/log'),
        ('testbench', '20.sim/02.tb/../03.simModels/core_reference.c'),
        ('refc', 'refc/legacy.c'),
    ]:
        with pytest.raises(ValueError):
            check_grant(task, 'W', name, root)


def test_source_and_model_changes(tmp_path):
    root = block(tmp_path)
    dut = put(root, '01.rtl/ip_bundle/core/rtl/design.sv')
    tb = put(root, '20.sim/02.tb/top.sv')
    ref = put(root, '20.sim/03.simModels/core_reference.c')
    model = put(root, '20.sim/04.uvmComponent/scoreboard/core_block_model.svh')
    layout = ProjectLayout.detect(root)
    assert list(layout.matches(root, 'refc/*')) == [ref]
    assert list(layout.matches(root, 'bfm/*')) == [model]
    assert layout.is_timing_source(model.relative_to(root))
    assert not layout.is_timing_source(ref.relative_to(root))
    assert not layout.is_timing_source(Path('20.sim/04.uvmComponent/agent/x/driver.sv'))
    plan = put(root, '20.sim/10.run/plan/verification-points.json', '{"points":[]}')
    before = [inputs(root, n) for n in (2, 3, 4, 5)]
    for name in ('10.sim/old.sv', '20.sim/10.run/compile/temp.sv', '20.sim/10.run/run/tmp.sv',
                 '05.synthesis/build/gates.v'):
        put(root, name)
    assert set(snapshot(root)) == {p.relative_to(root).as_posix() for p in (dut, tb, model)}
    assert before == [inputs(root, n) for n in (2, 3, 4, 5)]
    tb.write_text('module tb; endmodule')
    assert before[2] == inputs(root, 4)
    assert before[3] != inputs(root, 5)
    plan.write_text('{"points":[{}]}')
    assert before[1] != inputs(root, 3)
    plan.write_text('{"points":[]}')
    model.write_text('class m; endclass')
    assert before[1] != inputs(root, 3)
    assert before[0] == inputs(root, 2)
    ref.write_text('int f(void);')
    assert before[0] != inputs(root, 2)


def test_cli_branch_and_missing_generator(tmp_path, monkeypatch):
    monkeypatch.setenv('PATH', str(tmp_path))
    target = tmp_path / 'new'
    assert 'sgbuild' in init(target, '--layout', 'sgbuild', code=2)
    assert not target.exists()
    assert 'layout=native' in init(target, '--layout', 'native', '--dry-run')
    assert not target.exists()
    init(tmp_path, '--kind', 'block', code=2)
    put(tmp_path, 'rat_config.json', '{"project_layout":"other"}')
    init(tmp_path, code=2)


def test_artifact_presence_does_not_close_timing(tmp_path):
    root = block(tmp_path)
    put(root, '20.sim/03.simModels/other.sv')
    put(root, '20.sim/04.uvmComponent/agent/x/driver.sv')
    put(root, '20.sim/10.run/plan/dvplan.hvp')
    assert point_plan(root) == root / '20.sim/10.run/plan/verification-points.json'
    assert not point_plan(root).exists()

    def check(phase, name, entry=False):
        report = evaluate(root, phase, entry)
        assert report['verdict'] == 'FAIL'
        return next(r['passed'] for r in report['checks'] if r['check'] == name)

    assert not check(3, 'p2-ref-model', True)
    assert not check(3, 'artifact:bfm/*')
    put(root, '20.sim/03.simModels/core_reference.c')
    put(root, '20.sim/04.uvmComponent/scoreboard/core_block_model.svh')
    assert check(3, 'p2-ref-model', True)
    assert check(3, 'artifact:bfm/*')
    assert not check(3, 'engineering handoff')


def test_explicit_native_creation_and_no_conversion(tmp_path):
    root = tmp_path / 'new_native'
    init(root, '--layout', 'native')
    assert json.loads((root / 'rat_config.json').read_text())['project_layout'] == 'native'
    assert all((root / item).is_dir() for item in ('rtl', 'sim', 'bfm', 'refc'))
    assert not (root / '.sgbuild').exists()
    init(root, '--layout', 'sgbuild', code=2)


def test_only_new_component_checks_project_home(tmp_path, monkeypatch):
    monkeypatch.setenv('SG_PROJECT_HOME', str(tmp_path / 'other'))
    target = tmp_path / 'new'
    assert 'SG_PROJECT_HOME' in init(target, '--layout', 'sgbuild', '--dry-run', code=2)
    assert not target.exists()
    assert 'action=attach' in init(block(tmp_path / 'existing'), '--dry-run')


def test_refuse_nested_component_and_misplaced_grants(tmp_path):
    root = block(tmp_path)
    for name in ('01.rtl', '20.sim/10.run', 'new'):
        assert 'component root' in init(root / name, '--layout', 'native', code=2)
        assert not (root / name / '.rat').exists()
    for task, path in [('bfm', '20.sim/03.simModels/bfm/build/sample.cpp'),
                       ('sva', '20.sim/10.run/plan/verification-points.json')]:
        with pytest.raises(ValueError):
            check_grant(task, 'W', path, root)


def test_component_module_source_selection(tmp_path):
    layout = ProjectLayout.detect(block(tmp_path))
    row = dict(name='core', group='bus')
    first = put(tmp_path, '01.rtl/verilog/core.sv').relative_to(tmp_path)
    assert layout.module_source(tmp_path, row) == first
    put(tmp_path, '01.rtl/variants/core.sv')
    with pytest.raises(ValueError, match='selected'):
        layout.module_source(tmp_path, row)
    assert layout.module_source(tmp_path, dict(row, source=str(first))) == first
    for name in ('01.rtl/../20.sim/top.sv', '20.sim/top.sv', '01.rtl/filelist/package_rtl.f'):
        with pytest.raises(ValueError):
            layout.module_source(tmp_path, dict(row, source=name))


def test_unit_results_require_component_run_evidence(tmp_path):
    root = block(tmp_path)
    report = json.dumps(dict(total=1, pass_count=1, fail_count=0, ref_mismatches=0,
                             features=[dict(status='PASS', req_ids=['REQ_1'])],
                             coverage=dict(line_pct=98), func_coverage=dict(bins_hit=1, bins_total=1),
                             codec_conformance='N/A'))
    put(root, 'sim/core_unit_results.json', report)
    assert not unit_results(root)
    actual = put(root, '20.sim/10.run/run/seed/core_unit_results.json', report)
    assert unit_results(root)
    actual.write_text('{}')
    assert not unit_results(root)
