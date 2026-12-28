"""Reject design notes and reviews older than a design change."""
from rtl_change_snapshot import source_tree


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
    return checks
