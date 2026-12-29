"""Validate finding dispositions when binding and consuming a review."""
import re
from collections import Counter

from gates.roles import authorize, contract
from gates.records import read
from gates.simulation_points import count_seed, read_plan, runtime_evidence
from verify_evidence import FAIL_PATTERN, POINT_PLAN, digest, point_fingerprint


def measured_count(root, row, result, source, body):
    point = required(row, 'point_id')
    run_id = result['run_id']
    required(row, 'failed_run_id')
    if point != required(result, 'point_id') or re.search(FAIL_PATTERN, body):
        raise ValueError('wrong point or failed retest log')
    if (root / POINT_PLAN).exists():
        plan = read_plan(root)
        # Exhaust the iterator so the unresolved-failure check also runs.
        (key, log, fingerprints, sizes), = runtime_evidence(root, [run_id])
        if (key != run_id or log != source.resolve() or point not in plan
                or plan[point]['kind'] == 'coverpoint'
                or fingerprints.get(point) != point_fingerprint(root, plan[point], {})):
            raise ValueError('retest does not match the current simulation point and run')
    else:
        # Standalone measurements outside a project simulation plan.
        markers = [line.split() for line in body.splitlines() if line.strip().startswith('RAT_RETEST_RUN')]
        if markers != [['RAT_RETEST_RUN', run_id]]:
            raise ValueError('missing or ambiguous standalone retest run')
        plan = {point: {'kind': 'scoreboard'}}
        sizes = [source.stat().st_size]
    counts = Counter()
    with source.open('rb') as stream:
        for size in sizes:
            count_seed(stream, size, source, plan, counts)
    if counts[point] < plan[point].get('minimum_hits', 1):
        raise ValueError('insufficient comparisons for retest point')
    return counts[point]


def required(row, name):
    if not isinstance(row.get(name), str) or not row[name].strip():
        raise ValueError('missing finding field: ' + name)
    return row[name]


def check_retest(root, row, revision, evidence_file):
    path = required(row, 'retest')
    if path not in row['evidence']:
        raise ValueError('retest must be cited')
    result = read(evidence_file(root, path))
    if (required(row, 'change_revision') != revision or result['revision'] != revision
            or result['finding_id'] != row['id'] or result['verdict'] != 'PASS'):
        raise ValueError('retest does not close this finding on this revision')
    log = required(result, 'log')
    run_id = required(result, 'run_id')
    if log == path or log not in row['evidence'] or run_id == row.get('failed_run_id'):
        raise ValueError('cite a separate, current retest run and log')
    source = evidence_file(root, log)
    if result['sha256'] != digest(source):
        raise ValueError('retest log changed')
    body = source.read_text(encoding='utf8', errors='replace')
    if result['kind'] == 'measurement':
        if (type(result['exit_code']) is not int or result['exit_code'] != 0
                or type(result['comparisons']) is not int or result['comparisons'] <= 0
                or type(result['mismatches']) is not int or result['mismatches'] != 0):
            raise ValueError('retest failed or no comparisons')
        if measured_count(root, row, result, source, body) != result['comparisons']:
            raise ValueError('retest summary differs from measured comparisons')
    elif result['kind'] == 'inspection':
        required(result, 'observation')
    else:
        raise ValueError('unknown retest kind')
    if row.get('failed_run_id') and result['kind'] != 'measurement':
        raise ValueError('a measured failure requires a measured retest')
    if re.search(r'(?im)^\s*(?:FAIL(?:ED)?\b|ERROR:|Verdict:\s*FAIL\b|RAT_SIM_FAIL\b)',
                 body):
        raise ValueError('negative retest evidence')
    return run_id, log


def check_closure(root, row, evidence_file):
    """Require a repair, a fresh test and an independent decision on the same result."""
    change = required(row, 'change_evidence')
    review = required(row, 'review_evidence')
    retest = row['retest']
    paths = (change, review, retest, row['retest_log'])
    if (not {change, review} <= set(row['evidence'])
            or len({evidence_file(root, name).resolve() for name in paths}) != len(paths)):
        raise ValueError('cite distinct repair, retest, log and review evidence')
    result = read(evidence_file(root, retest))
    decision = read(evidence_file(root, review))
    reviewer = required(decision, 'reviewer')
    if reviewer == row['owner'] or contract(reviewer)['Authority'] != 'R':
        raise ValueError('independent reviewer required')
    if result['kind'] == 'measurement':
        authorize(required(result, 'runner'), required(result, 'task'), 'RETEST')
    if (decision.get('finding_id') != row['id'] or decision.get('owner') != row['owner']
            or decision.get('revision') != row['change_revision']
            or decision.get('change_sha256') != digest(evidence_file(root, change))
            or decision.get('retest_sha256') != digest(evidence_file(root, retest))
            or decision.get('run_id') != row['retest_id'] or decision.get('verdict') != 'PASS'):
        raise ValueError('review does not approve this repair and retest')
    if required(decision, 'observation').strip().lower() in ('pass', 'ok', '-', 'tbd', 'unknown'):
        raise ValueError('missing independent review observation')


