"""Bind a Codex self-review to current phase inputs and the cited files."""
import argparse
import fcntl
import json
import os
from pathlib import Path

from gates.records import read
from gates.handoff import template, validate_handoff
from gates.findings import check_history, preserve, validate
from gates.skill_completion import (CRITERIA, P5A, P5A_STATE, evidence_file, inputs, review_path, scope)
from rtl_change_snapshot import state_path
from verify_evidence import atomic_json, digest


def record(root, skill, report):
    state_path(root)
    path = review_path(root, skill)
    if path.resolve() != path:
        raise ValueError('unsafe review path')
    if report['verdict'] not in ('PASS', 'FAIL') or not report['summary'].strip():
        raise ValueError('provide a review summary and PASS or FAIL')
    if report.get('revision') != inputs(root, scope(skill), skill):
        raise ValueError('stale or missing review revision, request a fresh draft')
    report['skill'] = skill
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
    report.pop('history', None)
    if skill == P5A:
        report['p5a_state_sha256'] = (digest(evidence_file(root, P5A_STATE))
                                      if (root / P5A_STATE).is_file() else None)
    validate(root, report, required, evidence_file, bind=True)
    if report['verdict'] == 'PASS' and any(row['verdict'] != 'PASS' for row in report['checks'].values()):
        raise ValueError('cannot pass a failed criterion')
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path.with_suffix('.lock'), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if path.exists():
            previous = read(path)
            validate_handoff(previous, skill)
            preserve(report, previous)
        else:
            report['history'] = []
        if report['revision'] != inputs(root, scope(skill), skill):
            raise ValueError('inputs changed during review')
        check_history(report)
        validate_handoff(report, skill, bind=True)
        atomic_json(path, report)
    return path


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--skill', choices=sorted(CRITERIA), required=True)
    parser.add_argument('--input', type=Path)
    parser.add_argument('--revision', action='store_true', help='print the active input revision')
    args = parser.parse_args()
    if args.revision:
        print(inputs(args.root.resolve(), scope(args.skill), args.skill))
    elif not args.input:
        rows = {k: {'basis': '', 'evidence': [], 'verdict': 'FAIL'}
                for k in CRITERIA[args.skill].split('|')}
        if 'lint-pass' in rows:
            rows['lint-pass'].update(command='', exit_code=None)
        revision = inputs(args.root.resolve(), scope(args.skill), args.skill)
        print(json.dumps({'revision': revision, 'handoff': template(args.skill), 'verdict': 'FAIL',
                          'summary': '', 'checks': rows, 'findings': []}, indent=2))
    else:
        try:
            print(record(args.root.resolve(), args.skill, read(args.input)))
        except (TypeError, ValueError, OSError, KeyError, AttributeError) as exc:
            parser.error(str(exc))
