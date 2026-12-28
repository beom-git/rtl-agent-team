"""Read-only block merge preflight. Authorization remains with the user."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from verify_evidence import digest


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def file(root, name):
    path = root / name
    require(not Path(name).is_absolute() and root in path.parents and
            path.resolve() == path and path.is_file() and path.stat().st_size, 'missing or unsafe: ' + name)
    return path


def git(tree, *args):
    return subprocess.check_output(['git', *args], cwd=tree, text=True).strip()


def preflight(root, name):
    blocks = json.loads(file(root, '.rat/state/block-parallel-state.json').read_text())['blocks']
    task = blocks[name]
    plan = json.loads(file(root, 'docs/03_uARCH/metadata/module-plan.json').read_text())
    groups = {row['name']: row['group'] for row in plan['modules']}
    grants = set()
    for block, row in blocks.items():
        require(row['owner'].strip() and isinstance(row['paths'], list) and row['paths'], 'missing owner or grant')
        require(block in groups, 'unknown module: ' + block)
        for path in row['paths']:
            require(Path(path).as_posix() == path, 'noncanonical path')
            require(path not in grants and '..' not in Path(path).parts and
                    path.startswith(('rtl/' + groups[block] + '/', 'sim/' + block + '/')), 'overlapping or shared grant')
            grants.add(path)
    require(task['state'] == 'tested' and isinstance(task['attempts'], list), 'block not tested')
    for prior in task['depends_on']:
        require(blocks[prior]['state'] == 'integrated' and blocks[prior].get('merge'), 'waiting for ' + prior)
        require(re.fullmatch('[0-9a-f]{40,64}', blocks[prior]['merge']), 'invalid merge commit')
        git(root, 'merge-base', '--is-ancestor', blocks[prior]['merge'], 'HEAD')
    tree = Path(task['worktree'])
    require(tree.is_absolute() and tree != root and tree.resolve() == tree, 'invalid worktree')
    require('worktree ' + str(tree) in git(root, 'worktree', 'list', '--porcelain').splitlines(),
            'unregistered worktree')
    require(git(tree, 'branch', '--show-current') == task['branch'] and task['branch']
            and git(tree, 'rev-parse', 'HEAD') == task['commit'], 'wrong tested branch or commit')
    for prior in task['depends_on']:
        merge = blocks[prior]['merge']
        if git(tree, 'merge-base', merge, task['commit']) != merge:
            raise ValueError('rebase on the integrated predecessor and retest: ' + prior)
    require(not git(tree, 'status', '--porcelain'), 'uncommitted changes')
    require(re.fullmatch('[0-9a-f]{40,64}', task['base']), 'invalid base')
    git(tree, 'merge-base', '--is-ancestor', task['base'], 'HEAD')
    changed = set(git(tree, 'diff', '--no-renames', '--name-only', task['base'], 'HEAD').splitlines())
    require(changed and changed <= set(task['paths']), 'change outside grant')
    frozen = task['frozen']
    shared = {'docs/03_uARCH/metadata/module-plan.json', 'rtl/filelist_top.f'}
    for pattern in ['rtl/*_top_*.sv', 'rtl/**/*.f', 'models/**/*.sv', 'models/**/*.f']:
        shared.update(p.relative_to(root).as_posix() for p in root.glob(pattern))
    require(shared <= set(frozen), 'incomplete freeze inventory')
    for path, sha in frozen.items():
        require(digest(file(root, path)) == sha == digest(file(tree, path)), 'freeze violation: ' + path)
    advice = task['advice']
    require(advice['mode'] in ('required', 'optional', 'none'), 'invalid advice mode')
    if advice.get('evidence'):
        role = advice['role']
        require(re.fullmatch('[a-z0-9-]+', role) and advice['question'].strip() and
                (Path(__file__).resolve().parents[1] / 'agents' / (role + '.md')).is_file(), 'unknown advisor')
        file(root, advice['evidence'])
    else:
        require(advice['mode'] != 'required' and advice['reason'].strip(), 'missing mandatory advice')
    for kind in ('lint', 'unit', 'contract', 'rtl'):
        row = task['tests'][kind]
        require(row['verdict'] == 'PASS' and row['commit'] == task['commit']
                and digest(file(root, row['log'])) == row['sha256'], 'invalid test: ' + kind)
    require(isinstance(task['ac_ids'], list) and isinstance(task['missing_ac_ids'], list),
            'expected AC accounting')
    return {'block': name, 'commit': task['commit'], 'warnings': task['missing_ac_ids']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--block', required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(preflight(args.root.resolve(), args.block)))
    except (OSError, KeyError, TypeError, ValueError, AttributeError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
