"""Detect writes outside a role's explicit grants. No project files are restored."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat

from gates.records import read
from gates.roles import check_grant
from verify_agent_input import validate


def inventory(root):
    result = {}
    for base, dirs, files in os.walk(root, onerror=raise_error):
        if Path(base) == root and '.git' in dirs:
            dirs.remove('.git')
        for name in dirs + files:
            path = Path(base) / name
            mode = path.lstat().st_mode
            if stat.S_ISLNK(mode):
                value = 'link:' + os.readlink(path)
            elif stat.S_ISREG(mode):
                h = hashlib.sha256()
                with path.open('rb') as stream:
                    for block in iter(lambda: stream.read(1048576), b''):
                        h.update(block)
                value = h.hexdigest()
            else:
                value = 'directory' if stat.S_ISDIR(mode) else 'special'
            result[path.relative_to(root).as_posix()] = [mode, value]
    return result


def raise_error(exc):
    raise exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['begin', 'check'])
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--snapshot', type=Path, required=True)
    parser.add_argument('--agent', required=True)
    parser.add_argument('--allow', action='append', default=[])
    parser.add_argument('--input', type=Path, help='external assignment for begin')
    args = parser.parse_args()
    root = args.root.resolve()
    path = args.snapshot.resolve()
    if not root.is_dir() or root == path or root in path.parents or args.snapshot.is_symlink():
        parser.error('provide a project and an external snapshot')
    if args.action == 'begin':
        if not args.input or args.input.resolve().is_relative_to(root):
            parser.error('provide an external assignment via --input')
        try:
            assignment = validate(root, args.agent, read(args.input))
        except (OSError, ValueError, TypeError, KeyError) as exc:
            parser.error(str(exc))
        if args.allow and args.allow != assignment['grants']:
            parser.error('grant mismatch')
        record = dict(**assignment, root=str(root), before=inventory(root))
        with path.open('x', encoding='utf8') as stream:
            json.dump(record, stream)
        return 0
    record = read(path)
    if args.allow or args.input or (record['agent'], record['root']) != (args.agent, str(root)):
        parser.error('scope mismatch')
    before, after = record['before'], inventory(root)
    changes = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
    violations = [k for k in changes if (root / k).resolve() != root / k or not any(
        Path(k) == Path(g) or (g.endswith('/') and Path(g) in Path(k).parents)
        for g in record['grants'])]
    for name in changes:
        if name not in violations:
            try:
                check_grant(record['task'], record['authority'], name, root)
            except ValueError:
                violations.append(name)
    print(json.dumps(dict(agent=args.agent, assignment_sha256=record['assignment_sha256'],
                          changes=changes, violations=violations)))
    return int(bool(violations))


if __name__ == '__main__':
    raise SystemExit(main())
