"""Resolve declarative completion criteria against actual handoffs and review records."""
import hashlib
import json
from pathlib import Path

from project_layout import ProjectLayout

from gates.handoff import validate_handoff
from gates.findings import validate
from gates.domains import KINDS, REVIEW, read
from document_paths import REGISTRY, phase_folder
from rtl_change_snapshot import snapshot
from verify_evidence import digest

ROOT = Path(__file__).resolve().parents[2]
CRITERIA = json.loads((ROOT / 'skill-completion-criteria.json').read_text())
CRITERIA.pop('_comment')
PIPELINE = REGISTRY['pipeline']


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def inputs(root, phase, skill=None):
    """Bind the decision to project inputs and outputs, excluding transient builds."""
    layout = ProjectLayout.detect(root)
    paths = {'specs/**/*', 'rat_config.json'}
    if layout.sgbuild:
        paths.add('.sgbuild/design.cfg')
        if phase >= 2:
            paths.update(('20.sim/05.uvmTestVector/**/*.c', '20.sim/05.uvmTestVector/**/*.h'))
        if phase >= 3:
            paths.update(('20.sim/10.run/Makefile', '20.sim/10.run/test.cfg', '20.sim/01.filelist/**/*.f'))
    for number in range(1, phase + 1):
        paths.update(REGISTRY['handoff_artifacts'][str(number)])
        paths.add(phase_folder(root, number).relative_to(root).as_posix() + '/**/*')
    if phase >= 2:
        paths.add('refc/**/*')
    if phase >= 3:
        paths.update(('bfm/**/*', layout.plan.as_posix()))
    if phase >= 4:
        paths.update(('rtl/**/*.f', 'models/**/*.f'))
    if phase >= 5:
        paths.add('reviews/phase-5-verify/**/*')
    values = snapshot(root) if phase >= 4 else {}
    if phase >= 4:
        # P5 testbenches may be added after P4. Only P4 unit results and design
        # inputs invalidate P4. Runtime evidence independently hashes its own TB.
        if phase == 4:
            values = {name: value for name, value in values.items() if not Path(name).is_relative_to(layout.sim)}
    # Domain reports are independent P5B outputs. They do not mutate P5A or
    # another specialist's work. Explicitly cited files are still checked below.
    ignored = set()
    if skill == P5A or skill in {f'rtl-p5s-{k}-verify' for k in KINDS}:
        for kind in KINDS:
            if skill != f'rtl-p5s-{kind}-verify':
                ignored.add(root / REVIEW / f'{kind}-report.md')
                ignored.add(phase_folder(root, 5) / 'metadata' / f'{kind}-results.json')
    for pattern in paths:
        for p in sorted(layout.matches(root, pattern)):
            if p not in ignored and p.is_file() and not p.is_symlink() and 'build' not in p.relative_to(root).parts:
                values[p.relative_to(root).as_posix()] = digest(p)
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


def review_path(root, skill):
    return root / '.rat/reviews' / (skill + '.json')


def scope(skill):
    phase = REGISTRY['skills'][skill]['phase']
    return phase if phase in range(1, 7) else 6


def evidence_file(root, name):
    path = root / name
    if not name or Path(name).is_absolute() or not path.resolve().is_relative_to(root):
        raise ValueError('expected a project-relative evidence path')
    if path.resolve().is_relative_to(root / '.rat/reviews'):
        raise ValueError('review records cannot serve as original evidence')
    if not path.is_file() or not path.stat().st_size:
        raise ValueError('missing or empty evidence: ' + name)
    return path


