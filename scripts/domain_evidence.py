"""Print current domain inputs, import a site run, or draft P6 signoff to stdout."""
import argparse
import json
from pathlib import Path
import sys

from document_paths import metadata
from gates.domains import KINDS, local, normalized, require, validate
from verify_evidence import atomic_json, digest


def capture(root, name):
    state = validate(root, 4)
    log = local(root, name)
    require(log.suffix in ('.log', '.rpt'), 'expected a tool log')
    record = normalized(log)
    kind = record['kind']
    require(kind in KINDS and kind in state['applicable'], 'unexpected analysis')
    require(record['inputs_sha256'] == state['inputs_sha256'], 'stale adapter inputs')
    target = metadata(root, 5, kind + '-results.json')
    require(target.resolve() == target, 'unsafe result location')
    atomic_json(target, dict(record, log=log.relative_to(root).as_posix(), log_sha256=digest(log)))
    return {'captured': str(target.relative_to(root)), 'results_sha256': digest(target)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--capture', metavar='LOG')
    action.add_argument('--signoff', action='store_true')
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        if args.capture:
            result = capture(root, args.capture)
        elif args.signoff:
            result = validate(root, 5)['signoff']
        else:
            result = validate(root, 4)
        print(json.dumps(result, indent=2))
    except (ValueError, KeyError, OSError, AttributeError, TypeError, RuntimeError, OverflowError) as exc:
        print(f'INCOMPLETE: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
