"""Single Codex entry point for phase, skill, and HDL gates. JSON on stdout."""
import argparse
import json
from pathlib import Path

from coverage_approval import exclusion_set
from gates.p6_cascade import check_p6
from gates.domains import domain_check, KINDS
from gates.phase_gate import evaluate
from gates.release import release_check
from gates.design_structure import structure_check
from gates.documents import check_tracker
from gates.rtl_verification import verify
from gates.skill_completion import CRITERIA, PIPELINE, REGISTRY, check_review, load
from gates.simulation_points import simulation_point_checks
from rtl_change_snapshot import state_path


def coverage(root):
    records, fingerprint = exclusion_set(root)
    path = root / '.rat/state/coverage-exclusion-approved.json'
    approval = load(path) if records and path.exists() else {}
    ok = not records or (approval.get('fingerprint') == fingerprint
                          and bool(approval.get('user_decision', '').strip()))
    return {'check': 'coverage approval', 'passed': ok, 'pending': not ok,
            'reason': f'{len(records)} nonstandard exclusions'}


def specialist_reviews(root, checks):
    active = {kind for item in checks if item['check'] == 'domain evidence' and item['passed']
              for kind in item['applicable']}
    return [dict(row, check=f"{kind} {row['check']}") for kind in sorted(active)
            for row in check_review(root, f'rtl-p5s-{kind}-verify')]


def phase_checks(root, number, entry=False):
    checks = evaluate(root, number, entry=True)['checks']
    if entry:
        if 1 < number < 6:
            checks.extend(check_review(root, PIPELINE[number - 2]))
        if number == 6:
            checks.append(release_check(root, 5))
            checks.extend(specialist_reviews(root, checks))
            checks.extend(check_review(root, PIPELINE[4]))
        return checks
    checks.extend(evaluate(root, number)['checks'])
    checks.extend(check_review(root, PIPELINE[number - 1]))
    if number >= 4:
        checks.append(verify(root, full=True))
    if number >= 5:
        checks.extend(specialist_reviews(root, checks))
        checks.append(coverage(root))
    if number == 6:
        checks.extend(check_p6(root))
        checks.extend(check_review(root, PIPELINE[4]))
    return checks


def skill_checks(root, skill):
    if skill in PIPELINE:
        return phase_checks(root, PIPELINE.index(skill) + 1)
    children = REGISTRY['skills'][skill].get('composes', [])
    if children:
        return [c for child in children for c in skill_checks(root, child)]
    checks = check_review(root, skill)
    phase = REGISTRY['skills'][skill]['phase']
    if phase in (4, 5, 'ppa-opt'):
        checks.append(verify(root, full=True))
    if phase == 5:
        checks.append(coverage(root))
    if skill in ('rtl-p5a-functional-closure', 'rtl-p5b-silicon-validation'):
        try:
            check_tracker(root)
            checks.append({'check': 'P5 AC closure', 'passed': True})
        except (OSError, ValueError, TypeError, AttributeError, KeyError) as exc:
            checks.append({'check': 'P5 AC closure', 'passed': False, 'reason': str(exc)})
        checks.extend(simulation_point_checks(root))
        checks.append(structure_check(root, 5, checks))
    for kind in KINDS:
        if skill == f'rtl-p5s-{kind}-verify':
            checks.append(domain_check(root, 5, kind))
    if skill == 'rtl-p5b-silicon-validation':
        checks.append(release_check(root, 5))
        checks.append(domain_check(root, 5))
        checks.extend(specialist_reviews(root, checks))
        checks.extend(check_review(root, 'rtl-p5a-functional-closure'))
    return checks


def verdict(checks):
    failed = [item for item in checks if not item['passed']]
    if not checks:
        return 'ERROR', 2
    if not failed:
        return 'PASS', 0
    if all(item.get('pending') for item in failed):
        return 'BLOCKED', 3
    return 'FAIL', 1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--phase', type=int, choices=range(1, 7))
    mode.add_argument('--skill', choices=sorted(CRITERIA))
    mode.add_argument('--rtl', action='store_true')
    mode.add_argument('--all', action='store_true')
    step = p.add_mutually_exclusive_group()
    step.add_argument('--entry', action='store_true')
    step.add_argument('--handoff', action='store_true')
    a = p.parse_args()
    if (a.entry or a.handoff) and not a.phase:
        p.error('entry/handoff requires a phase')
    root = a.root.resolve()
    try:
        if not root.is_dir():
            raise ValueError('root must be a directory')
        state_path(root)
        if a.phase:
            checks = phase_checks(root, a.phase, a.entry)
        elif a.skill:
            checks = skill_checks(root, a.skill)
        elif a.rtl:
            checks = [verify(root)]
            if (root / 'docs/03_uARCH/metadata/module-plan.json').exists():
                checks.append(structure_check(root, 4))
        else:
            checks = [c for n in range(1, 7) for c in phase_checks(root, n)]
        result, code = verdict(checks)
        print(json.dumps({'phase': a.phase, 'skill': a.skill, 'verdict': result, 'checks': checks}))
        return code
    except (OSError, ValueError, KeyError, AttributeError, TypeError, RuntimeError) as exc:
        print(json.dumps({'verdict': 'ERROR', 'error': str(exc)}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
