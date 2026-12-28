"""Reject design notes and reviews older than a design change."""
from gates.verdicts import report_passes

from rtl_change_snapshot import source_tree
from gates.documents import record
from verify_evidence import digest


def check_p6(root):
    directory = root / 'reviews/phase-6-review'
    inputs = list(source_tree(root)) + [root / '.rat/state' / name
                                       for name in ('phase6-stale', 'ppa-opt-done')]
    changed = max((p.stat().st_mtime_ns for p in inputs if p.is_file()), default=0)
    checks = []
    for pattern in ('code-review.md', 'design-review.md', 'improvements.md', 'design-note*.md'):
        files = list(directory.glob(pattern))
        ok = bool(files) and all(p.is_file() and p.stat().st_size and p.stat().st_mtime_ns >= changed
                                 for p in files)
        checks.append({'check': 'P6 freshness: ' + pattern, 'passed': ok,
                       'reason': '' if ok else 'missing or older than RTL or PPA'})
    try:
        rec = record(root, 6, 'consistency.json')
        sources = [directory / name for name in ('code-review.md', 'design-review.md', 'improvements.md')]
        sources.extend(directory.glob('design-note*.md'))
        if any(p.resolve() != p for p in sources):
            raise ValueError('unsafe review source')
        if rec['sources'] != {p.name: digest(p) for p in sources}:
            raise ValueError('review sources changed after reconciliation')
        for original in sources[:2]:
            if not report_passes(original):
                raise ValueError('unresolved review: ' + original.name)
        for key in ('cc1', 'cc2'):
            item = rec[key]
            if item['verdict'] != 'PASS' or not item['basis'].strip() or item['blocking'] != []:
                raise ValueError(key + ': missing rationale or unresolved discrepancies')
        checks.append({'check': 'CC1 and CC2', 'passed': True})
    except (OSError, KeyError, TypeError, AttributeError, ValueError) as exc:
        checks.append({'check': 'CC1 and CC2', 'passed': False, 'reason': str(exc)})
    return checks
