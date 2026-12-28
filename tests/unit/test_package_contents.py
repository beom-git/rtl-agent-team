"""The portable Codex distribution must stand alone and exclude site data."""
import json
import subprocess
import sys

import pytest

from tests.conftest import REPO_ROOT


def package(source, target, cwd):
    return subprocess.run([sys.executable, str(source / 'scripts/package_portable_skills.py'),
                           str(target)], cwd=cwd, check=True, capture_output=True, text=True)


@pytest.fixture
def portable(tmp_path):
    result = tmp_path / 'RAT skills'
    package(REPO_ROOT, result, tmp_path)
    return result


def test_package_excludes_runtime_state_and_python_cache(portable):
    for path in portable.rglob('*'):
        assert not {'.git', '.omc', '.rat', '__pycache__', '.pytest_cache'}.intersection(
            path.relative_to(portable).parts)
        assert path.suffix not in ('.pyc', '.pyo')
    for name in ('AGENTS.md', 'CODEX_README.md', 'scripts/pipeline.py',
                 'scripts/verify_gate.py', 'scripts/self_review.py'):
        assert (portable / name).is_file()


def test_excludes_private_site_data_inside_distribution_directories(portable, tmp_path):
    protected = ['agents/.rat/report.json', 'skills/example/sites/site.json',
                 'scripts/site-profiles/site.json', 'runtime/private-reports/result.json',
                 'scripts/env-config.json', 'skills/example/experiment/run-a/result.json',
                 'scripts/.env.local', 'agents/key.pem', 'runtime/rat_config.json']
    for name in protected:
        path = portable / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('private-site.example.invalid')
    (portable / 'scripts/secret').symlink_to(portable / protected[0])
    clean = tmp_path / 'clean'
    package(portable, clean, tmp_path)
    assert (clean / 'skills/rat-init-project/templates/rat_config.json').is_file()
    for name in protected + ['scripts/secret']:
        assert not (clean / name).exists()


def test_portable_export_keeps_role_resources_and_runs_from_another_project(portable, tmp_path):
    registry = json.loads((portable / 'phase-registry.json').read_text())
    assert {p.stem for p in (portable / 'agents').glob('*.md')} == {
        p.stem for p in (REPO_ROOT / 'agents').glob('*.md')}
    exported = {p.parent.name for p in portable.glob('.agents/skills/*/SKILL.md')}
    assert set(registry['skills']) <= exported
    assert exported == {p.parent.name for p in REPO_ROOT.glob('skills/*/SKILL.md')}
    for script, flags in [('sync_codex.py', ['--check']), ('template_catalog.py', []),
                          ('init_project.py', ['--root', '.', '--dry-run'])]:
        subprocess.run([sys.executable, str(portable / 'scripts' / script), *flags],
                       check=True, cwd=tmp_path)