def coverage_met(row, targets):
    """Enforce configured goals and reject malformed or empty measurements."""
    code = row.get('coverage')
    func = row.get('func_coverage')
    if not isinstance(code, dict) or not isinstance(func, dict):
        return False
    hit, total = func.get('bins_hit'), func.get('bins_total')
    if type(hit) is not int or type(total) is not int or not 0 <= hit <= total or total == 0:
        return False
    measured = {'functional': 100 * hit / total}
    for metric in ('line', 'toggle', 'branch', 'fsm'):
        key = metric + '_pct'
        if key in code:
            measured[metric] = code[key]
        elif metric == 'fsm' and isinstance(code.get('no_fsm_reason'), str) and code['no_fsm_reason'].strip():
            continue
        elif metric in targets or metric == 'line':
            return False
    defaults = {'line': 90, 'toggle': 80, 'fsm': 70, 'branch': 80, 'functional': 95}
    for name, value in measured.items():
        minimum = targets.get(name, defaults[name])
        if (type(value) not in (int, float) or type(minimum) not in (int, float)
                or not 0 <= minimum <= value <= 100):
            return False
    return True


def unit_results(root):
    config = root / 'rat_config.json'
    targets = load(config).get('coverage', {}).get('targets', {}) if config.is_file() else {}
    reports = list(ProjectLayout.detect(root).matches(root, 'sim/**/*_unit_results.json'))
    if not reports:
        return False
    for path in reports:
        row = load(path)
        features = row.get('features', [])
        if not (row.get('ref_mismatches') == 0 and row.get('fail_count') == 0
                and row.get('pass_count', 0) > 0 and row['pass_count'] == row.get('total')
                and features and all(f.get('status') == 'PASS' and f.get('req_ids') for f in features)
                and coverage_met(row, targets)
                and row.get('codec_conformance') in ('PASS', 'N/A')):
            return False
    return True


P5A = 'rtl-p5a-functional-closure'
P5A_STATE = '.rat/state/p5a-state.json'


def check_review(root, skill):
    path = review_path(root, skill)
    if not path.is_file():
        return [{'check': 'self-review', 'passed': False, 'pending': True,
                 'reason': str(path.relative_to(root))}]
    review = read(path)
    current = review.get('revision') == inputs(root, scope(skill), skill)
    checks = [{'check': 'self-review', 'passed': current and review.get('skill') == skill
               and review.get('verdict') == 'PASS' and bool(review.get('summary', '').strip()),
               'reason': 'stale review' if not current else review.get('summary', '')}]
    try:
        validate_handoff(review, skill)
        checks[0]['handoff'] = review['handoff']
    except (ValueError, TypeError, KeyError, AttributeError, OSError) as exc:
        checks[0].update(passed=False, reason=f'invalid handoff: {exc}')
    if skill == P5A:
        try:
            state = evidence_file(root, P5A_STATE)
            data = load(state)
            gate = data['gates']['p5a_exit']
            if (data['status'] != 'completed' or gate['verdict'] != 'pass'
                    or any(gate[key] is not True for key in ('functional_pass', 'coverage_pass', 'traceability_pass'))
                    or review.get('p5a_state_sha256') != digest(state)):
                raise ValueError('P5A state is stale or incomplete')
            checks.append({'check': 'P5A exit state', 'passed': True})
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
            checks.append({'check': 'P5A exit state', 'passed': False, 'reason': str(exc)})
    try:
        validate(root, review, CRITERIA[skill].split('|'), evidence_file)
        checks.append({'check': 'finding dispositions', 'passed': True})
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError) as exc:
        checks.append({'check': 'finding dispositions', 'passed': False, 'reason': str(exc)})
    for key in CRITERIA[skill].split('|'):
        row = review.get('checks', {}).get(key, {})
        files = row.get('files', {})
        ok = bool(files) and bool(row.get('basis', '').strip()) and row.get('verdict') == 'PASS'
        try:
            ok = ok and all(digest(evidence_file(root, p)) == h for p, h in files.items())
        except (OSError, ValueError):
            ok = False
        if (key in ('unit-test-pass', 'ref-mismatches-zero')
                or key == 'coverage-met' and skill in (PIPELINE[3], PIPELINE[4], 'rtl-p4s-unit-test')):
            ok = ok and unit_results(root)
        if key == 'lint-pass':
            ok = ok and row.get('exit_code') == 0 and bool(row.get('command'))
        checks.append({'check': key, 'passed': bool(ok), 'reason': row.get('basis', 'missing evidence')})
    return checks
