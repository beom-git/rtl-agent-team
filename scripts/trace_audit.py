"""Render the measured portion of the P5 audit. The reviewer owns the verdict."""
import argparse
import re
from pathlib import Path

from gates.documents import check_tracker, record
from gates.simulation_points import check_p3_criteria, read_plan, simulation_point_checks
from gates.verdicts import evidence_lines, report_passes
from verify_evidence import POINT_PLAN

HEADER = '| AC | Point | Run | Observations | Failures |'
RULE = '|---|---|---|---|---|'


def measured_rows(root, observations, expected):
    plan = read_plan(root) if (root / POINT_PLAN).exists() else {}
    planned = {name: item for name, item in plan.items() if item['requirement'] in expected}
    if planned:
        items = record(root, 5, 'judgment.json')['verification_items']
        actual = {item['id']: item for item in items}
        if len(actual) != len(items):
            raise ValueError('duplicate P5 verification item')
        for name, point in planned.items():
            if any(actual[name][k] != point[k] for k in ('requirement', 'expected_result')):
                raise ValueError('P5 oracle disagrees with plan: ' + name)
    rows = set()
    for ac, name, run, count in observations:
        if name in planned:
            if ac != planned[name]['requirement'] or not re.fullmatch(r'[\w.:-]+', run):
                raise ValueError('unexpected AC or run ID')
            failures = '-' if planned[name]['kind'] == 'coverpoint' else '0'
            rows.add((ac, name, run, str(count), failures))
    if {r[1] for r in rows} != set(planned):
        raise ValueError('missing measured point in selected runs')
    return rows


def render(root):
    expected = check_tracker(root)
    observations = []
    if (root / POINT_PLAN).exists():
        checks = simulation_point_checks(root, observations=observations)
        if not all(c['passed'] for c in checks):
            raise ValueError('resolve simulation point failures before preparing the audit')
    rows = measured_rows(root, observations, expected)
    return '\n'.join([HEADER, RULE] + ['| ' + ' | '.join(r) + ' |' for r in sorted(rows)])


def validate_audit(root, audit, observations):
    expected = check_tracker(root)
    if not report_passes(audit):
        raise ValueError('expected one unconditional audit PASS')
    if not expected:
        return
    rows = measured_rows(root, observations, expected)
    manual = expected - {row[0] for row in rows}
    if manual:
        check_p3_criteria(root, read_plan(root) if (root / POINT_PLAN).exists() else {})
    lines = evidence_lines(audit.read_text(encoding='utf8'))
    table = [line.strip() for line in lines if line.startswith('|')]
    if table and table[0] == '| P3 AC | Measured point | Required outcome |':
        targets = {(p['requirement'], p['id'], p['expected_result'])
                   for p in read_plan(root).values() if p['requirement'] in expected}
        original = table[2:2+len(targets)]
        if table[1:2] != ['|---|---|---|'] or {
                tuple(s.strip() for s in line[1:-1].split('|')) for line in original} != targets:
            raise ValueError('reviewed expectations differ from planned ACs or points')
        table = table[2+len(targets):]
    if table[:2] != [HEADER, RULE]:
        raise ValueError('missing audit table from trace_audit.py')
    for line in table[2:]:
        fields = tuple(s.strip() for s in line[1:-1].split('|'))
        if len(fields) != 5 or not line.endswith('|'):
            raise ValueError('invalid audit row: ' + line)
        ac, point, path, count, failures = fields
        if fields in rows:
            rows.remove(fields)
        elif ac in manual and point == 'report' and (count, failures) == ('-', '-'):
            report = root / path
            if (Path(path).is_absolute() or root not in report.parents or report == audit
                    or report.resolve() != report or not report_passes(report)
                    or not any(re.search(r'(?<![\w-])' + re.escape(ac) + r'(?![\w-])', line)
                               for line in evidence_lines(report.read_text(encoding='utf8')))):
                raise ValueError('missing passing evidence for ' + ac)
            manual.remove(ac)
        else:
            raise ValueError('unmatched or duplicate audit row: ' + line)
    if rows or manual:
        raise ValueError('missing audit rows: ' + ', '.join(sorted(manual | {r[0] for r in rows})))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    args = parser.parse_args()
    try:
        print(render(args.root.resolve()))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError) as exc:
        parser.error(str(exc))
