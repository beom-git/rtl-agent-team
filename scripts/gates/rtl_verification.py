"""Re-evaluate current logs even after an earlier successful checkpoint."""
import json
from pathlib import Path

from project_layout import ProjectLayout

from rtl_change_snapshot import snapshot, state_path
from verify_evidence import assess_records, failed_case_labels


def verify(root, full=False):
    baseline = state_path(root)
    current = snapshot(root)
    old = json.loads(baseline.read_text()) if baseline.exists() else {}
    changed = {p for p in current if old.get(p) != current[p]}
    deleted = sorted(set(old) - set(current))
    # Deletions change elaboration. Require a new run on the remaining RTL.
    sim = ProjectLayout.detect(root).sim
    design = {p for p in current if not Path(p).is_relative_to(sim)}
    targets = (design if full else changed)
    if deleted:
        targets = targets | design
    index = baseline.parent / 'verify-evidence.json'
    records = json.loads(index.read_text())['runs'] if index.is_file() else []
    if not isinstance(records, list):
        raise ValueError('invalid simulation index')
    records = [r for r in records if isinstance(r, dict) and r.get('root') == str(root)]
    if deleted:
        records = [r for r in records if set(deleted).issubset(r.get('deleted_at_build', []))]
    tracked = {str(root / p) for p in targets}
    remaining, used, failures = assess_records(tracked, records)
    # A failed rerun must reopen verification even when no new edit is pending.
    _, _, unresolved = assess_records({str(root / p) for p in current}, records)
    problems = sorted(remaining)
    if not design:
        problems.append('No remaining RTL to verify')
    if failures or unresolved:
        problems.append('Unresolved: ' + failed_case_labels(unresolved or failures))
    if not full and not targets and not deleted and current:
        # An unchanged baseline is not proof that a run ever passed.
        _, used, _ = assess_records({str(root / p) for p in design}, records)
        if not used:
            problems.append('No current functional evidence. Run the affected simulation.')
    return {'check': 'RTL functional evidence', 'passed': not problems,
            'reason': '; '.join(problems), 'changed': sorted(changed), 'deleted': deleted,
            'logs': [record['log'] for record, _ in used]}
