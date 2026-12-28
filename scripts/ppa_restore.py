"""Apply or reverse a scoped PPA diff in an isolated worktree, preserving unrelated files."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from verify_evidence import atomic_json, digest


def git(root, *args, data=None):
    result = subprocess.run(['git', *args], input=data, cwd=root, capture_output=True)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors='replace'))
    return result.stdout


def apply_or_restore(root, group, patch, restore=False):
    if not re.fullmatch('[a-z][a-z0-9_]*', group):
        raise ValueError('invalid group')
    if (not (root / '.git').is_file() or
            Path(git(root, 'rev-parse', '--show-toplevel').decode().strip()).resolve() != root):
        raise ValueError('use a dedicated linked worktree')
    if patch.resolve() != patch or root / 'docs/ppa-opt' not in patch.parents:
        raise ValueError('use an iteration patch under docs/ppa-opt')
    receipt = patch.with_suffix('.receipt.json')
    if receipt.is_symlink():
        raise ValueError('unsafe receipt')
    base = git(root, 'rev-parse', 'HEAD').decode().strip()
    data = patch.read_bytes()
    fingerprint = hashlib.sha256(data).hexdigest()
    paths = []
    for row in git(root, 'apply', '--numstat', '-z', '-', data=data).split(b'\0'):
        if not row:
            continue
        added, removed, name = row.decode().split('\t', 2)
        path = root / name
        if (not added.isdigit() or not removed.isdigit() or
                not re.fullmatch(r'rtl/' + group + r'/(?:[a-zA-Z0-9_]+/)*[a-zA-Z0-9_]+\.sv', name)
                or path.resolve() != path or not path.is_file()):
            raise ValueError('only edits to existing assigned RTL files are allowed')
        paths.append(name)
    if not paths or len(set(paths)) != len(paths):
        raise ValueError('empty or duplicate patch paths')
    if git(root, 'diff', '--cached', '--name-only', 'HEAD', '--', *paths):
        raise ValueError('staged changes in target files')
    current = {p: digest(root / p) for p in paths}
    if restore:
        saved = json.loads(receipt.read_text(encoding='utf8'))
        if (saved['base'] != base or saved['patch'] != fingerprint or saved['after'] != current
                or saved['group'] != group):
            raise ValueError('conflict: preserve the worktree for manual resolution')
        git(root, 'apply', '--reverse', '--check', '-', data=data)
        git(root, 'apply', '--reverse', '-', data=data)
        if saved['before'] != {p: digest(root / p) for p in paths}:
            raise ValueError('preimage differs after reversal')
    else:
        if receipt.exists() or git(root, 'status', '--porcelain', '--', 'rtl', 'models'):
            raise ValueError('require a clean source tree and new iteration')
        if re.search(rb'(?m)^(?:old mode|new mode|new file mode|deleted file mode|rename |copy |--- /dev/null|\+\+\+ /dev/null)', data):
            raise ValueError('mode, creation, removal and path changes are prohibited')
        git(root, 'apply', '--check', '-', data=data)
        git(root, 'apply', '-', data=data)
        atomic_json(receipt, dict(base=base, patch=fingerprint, group=group, before=current,
                                  after={p: digest(root / p) for p in paths}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['apply', 'restore'])
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--group', required=True)
    parser.add_argument('--patch', type=Path, required=True)
    args = parser.parse_args()
    try:
        apply_or_restore(args.root.resolve(), args.group, args.patch.absolute(), args.action == 'restore')
    except (ValueError, KeyError, OSError, TypeError) as exc:
        parser.error(str(exc))
