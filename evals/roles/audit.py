"""Recreate prompts, deliveries and scores offline from an unchanged checkout."""
import argparse
from collections import Counter
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

import chains
import matrix
from artifacts import ev
from gates.records import unique


def load(path):
    return json.loads(path.read_text(encoding='utf8'), object_pairs_hook=unique)


def replay(root, jobs):
    """Run the real harness serially, replacing only the model call with recorded responses."""
    counts = Counter()
    models = set()
    expected = set()
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp)
        for paths, run in jobs:
            records = [load(root / p) for p in paths]
            replies = iter((p, r) for p, r in zip(paths, records) if 'input' in r)

            def recorded(request, result):
                pair = next(replies, None)
                if pair is None:
                    raise ValueError(f'unrecorded call in {paths[0]}')
                path, record = pair
                if request != record['input'] or chains.sha(request) != record.get('prompt_sha256'):
                    raise ValueError(f'prompt mismatch at {path}')
                result.update(input=request, prompt_sha256=chains.sha(request), status='UNAVAILABLE')
                for key in ('response', 'model', 'error'):
                    if key in record:
                        result[key] = record[key]

            with patch.object(ev, 'ask', recorded), redirect_stdout(io.StringIO()):
                run(dest)
            for path, record in zip(paths, records):
                if path in expected or load(dest / path) != record:
                    raise ValueError(f'duplicate or changed result at {path}')
                expected.add(path)
                counts[record['status']] += 1
                if 'response' in record:
                    models.add(record.get('model', 'unknown'))
    actual = {p.relative_to(root) for p in root.rglob('*.json')}
    if actual - {Path('manifest.json'), Path('summary.json')} != expected:
        raise ValueError('unexpected records')
    return dict(counts=counts, models=sorted(models))


def matrix_jobs(root):
    manifest = load(root / 'manifest.json')
    rounds = manifest['rounds']
    if rounds not in (1, 2, 3) or manifest['files'] != matrix.fingerprint():
        raise ValueError('matrix inputs changed')
    jobs = list(matrix.inventory(rounds))
    if len(jobs) != manifest['count']:
        raise ValueError('inventory mismatch')
    for job in jobs:
        yield [matrix.location(Path(), job)], lambda dest, j=job: matrix.execute(dest, j)


def chain_jobs(root):
    manifest = load(root / 'manifest.json')
    if manifest != dict(matrix=matrix.fingerprint(),
                        cases=chains.sha(chains.CASES.read_text(encoding='utf8')),
                        runner=chains.sha(Path(chains.__file__).read_text(encoding='utf8'))):
        raise ValueError('chain inputs changed')
    for case in chains.scenarios():
        folder = Path(case['id'])
        paths = []
        for n, step in enumerate(case['steps'], 1):
            paths.append(folder / f'step-{n}.json')
            paths.extend(folder / f'fault-{i}.json' for i, fault in enumerate(case['mutations'], 1)
                         if fault['field'] == step['field'])
        yield paths, lambda dest, c=case: chains.run(c, dest / c['id'])


def audit(root, linked=False):
    summary = replay(root, chain_jobs(root) if linked else matrix_jobs(root))
    if not linked and summary != load(root / 'summary.json'):
        raise ValueError('matrix summary mismatch')
    print(summary)
    # A reproducible model failure is a valid audit. Missing responses are incomplete.
    return int(len(summary['models']) != 1 or 'unknown' in summary['models'] or
               bool(set(summary['counts']) - {'PASS', 'FAIL', 'EXTERNAL'}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--chains', action='store_true', help='audit a full 12-scenario run')
    args = parser.parse_args()
    sys.exit(audit(args.output, args.chains))