def distinct_decisions(checks):
    """A generic approval repeated under every criterion is not a review."""
    seen = set()
    for name, item in checks.items():
        if item['verdict'] != 'PASS':
            continue
        basis = re.sub(r'(?<![\w-])' + re.escape(name.casefold()) + r'(?![\w-])',
                       '', item['basis'].casefold())
        key = re.sub(r'[\W_]+', '', basis)
        if not key or key in seen or key in {'pass', 'ok', 'verified', 'done'}:
            raise ValueError(f'{name}: provide a distinct observation for this criterion')
        seen.add(key)


def validate(root, report, criteria, evidence_file, bind=False):
    if 'checks' in report:
        distinct_decisions(report['checks'])
    findings = report.get('findings')
    if not isinstance(findings, list):
        raise ValueError('expected an explicit findings list')
    found = {}
    for row in findings:
        for key in ('id', 'criterion', 'severity', 'location', 'impact', 'owner', 'status', 'reason'):
            required(row, key)
        key = row['id']
        if key in found or row['criterion'] not in criteria:
            raise ValueError('duplicate finding or unknown criterion: ' + key)
        found[key] = row
        status = row['status']
        if row['severity'] not in ('critical', 'high', 'medium', 'low'):
            raise ValueError('unknown severity')
        if status not in ('open', 'pending', 'resolved', 'rejected', 'waived'):
            raise ValueError('unknown disposition')
        if status in ('open', 'pending') and report['verdict'] == 'PASS':
            raise ValueError('unresolved finding: ' + key)
        evidence = row.get('evidence')
        if not isinstance(evidence, list) or not evidence or any(
                not isinstance(path, str) or not path.strip() for path in evidence):
            raise ValueError('missing finding evidence: ' + key)
        if 'failed_run_id' in row or 'point_id' in row:
            required(row, 'failed_run_id')
            required(row, 'point_id')
        if status in ('open', 'pending', 'resolved'):
            authorize(row['owner'], required(row, 'task'), 'HOLD')
        if status == 'resolved':
            run_id, log = check_retest(root, row, report['revision'], evidence_file)
            if bind:
                row.update(retest_id=run_id, retest_log=log)
            elif (row['retest_id'], row['retest_log']) != (run_id, log):
                raise ValueError('retest changed')
            check_closure(root, row, evidence_file)
        if status == 'rejected' and required(row, 'counterevidence') not in evidence:
            raise ValueError('cite counterevidence')
        if status == 'waived':
            required(row, 'scope')
            if required(row, 'user_decision') not in evidence:
                raise ValueError('cite the explicit user decision')
        current = {name: digest(evidence_file(root, name)) for name in evidence}
        if bind:
            row['files'] = current
        elif current != row.get('files'):
            raise ValueError('stale finding evidence: ' + key)
    if not bind:
        if 'skill' in report:
            check_history(report)
        for prior in report.get('history', []):
            for old in prior['findings']:
                check_transition(old, found.get(old['id']))
    return found


def check_transition(before, after):
    if not after or any(before[k] != after[k] for k in ('criterion', 'location', 'impact')):
        raise ValueError('missing or repurposed finding: ' + before['id'])
    if any(before.get(key) != after.get(key) for key in ('failed_run_id', 'point_id')):
        raise ValueError('changed measurement identity: ' + before['id'])
    if before['status'] in ('open', 'pending') and after['status'] in ('open', 'pending', 'resolved'):
        if (before['owner'], before['task']) != (after['owner'], after['task']):
            raise ValueError('changed repair assignment: ' + before['id'])
    if after['status'] == 'resolved' and before['status'] in ('open', 'pending'):
        if (after['retest_id'] == before.get('failed_run_id')
                or after['files'][after['retest_log']] in before['files'].values()):
            raise ValueError('original failure cannot serve as retest evidence')


def check_history(report):
    opened = {item['id'] for prior in report['history'] for item in prior['findings']
              if item['status'] in ('open', 'pending')}
    for row in report['findings']:
        if row['status'] == 'resolved' and row['id'] not in opened:
            raise ValueError('record the original finding before resolution')


def preserve(report, previous):
    """Retain prior records without recursive history or duplicate retries."""
    history = previous.pop('history', [])
    current = {row['id']: row for row in report['findings']}
    for prior in history + [previous]:
        for before in prior['findings']:
            check_transition(before, current.get(before['id']))
    if {k: v for k, v in previous.items() if k != 'handoff_sha256'} != {
            k: v for k, v in report.items() if k != 'handoff_sha256'}:
        history.append(previous)
    report['history'] = history
