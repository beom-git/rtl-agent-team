#!/usr/bin/env python3
"""Build a relocatable, offline Codex directory using only the Python standard library."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SKIP = {'.rat', '.rtl-agent-team', '.omc', '.git', 'experiment', 'sites', 'site-profiles',
        'private-reports', 'env-config.json', 'rat_config.json', 'config.mk', '.env',
        '__pycache__', '.pytest_cache', '.venv', 'node_modules', '.worktrees'}
TREES = ('agents', 'skills', '.agents/skills', '.codex/agents', 'domain-packages',
         'runtime', 'docker', 'scripts', 'codex/.agents/skills/rat-codex')
FILES = ('AGENTS.md', 'CODEX_README.md', 'LICENSE', 'THIRD_PARTY_LICENSES',
         'phase-registry.json', 'skill-completion-criteria.json', 'template-catalog.json',
         'package.json')


def sources():
    for name in FILES:
        path = ROOT / name
        if path.is_symlink() or not path.is_file():
            raise ValueError('missing or unsafe distribution file: ' + name)
        yield path
    for name in TREES:
        folder = ROOT / name
        if not folder.is_dir() or folder.resolve() != folder:
            raise ValueError('missing or unsafe directory: ' + name)
        for path in sorted(folder.rglob('*')):
            relative = path.relative_to(ROOT)
            if ((SKIP.intersection(relative.parts) and relative.as_posix() != 'skills/rat-init-project/templates/rat_config.json')
                    or path.is_symlink() or not path.is_file()
                    or path.suffix in ('.pyc', '.pyo', '.pem', '.key') or path.name.startswith('.env')
                    or path.resolve() != path):
                continue
            if name == 'scripts' and path.name in ('sync_agent_policies.py', 'local-ci-check.sh',
                                                    'eval_prompts.py', 'eval_roles.py', 'bump-version.sh',
                                                    'generate-audit-summary.sh', 'show-audit.sh'):
                continue
            yield path


def export(destination):
    if destination.exists() or destination.is_symlink():
        raise ValueError(f'destination already exists: {destination}')
    if any(destination.resolve().is_relative_to(ROOT / tree) for tree in TREES):
        raise ValueError('destination cannot be inside an exported source directory')
    with tempfile.TemporaryDirectory(dir=destination.parent) as work:
        staged = Path(work) / 'package'
        for path in sources():
            target = staged / path.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
        registry = json.loads((staged / 'phase-registry.json').read_text(encoding='utf-8'))
        roles = {p.stem for p in (staged / 'agents').glob('*.md')}
        skills = {p.parent.name for p in (staged / 'skills').glob('*/SKILL.md')}
        native_roles = {p.stem for p in (staged / '.codex/agents').glob('*.toml')}
        native_skills = {p.parent.name for p in (staged / '.agents/skills').glob('*/SKILL.md')}
        if native_roles != roles or not set(registry['agents']) <= roles:
            raise ValueError('inconsistent Codex roles')
        if native_skills != skills or not set(registry['skills']) <= skills:
            raise ValueError('inconsistent Codex skills')
        staged.rename(destination)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    try:
        export(args.destination.absolute())
    except (OSError, ValueError) as exc:
        parser.exit(1, str(exc) + '\n')
