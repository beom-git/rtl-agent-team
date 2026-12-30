"""Run reproducible, isolated role trials with original receipts and directed copies."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import hashlib
import json
from pathlib import Path
import sys

import artifacts
import receive
from artifacts import ev
from gates.roles import recipients


def fingerprint():
    files = [ev.CASES, ev.ORACLES, Path(ev.__file__), ev.ROOT / 'runtime/role-contract.md',
             *sorted((ev.ROOT / 'agents').glob('*.md')),
             *(ev.ROOT / 'scripts/gates' / f for f in ('roles.py', 'records.py', 'handoff.py')),
             *(Path(__file__).with_name(f) for f in
               ('assignments.json', 'artifacts.py', 'receive.py', 'role_oracles.py', 'excerpts.py', 'matrix.py'))]
    return {p.relative_to(ev.ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def inventory(rounds):
    rows = {row['id']: row for row, _, _ in ev.cases()}
    if set(rows) != set(artifacts.TASKS):
        raise ValueError('role / assignment inventory mismatch')
    for trial in range(rounds):
        for row in rows.values():
            for mode in ('senders', 'decisions', 'artifacts'):
                for key in (['artifact'] if mode == 'artifacts' else ['valid', 'defect']):
                    yield trial, mode, row, key, None
        for row in rows.values():
            if not trial:
                for target in recipients(row['agent']):
                    if target != 'user':
                        for key in ('valid', 'defect'):
                            yield trial, 'routes', row, key, target
            if row['priority'] == 'A':
                yield trial, 'challenge', row, 'defect', None


def location(root, job):
    trial, mode, row, key, address = job
    folder = root / str(trial + 1) / mode
    if address:
        folder /= address
    filename = row['id'] + ('' if key == 'artifact' else '-0-' + key) + '.json'
    return folder / filename


def execute(root, job):
    trial, mode, row, key, address = job
    dest = location(root, job)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        return json.loads(dest.read_text(encoding='utf8'))['status']
    if mode in ('senders', 'decisions'):
        return ev.run((row, 0, key), dest.parent, mode == 'senders')['status']
    if mode == 'artifacts':
        return artifacts.run(row, None, None, dest.parent)
    source = root / str(trial + 1) / 'senders'
    return receive.receive(row, key, source, dest.parent, mode == 'challenge', address=address)


def schedule(pool, root, jobs, workers):
    """Stop dispatch on repeated unavailable calls. Completed files are immutable."""
    pending = set()
    queue = iter(jobs)
    unavailable = 0
    while True:
        while len(pending) < workers and unavailable < workers:
            job = next(queue, None)
            if job is None:
                break
            pending.add(pool.submit(execute, root, job))
        if not pending:
            break
        done, pending = wait(pending, return_when=FIRST_COMPLETED)
        for future in done:
            status = future.result()
            if status == 'UNAVAILABLE':
                unavailable += 1
            elif status in ('PASS', 'FAIL') and unavailable < workers:
                unavailable = 0
    if unavailable >= workers:
        raise RuntimeError('model calls unavailable, inspect first errors before resuming')


def run(root, rounds, workers, resume):
    if root.resolve().is_relative_to(ev.ROOT):
        raise ValueError('keep outputs outside the checkout')
    jobs = list(inventory(rounds))
    manifest = dict(rounds=rounds, files=fingerprint(), count=len(jobs))
    path = root / 'manifest.json'
    if resume:
        if json.loads(path.read_text(encoding='utf8')) != manifest:
            raise ValueError('trial inputs changed, choose a fresh output')
    else:
        root.mkdir(parents=True)
        path.write_text(json.dumps(manifest, indent=2), encoding='utf8')
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for trial in range(rounds):
            for receipt in (False, True):
                selected = [j for j in jobs if j[0] == trial and bool(j[1] in ('routes', 'challenge')) == receipt]
                if fingerprint() != manifest['files']:
                    raise ValueError('inputs changed during execution')
                schedule(pool, root, selected, workers)
    if fingerprint() != manifest['files']:
        raise ValueError('inputs changed during execution')
    counts = Counter()
    models = set()
    for job in jobs:
        record = json.loads(location(root, job).read_text(encoding='utf8'))
        counts[record['status']] += 1
        if 'response' in record:
            models.add(record.get('model', 'unknown'))
    summary = dict(counts=counts, models=sorted(models))
    (root / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf8')
    print(summary)
    return int(len(models) != 1 or 'unknown' in models or any(k not in ('PASS', 'EXTERNAL') for k in counts))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--rounds', type=int, choices=(1, 2, 3), default=3)
    parser.add_argument('--workers', type=int, choices=range(1, 13), default=2)
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    sys.exit(run(args.output, args.rounds, args.workers, args.resume))
