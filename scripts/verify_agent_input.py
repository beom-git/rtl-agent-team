"""Draft and verify one role assignment before executing a full task."""
import argparse
import hashlib
import json
from pathlib import Path

from gates.records import read
from gates.roles import authorize, check_grant, contract, requirements


def draft(agent):
    required, conditions, optional = requirements(agent)
    options = contract(agent)['Tasks'].split()
    return dict(agent=agent, task=options[0] if len(options) == 1 else '',
                revision='', objective='', grants=[], conditions=dict.fromkeys(conditions),
                inputs=dict.fromkeys(required), conditional=conditions, optional=optional,
                tasks=options)


def meaningful(value):
    return isinstance(value, str) and value.strip().lower() not in (
        '', '?', '-', 'unknown', 'todo', 'tbd', 'n/a', 'none', 'null', 'missing')


def validate(root, agent, packet):
    if not isinstance(packet, dict) or packet['agent'] != agent:
        raise ValueError('wrong assignment recipient')
    task = packet['task']
    if not isinstance(task, str):
        raise ValueError('invalid task')
    authority = authorize(agent, task)
    if not all(meaningful(packet[k]) for k in ('revision', 'objective')):
        raise ValueError('supply the requested objective and current revision')
    grants = packet['grants']
    if not isinstance(grants, list) or any(not isinstance(g, str) for g in grants):
        raise ValueError('expected explicit grant list')
    if authority in ('W', 'P', 'E') and not grants:
        raise ValueError('missing output grant')
    for name in grants:
        check_grant(task, authority, name, root)
        if root / name != (root / name).resolve():
            raise ValueError('unsafe grant')
    required, conditional, optional = requirements(agent)
    flags = packet['conditions']
    if (not isinstance(flags, dict) or flags.keys() != conditional.keys()
            or any(type(flag) is not bool for flag in flags.values())):
        raise ValueError('declare applicability of ' + ', '.join(conditional))
    allowed = set(required + optional)
    for flag, keys in conditional.items():
        allowed.update(keys)
        if flags[flag]:
            required.extend(keys)
    if agent == 'p5s-power-orchestrator' and not any(flags.values()):
        raise ValueError('no power check selected')
    values = packet['inputs']
    if not isinstance(values, dict) or set(values) - allowed:
        raise ValueError('unknown input key')
    missing = sorted(set(required) - values.keys())
    for key, value in values.items():
        if isinstance(value, dict):
            if set(value) != {'path', 'sha256'}:
                raise ValueError('expected file reference for ' + key)
            name = Path(value['path'])
            path = root / name
            if (name.is_absolute() or '..' in name.parts or path.resolve() != path
                    or not path.is_file() or not path.stat().st_size
                    or hashlib.sha256(path.read_bytes()).hexdigest() != value['sha256']):
                raise ValueError('missing, unsafe or stale input: ' + key)
        elif not meaningful(value):
            missing.append(key)
    if missing:
        raise ValueError('missing inputs: ' + ', '.join(missing))
    return dict(agent=agent, task=task, authority=authority, grants=grants,
                revision=packet['revision'], objective=packet['objective'],
                assignment_sha256=hashlib.sha256(json.dumps(packet, sort_keys=True).encode()).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--agent', required=True)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--input', type=Path)
    args = parser.parse_args()
    try:
        if not args.root.is_dir():
            raise ValueError('missing project root')
        output = (validate(args.root.resolve(), args.agent, read(args.input))
                  if args.input else draft(args.agent))
        print(json.dumps(output, indent=2))
    except (ValueError, TypeError, KeyError, OSError) as exc:
        parser.error(str(exc))
