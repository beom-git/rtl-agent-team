"""Contracts for native role discovery, lifecycle, resume, review and distribution."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import pytest

from tests.conftest import REPO_ROOT
from tests.unit.test_simulation_points import cli, plan, point
from tests.unit.test_v2_handoff import p1
from tests.structure_fixture import architecture, partition, implement, handoff

REGISTRY = json.loads((REPO_ROOT / 'phase-registry.json').read_text())
CRITERIA = json.loads((REPO_ROOT / 'skill-completion-criteria.json').read_text())
CRITERIA.pop('_comment')
PIPELINE = REGISTRY['pipeline']


def write(root, name, value):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value if isinstance(value, str) else json.dumps(value))
    return path


def invoke(root, script, *args, code=0):
    proc = cli(script + '.py', '--root', root, *args)
    assert proc.returncode == code, proc.stdout + proc.stderr
    return json.loads(proc.stdout)


@pytest.mark.parametrize('name', sorted(CRITERIA))
def test_missing_skill_evidence_never_passes(tmp_project, name):
    assert REGISTRY['skills'][name]['completion_criteria'] == CRITERIA[name]
    result = cli('verify_gate.py', '--root', tmp_project, '--skill', name)
    assert result.returncode in (1, 3)
    assert json.loads(result.stdout)['verdict'] in ('FAIL', 'BLOCKED')
    draft = invoke(tmp_project, 'self_review', '--skill', name)
    assert set(draft['checks']) == set(CRITERIA[name].split('|'))


def test_codex_discovery():
    assert len(list((REPO_ROOT / '.agents/skills').glob('*/SKILL.md'))) == 58
    assert len(list((REPO_ROOT / '.codex/agents').glob('*.toml'))) == 99
    assert cli('sync_codex.py', '--check').returncode == 0
    assert cli('sync_agent_policies.py', '--check').returncode == 0
    rules = (REPO_ROOT / 'AGENTS.md').read_text()
    assert len(rules.encode()) < 32768
    assert set(re.findall(r'\$([a-z][a-z0-9-]+)', rules)) <= {
        path.parent.name for path in (REPO_ROOT / 'skills').glob('*/SKILL.md')}
    for n, name in enumerate(PIPELINE, 1):
        assert REGISTRY['agents'][REGISTRY['phases'][str(n)]['owner']] == name
    for role in (REPO_ROOT / 'agents').glob('*.md'):
        native = REPO_ROOT / '.codex/agents' / (role.stem + '.toml')
        assert role.relative_to(REPO_ROOT).as_posix() in native.read_text()
        assert 'model =' not in native.read_text()
        # Generated entries use a flat set of quoted string assignments.
        pairs = [line.split(' = ', 1) for line in native.read_text().splitlines()]
        fields = {key: json.loads(value) for key, value in pairs}
        assert len(fields) == len(pairs)
        assert fields['name'] == role.stem
        assert fields['description'] and fields['developer_instructions']


def review(root, name):
    draft = invoke(root, 'self_review', '--skill', name)
    draft.update(summary='Fixture review', verdict='PASS')
    draft['handoff'].update(report='ACCEPT', original='ALLOW', action='FORWARD',
                            next_action='Inspect clip behavior', limit='Synthetic fixture')
    for index, row in enumerate(draft['checks'].values()):
        row.update(basis=f'synthetic phase fixture {index}', verdict='PASS', evidence=['specs/oracle.md'])
        if 'exit_code' in row:
            row.update(command='lint fixture', exit_code=0)
    path = write(root, 'draft.json', draft)
    result = cli('self_review.py', '--root', root, '--skill', name, '--input', path)
    assert result.returncode == 0, result.stderr


def setup_p1(root):
    write(root, 'specs/oracle.md', 'Clip input above 255.')
    invoke(root, 'pipeline', 'start')
    p1(root, {'confidence': 'high', 'material_ambiguities': []})
    write(root, 'docs/01_SPEC/agent/domain-analysis.md', 'Unsigned input')
    write(root, 'docs/01_SPEC/metadata/timing_constraints.json', {'cycles': 1})
    from tests.structure_fixture import scope
    scope(root, clocks=[], resets=[])
    review(root, PIPELINE[0])


def test_retry_and_rewind(tmp_project):
    root = tmp_project
    setup_p1(root)
    assert invoke(root, 'pipeline', 'advance', '--phase', '1')['phase'] == 2
    invoke(root, 'pipeline', 'advance', '--phase', '1', code=2)
    for code in (1, 3):
        invoke(root, 'pipeline', 'advance', '--phase', '2', '--failed-repair', 'model failed', code=code)
    assert invoke(root, 'pipeline', 'status', code=3)['status'] == 'waiting'
    invoke(root, 'pipeline', 'resolve', '--decision', 'retry')
    write(root, 'specs/oracle.md', 'Changed limit')
    assert invoke(root, 'pipeline', 'status')['phase'] == 1
    invoke(root, 'verify_gate', '--phase', '1', code=1)


def test_six_handoffs_and_log_invalidation(tmp_project):
    root = tmp_project
    setup_p1(root)
    judgment = {'confidence': 'high', 'material_ambiguities': []}
    for n, name in enumerate(PIPELINE, 1):
        if n > 1:
            folder = REGISTRY['documentation'][str(n)]['directory']
            write(root, f"docs/{folder}/CHIP_{folder[3:]}_v1.0.md", 'Clamp at 255 for REQ-F-001.')
        if n == 2:
            architecture(root)
            plan(root, point('clip.compare', 'scoreboard', requirement='AC1', expected_result='255'))
            write(root, 'docs/02_ARCH/agent/architecture.md', 'Compare, saturate.\n```mermaid\nflowchart LR\n A --> B\n```')
            write(root, 'reviews/phase-2-architecture/architecture-review.md', 'Verdict: PASS')
        if n in (2, 3):
            prefix = 'docs/02_ARCH/metadata/' if n == 2 else 'docs/03_uARCH/metadata/'
            write(root, prefix + 'iron-requirements.json', [{'id': 'REQ-F-001', 'upstream':['REQ-F-001'], 'trigger':'overflow', 'acceptance_criteria':[dict(ac_id='AC1', expected_result='255')]}])
            write(root, prefix + 'open-requirements.json', [])
            write(root, prefix + 'judgment.json', judgment)
        if n == 3:
            partition(root)
            write(root, 'bfm/clip.cpp', 'int clip(int x){return x > 255 ? 255 : x;}')
            write(root, 'docs/03_uARCH/modules/clip_limit.md', 'REQ-F-001 i_x above limit, clamp at 255')
        if n == 4:
            implement(root)
            invoke_synth = cli('run_synthesis.py', '--root', root, '--log', 'results/synthesis.log',
                               '--', sys.executable, '-c',
                               'print("RAT_SYNTH_STAGE synthesis PASS\\nRAT_SYNTH_STAGE check PASS\\nRAT_SYNTH_TOP clip_top_wrapper\\nRAT_SYNTH_MODULE clip_limit")')
            assert invoke_synth.returncode == 0, invoke_synth.stderr
            for item in REGISTRY['handoff_artifacts']['4'][2:]:
                write(root, item, 'Fixture scope')
            write(root, 'sim/clip_unit_results.json', {
                'features': [{'status': 'PASS', 'req_ids': ['REQ-F-001']}], 'ref_mismatches': 0,
                'fail_count': 0, 'total': 1, 'pass_count': 1, 'coverage': {'line_pct': 100},
                'func_coverage': {'bins_hit': 1, 'bins_total': 1}, 'codec_conformance': 'N/A'})
            out = root / 'sim/results'
            out.mkdir()
            begin = cli('verify_evidence.py', 'begin', '--root', root, '--outdir', out, '--filelist', 'rtl/filelist_top.f',
                        '--tool', 'iverilog', '--top', 'clip_top_wrapper')
            run = Path(begin.stdout.strip())
            log = write(root, 'sim/results/run.log', 'RAT_CHECK_POINT clip.compare 1 0\nRAT_SIM_PASS\n')
            finish = cli('verify_evidence.py', 'finish', '--snapshot', run, '--exit-code', '0',
                         '--log', log, '--runtime-log', log)
            assert finish.returncode == 0, finish.stderr
        if n == 5:
            write(root, 'docs/05_DV/metadata/judgment.json', dict(judgment, simulation_runs=[run.stem],
                  verification_items=[{'id': 'clip.compare', 'requirement': 'AC1', 'expected_result': '255'}]))
            write(root, 'reviews/phase-5-verify/final-compliance.md', 'Verdict: PASS')
            write(root, 'docs/05_DV/metadata/verification-tracker.json',
                  [dict(req_ids=['REQ-F-001'], ac_ids=['AC1'], status='PASS')])
            audit = cli('trace_audit.py', '--root', root)
            assert audit.returncode == 0, audit.stderr
            write(root, 'reviews/phase-5-verify/traceability-audit.md', 'Verdict: PASS\n' + audit.stdout)
        if n == 6:
            for pattern in REGISTRY['handoff_artifacts']['6']:
                write(root, pattern.replace('*', ''), 'Verdict: PASS')
            cc = {'verdict': 'PASS', 'basis': 'Same clamp limit', 'blocking': []}
            write(root, 'docs/06_REVIEW/metadata/consistency.json', {
                'cc1': cc, 'cc2': dict(cc, basis='reviewed boundary'), 'findings': [], 'counterexample_search':'overflow', 'sources': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in (root/'reviews/phase-6-review').glob('*.md')}})
        if n != 1:
            handoff(root, n)
            review(root, name)
        invoke(root, 'verify_gate', '--phase', str(n), '--handoff')
        state = invoke(root, 'pipeline', 'advance', '--phase', str(n))
    assert state['status'] == 'completed'
    invoke(root, 'verify_gate', '--all')
    (root / '.rat/state/ppa-opt-done').touch()
    invoke(root, 'verify_gate', '--phase', '6', code=1)
    log.write_text('replacement')
    assert invoke(root, 'pipeline', 'status')['phase'] == 4


def test_escaping_state_rejected(tmp_path):
    root = tmp_path / 'proj'
    root.mkdir()
    (root / '.rat').symlink_to(tmp_path)
    invoke(root, 'verify_gate', '--rtl', code=2)
    invoke(root, 'pipeline', 'start', code=2)
    assert not (tmp_path / 'state').exists()


def test_portable_install_and_non_destructive_repeat(tmp_path):
    dist = tmp_path / 'distribution'
    assert cli('package_portable_skills.py', dist).returncode == 0
    assert cli('package_portable_skills.py', dist).returncode != 0
    assert not (dist / 'hooks').exists()
    assert not (dist / '.claude-plugin').exists()
    for folder in ('skills', 'agents', 'runtime', 'scripts'):
        for path in (dist / folder).rglob('*'):
            if path.suffix in ('.py', '.sh', '.md'):
                assert not re.search(r'(?i)claude|/rtl-agent-team:|codex.cross.review', path.read_text()), path
    project = tmp_path / 'RTL project'
    original = write(project, 'AGENTS.md', 'My instructions\n')
    init = [sys.executable, str(dist / 'scripts/init_project.py'), '--root', str(project)]
    subprocess.run(init + ['--dry-run'], check=True)
    assert list(project.iterdir()) == [original]
    subprocess.run(init, check=True)
    for row in REGISTRY['documentation'].values():
        assert set(row) == {'directory', 'folders'}
        for name in row['folders']:
            assert (project / 'docs' / row['directory'] / name).is_dir()
    assert (project / 'specs/original').is_dir()
    assert (project / 'docs/decisions').is_dir()
    assert (project / 'formal').is_dir()
    role = project / '.codex/agents/rtl-coder.toml'
    role.write_text('local customization')
    subprocess.run(init + ['--update'], check=True)
    assert original.read_text().startswith('My instructions\n')
    assert original.read_text().count('<!-- RAT-CODEX:BEGIN -->') == 1
    assert role.read_text() == 'local customization'
    assert (project / '.rat/template-updates/.codex/agents/rtl-coder.toml').exists()
    assert (project / 'rtl/AGENTS.md').is_file()
    assert (project / '.agents/skills/rat-init-project/SKILL.md').is_file()
    assert (project / '.rat/framework/scripts/verify_gate.py').is_file()


def test_deletion_requires_a_new_build(tmp_project):
    root = tmp_project
    rtl = write(root, 'rtl/a.sv', 'module a; endmodule')
    old = write(root, 'rtl/old.sv', 'module old; endmodule')
    invoke(root, 'rtl_change_snapshot')
    out = root / 'sim/runs'
    out.mkdir(parents=True, exist_ok=True)

    def simulate():
        begin = cli('verify_evidence.py', 'begin', '--root', root, '--outdir', out,
                    '--source', rtl, '--tool', 'iverilog', '--top', 'a')
        assert begin.returncode == 0, begin.stderr
        log = write(root, 'sim/runs/example.log', 'RAT_SIM_PASS\n')
        finish = cli('verify_evidence.py', 'finish', '--snapshot', begin.stdout.strip(),
                     '--exit-code', '0', '--log', log, '--runtime-log', log)
        assert finish.returncode == 0, finish.stderr

    simulate()
    old.unlink()
    invoke(root, 'verify_gate', '--rtl', code=1)
    simulate()
    invoke(root, 'verify_gate', '--rtl')
    rtl.unlink()
    invoke(root, 'verify_gate', '--rtl', code=1)


def test_empty_snapshot_is_not_evidence(tmp_path):
    invoke(tmp_path, 'rtl_change_snapshot')
    invoke(tmp_path, 'verify_gate', '--rtl', code=1)


@pytest.mark.parametrize('changes,bins,expected', [
    ({}, (16, 16), True),
    ({'line_pct': 2}, (0, 16), False),
    ({'line_pct': 89.99}, (16, 16), False),
    ({'toggle_pct': 79}, (16, 16), False),
    ({'branch_pct': None}, (16, 16), False),
    ({'fsm_pct': 0}, (16, 16), False),
    ({'no_fsm_reason': ''}, (16, 16), False),
    ({}, (15, 16), False),
    ({}, (19, 20), True),
    ({}, (0, 0), False),
    ({}, (21, 20), False),
])
def test_unit_coverage_gate(tmp_path, monkeypatch, changes, bins, expected):
    monkeypatch.syspath_prepend(str(REPO_ROOT / 'scripts'))
    from gates.skill_completion import unit_results
    targets = {'line': 90, 'branch': 80, 'toggle': 80, 'fsm': 70, 'functional': 95}
    write(tmp_path, 'rat_config.json', {'coverage': {'targets': targets}})
    measured = {'line_pct': 90, 'toggle_pct': 80, 'branch_pct': 80,
                'no_fsm_reason': 'independent occupancy flags', **changes}
    write(tmp_path, 'sim/check_unit_results.json', {
        'pass_count': 1, 'total': 1, 'fail_count': 0, 'ref_mismatches': 0,
        'features': [{'status': 'PASS', 'req_ids': ['REQ-F-001']}],
        'coverage': measured, 'codec_conformance': 'N/A',
        'func_coverage': {'bins_hit': bins[0], 'bins_total': bins[1]}})
    assert unit_results(tmp_path) is expected


def test_old_phase_files_cannot_satisfy_handoff(tmp_project):
    setup_p1(tmp_project)
    doc = tmp_project / 'docs/01_SPEC/metadata/iron-requirements.json'
    write(tmp_project, 'docs/phase-1-research/iron-requirements.json', doc.read_text())
    doc.unlink()
    result = invoke(tmp_project, 'verify_gate', '--phase', '1', code=1)
    assert any(c['check'] == 'artifact:docs/01_SPEC/metadata/iron-requirements.json'
               and not c['passed'] for c in result['checks'])


def test_document_revision_and_metadata_location(tmp_project):
    root = tmp_project
    setup_p1(root)
    handoff(root, 1, 'REQ-F-001 Above 255, clamp input.')
    doc = root / 'docs/01_SPEC/CHIP_SPEC_v1.0.md'
    review(root, PIPELINE[0])
    invoke(root, 'verify_gate', '--phase', '1')
    doc.write_text('Changed value')
    stale = invoke(root, 'verify_gate', '--phase', '1', code=1)
    assert any(c.get('reason') == 'stale review' for c in stale['checks'])
    write(root, 'docs/01_SPEC/data/duplicate.json', {})
    invalid = invoke(root, 'verify_gate', '--phase', '1', code=1)
    assert any(c['check'] == 'phase JSON location' for c in invalid['checks'])


def test_numbered_module_glob_excludes_summaries(tmp_project):
    from tests.structure_fixture import scope
    scope(tmp_project)
    architecture(tmp_project)
    partition(tmp_project)
    write(tmp_project, 'docs/03_uARCH/CHIP_uARCH_v1.0.md', 'Clamp output to 255.')
    write(tmp_project, 'docs/03_uARCH/metadata/iron-requirements.json',
          [{'id': 'REQ-U-001', 'trigger':'overflow', 'upstream':['REQ-A-001'], 'acceptance_criteria':[dict(ac_id='AC1',expected_result='255')]}])
    write(tmp_project, 'docs/03_uARCH/metadata/open-requirements.json', [])
    write(tmp_project, 'docs/03_uARCH/metadata/judgment.json',
          {'confidence': 'high', 'material_ambiguities': []})
    write(tmp_project, 'bfm/clip.cpp', 'int clamp(int);')
    write(tmp_project, 'docs/02_ARCH/metadata/iron-requirements.json', [dict(id='REQ-A-001')])
    handoff(tmp_project, 3)
    args = ('gates/phase_gate.py', '--root', tmp_project, '--phase', '3')
    assert cli(*args).returncode == 1
    plan_file = tmp_project / 'docs/03_uARCH/metadata/module-plan.json'
    design = json.loads(plan_file.read_text())
    design['modules'][0]['requirements'] = ['REQ-U-001']
    write(tmp_project, 'docs/03_uARCH/metadata/module-plan.json', design)
    write(tmp_project, 'docs/03_uARCH/modules/clip_limit.md', 'REQ-U-001 i_x overflows, clamp to 255.')
    assert cli(*args).returncode == 0

def test_document_chapters_follow_registered_owners():
    guide = 'skills/rat-init-project/templates/guides/docs-guide.md'
    body = (REPO_ROOT / guide).read_text()
    example = REPO_ROOT / 'examples/axi4-lite'
    index = (example / 'README.md').read_text()
    for number, row in REGISTRY['documentation'].items():
        owner = REGISTRY['phases'][number]['owner']
        role = (REPO_ROOT / 'agents' / (owner + '.md')).read_text()
        title = 'P' + number + ' ' + row['directory'][3:]
        section = body.split('### ' + title + '\n', 1)[1].split('\n#', 1)[0]
        assert section.strip().startswith('`' + owner + '`')
        assert guide in role and title in role
        assert '`' + owner + '`' in index
        chapters = re.findall(r'^\| (\d+)\. ', section, re.MULTILINE)
        assert chapters
        doc, = (example / 'docs' / row['directory']).glob('AXI4_LITE_*_v1.0.md')
        assert doc.relative_to(example).as_posix() in index
        assert re.findall(r'^## (\d+)\. ', doc.read_text(), re.MULTILINE) == chapters
        for name in re.findall(r'`([a-z0-9]+(?:-[a-z0-9]+)+)`', section):
            assert (REPO_ROOT / 'agents' / (name + '.md')).is_file(), name
