"""Bind a Codex self-review to current phase inputs and the cited files."""
import argparse
import json
from pathlib import Path

from gates.skill_completion import (CRITERIA, evidence_file, inputs, load, review_path, scope)
from rtl_change_snapshot import state_path
from verify_evidence import atomic_json, digest


def record(root, skill, report):
    state_path(root)
    path = review_path(root, skill)
    if path.resolve() != path:
        raise ValueError('unsafe review path')
    if report['verdict'] not in ('PASS', 'FAIL') or not report['summary'].strip():
        raise ValueError('provide a review summary and PASS or FAIL')
    report.update(skill=skill, revision=inputs(root, scope(skill)))
    required = set(CRITERIA[skill].split('|'))
    if set(report['checks']) != required:
        raise ValueError('expected criteria: ' + ', '.join(sorted(required)))
    for key, row in report['checks'].items():
        if not row['basis'].strip() or row['verdict'] not in ('PASS', 'FAIL'):
            raise ValueError('missing rationale or verdict: ' + key)
        files = row.pop('evidence')
        if not isinstance(files, list) or not files:
            raise ValueError('missing evidence: ' + key)
        row['files'] = {name: digest(evidence_file(root, name)) for name in files}
    atomic_json(path, report)
    return path


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--skill', choices=sorted(CRITERIA), required=True)
    parser.add_argument('--input', type=Path)
    args = parser.parse_args()
    if not args.input:
        rows = {k: {'basis': '', 'evidence': [], 'verdict': 'FAIL'}
                for k in CRITERIA[args.skill].split('|')}
        if 'lint-pass' in rows:
            rows['lint-pass'].update(command='', exit_code=None)
        print(json.dumps({'verdict': 'FAIL', 'summary': '', 'checks': rows}, indent=2))
    else:
        try:
            print(record(args.root.resolve(), args.skill, load(args.input)))
        except (TypeError, ValueError, OSError, KeyError, AttributeError) as exc:
            parser.error(str(exc))
