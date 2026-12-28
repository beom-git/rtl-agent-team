"""Detect writes outside a role's explicit grants. No project files are restored."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat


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
    args = parser.parse_args()
    root = args.root.resolve()
    path = args.snapshot.resolve()
    if not root.is_dir() or root == path or root in path.parents or args.snapshot.is_symlink():
        parser.error('provide a project and an external snapshot')
    if not re.fullmatch('[a-z0-9-]+', args.agent):
        parser.error('invalid role')
    role = Path(__file__).resolve().parents[1] / 'agents' / (args.agent + '.md')
    authority, = re.findall(r'^- Authority: ([CRPEW])$', role.read_text(encoding='utf8'), re.M)
    if args.action == 'begin':
        if authority == 'R' and args.allow:
            parser.error('read-only role')
        for item in args.allow:
            rel = Path(item)
            if (not rel.parts or rel.is_absolute() or '..' in rel.parts or rel.parts[0] == '.git'
                    or root / rel != (root / rel).resolve()):
                parser.error('unsafe grant')
        record = dict(agent=args.agent, authority=authority, root=str(root),
                      grants=args.allow, before=inventory(root))
        with path.open('x', encoding='utf8') as stream:
            json.dump(record, stream)
        return 0
    record = json.loads(path.read_text(encoding='utf8'))
    if args.allow or (record['agent'], record['authority'], record['root']) != (args.agent, authority, str(root)):
        parser.error('scope mismatch')
    before, after = record['before'], inventory(root)
    changes = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
    violations = [k for k in changes if (root / k).resolve() != root / k or not any(
        Path(k) == Path(g) or (g.endswith('/') and Path(g) in Path(k).parents)
        for g in record['grants'])]
    print(json.dumps(dict(changes=changes, violations=violations)))
    return int(bool(violations))


if __name__ == '__main__':
    raise SystemExit(main())
