"""Check cross-phase engineering claims independently of the review verdict."""
import re

from pathlib import Path

from project_layout import ProjectLayout

from document_paths import phase_folder
from gates.design_structure import IGNORE, ownership, require
from gates.documents import active, inspect_markdown, record, requirements, text
from gates.verdicts import report_passes
from verify_evidence import digest


def meaningful(value):
    return isinstance(value, str) and value.strip().casefold() not in {
        '', '-', 'tbd', 'todo', 'pass', 'none', 'n/a', 'placeholder'}


def trace(root, phase):
    rows = requirements(root, phase)
    prior = set() if phase == 1 else {r['id'] for r in requirements(root, phase - 1)}
    linked, ids, cases = set(), set(), set()
    for row in rows:
        if phase == 1:
            source = root / row['source'].partition('#')[0]
            require(source.is_relative_to(root / 'specs') and meaningful(row['clause'])
                    and row['clause'] in text(root, source), f"{row['id']}: missing source excerpt")
        else:
            links = set(row['upstream']) & prior
            require(links, f"{row['id']}: no direct upstream requirement")
            linked.update(links)
        trigger = row['trigger']
        require(meaningful(trigger) and isinstance(row['acceptance_criteria'], list)
                and row['acceptance_criteria'], 'expected trigger and structured acceptance criteria')
        for ac in row['acceptance_criteria']:
            pair = (trigger, ac['expected_result'])
            require(meaningful(pair[1]) and meaningful(ac['ac_id']) and ac['ac_id'] not in ids
                    and pair not in cases, 'missing or duplicate acceptance observation')
            cases.add(pair)
            ids.add(ac['ac_id'])
    require(linked == prior, f'untraced requirements {prior - linked}')


def allocation(root):
    _, groups = ownership(root)
    for req in requirements(root, 1):
        owners = [g['name'] for g in groups.values() if req['id'] in g['requirements']]
        require(len(owners) == 1, f"{req['id']}: assign one primary group, use supports for contributors")
    for name, group in groups.items():
        for key in group.get('supports', []):
            require(any(key in g['requirements'] for k, g in groups.items() if k != name),
                    f'{name}: unknown or self-supported requirement {key}')


def timing(root):
    data = record(root, 3, 'timing-checks.json')
    oracle = root / data['oracle']
    require(oracle.is_relative_to(phase_folder(root, 3) / 'timing'), 'keep golden vectors in P3 timing/')
    expected = {}
    for line in text(root, oracle).splitlines():
        key, value = line.split()
        require(key not in expected and value.isdecimal(), 'invalid timing vector')
        expected[key] = int(value)
    require(expected and meaningful(data['unit']) and meaningful(data['derivation']),
            'document independent timing reference and unit')
    model = root / data['model']
    require(ProjectLayout.detect(root).is_timing_source(model.relative_to(root)) and text(root, model).strip(), 'missing BFM source')
    log = root / data['log']
    body = text(root, log)
    for path in (oracle, model, log):
        require(data['sha256'][path.relative_to(root).as_posix()] == digest(path), 'stale timing evidence')
    observed = re.findall(r'^RAT_TIMING (\S+) (\d+)$', body, re.M)
    require(len(observed) == len(expected) and {k: int(v) for k, v in observed} == expected,
            'missing or mismatched independent timing vector')
    faults = re.findall(r'^RAT_TIMING_FAULT (\S+) (\d+)$', body, re.M)
    require(faults and all(k in expected and int(v) != expected[k] for k, v in faults),
            'no detected timing perturbation')


def interfaces(root, phase):
    modules = record(root, 3, 'module-plan.json')['modules']
    for row in modules:
        name = row['name']
        ports = row['ports']
        require(isinstance(ports, dict) and ports and all(
            re.fullmatch(r'(input|output|inout)(?: .+)?', value) for value in ports.values()),
            f'{name}: specify port directions and types')
        for key in ('priority', 'reset', 'latency'):
            require(meaningful(row[key]), f'{name}: missing {key}')
        note = text(root, phase_folder(root, 3) / 'modules' / (name + '.md'))
        require(all(re.search(r'\b' + re.escape(p) + r'\b', note) for p in ports),
                f'{name}: undocumented port')
        if phase < 4:
            continue
        source = root / ProjectLayout.detect(root).module_source(root, row)
        clean = IGNORE.sub(' ', text(root, source))
        match = re.search(r'\bmodule\s+' + re.escape(name) + r'\s*(?:#\s*\(.*?\)\s*)?\((.*?)\)\s*;', clean, re.S)
        require(match, f'{name}: expected ANSI module header')
        actual = {}
        for decl in match[1].split(','):
            tokens = decl.split()
            require(len(tokens) >= 2 and tokens[-1] not in actual, f'{name}: use explicit ANSI declarations')
            actual[tokens[-1]] = ' '.join(tokens[:-1])
        require(actual == ports, f'{name}: P3 port declaration differs from RTL')


def adverse(root):
    cases = record(root, 5, 'adverse-tests.json')
    require(isinstance(cases, list) and cases, 'missing adverse test')
    ids = {r['id'] for r in requirements(root, 3)}
    seen = set()
    for case in cases:
        name = case['id']
        require(name not in seen and meaningful(name) and case['requirement'] in ids
                and meaningful(case['expected']), 'missing or duplicate adverse case')
        seen.add(name)
        path = root / case['log']
        lines = text(root, path).splitlines()
        require(case['sha256'] == digest(path) and
                lines.count(f"RAT_DETECTED {name} {case['expected']}") == 1,
                f'{name}: missing expected negative observation')


def disposition(root):
    rec = record(root, 6, 'consistency.json')
    require(rec['cc1']['basis'] != rec['cc2']['basis'], 'CC1 and CC2 need distinct observations')
    issues = rec['findings']
    require(isinstance(issues, list) and (issues or meaningful(rec.get('counterexample_search'))),
            'record findings or the adverse checks performed')
    seen = set()
    for item in issues:
        require(all(meaningful(item[key]) for key in ('id', 'owner', 'impact', 'reason'))
                and item['id'] not in seen and item['status'] in ('resolved', 'rejected'),
                'incomplete or unresolved review finding')
        seen.add(item['id'])
        proof = root / item['evidence']
        require(text(root, proof).strip() and item['sha256'] == digest(proof),
                'missing or stale finding disposition')


def chapters(root, path, template, reader):
    body = inspect_markdown(root, path)
    require('{{' not in body, f'unfilled template {path.name}')
    source = Path(__file__).resolve().parents[2] / 'runtime/templates' / (template + '.md')
    headings = re.findall(r'^## (.+)$', source.read_text(encoding='utf8'), re.M)
    sections = re.split(r'^## (.+)$', re.sub(r'(?s)<!--.*?-->|```.*?```', '', body), flags=re.M)
    titles = sections[1::2]
    if reader:
        titles = [t.partition('. ')[0] for t in titles]
        headings = [t.partition('. ')[0] for t in headings]
    require(titles == headings, f'{path.name}: expected chapters {headings}')
    seen = set()
    for title, section in zip(titles, sections[2::2]):
        words = re.sub(r'\[[^\]]*\]\([^)]+\)|^#+ .+$', '', section, flags=re.M).strip()
        require(meaningful(words) and words not in seen, f'{path.name}: empty or repeated {title}')
        seen.add(words)
        if reader or title == 'Challenge':
            require(re.search(r'\]\((?!https?://|#)[^)\s]+\)', section),
                    f'{path.name}: missing local evidence in {title}')

    return dict(zip(titles, sections[2::2]))


def evidence_rows(section, width, label):
    """Use visible, translatable tables. Ignore code, comments and other chapters."""
    lines = section.splitlines()
    def cells(line):
        return [v.strip().strip('`').strip() for v in line.strip()[1:-1].split('|')]
    def table_line(line):
        return line.strip().startswith('|') and line.strip().endswith('|')
    for i, line in enumerate(lines[:-1]):
        if not table_line(line) or not table_line(lines[i + 1]):
            continue
        rule = cells(lines[i + 1])
        if not all(re.fullmatch(r':?-{3,}:?', value) for value in rule):
            continue
        require(len(cells(line)) == len(rule) == width, f'{label}: expected {width} columns')
        rows = []
        seen = set()
        for data in lines[i + 2:]:
            if not table_line(data):
                break
            row = cells(data)
            require(len(row) == width and all(meaningful(v) for v in row),
                    f'{label}: incomplete evidence row')
            require(row[0] not in seen, f'{label}: duplicate {row[0]}')
            seen.add(row[0])
            rows.append(row)
        if rows:
            return rows
        break
    raise ValueError(f'{label}: missing evidence table')


def module_cells(root, module, run):
    if run['method'] != 'yosys':
        return 'unreported'
    body = text(root, root / run['log'])
    before, marker, _ = body.rpartition('=== design hierarchy ===')
    # Restrict lookup to the final stat pass. Never borrow a different module's count.
    final = re.split(r'(?m)^\d+\. Printing statistics\.', before)[-1]
    sections = re.split(r'(?m)^=== (.+?) ===\s*$', final)
    stats = dict(zip(sections[1::2], sections[2::2]))
    block = stats.get(module, stats.get('\\' + module, ''))
    match = re.search(r'(?m)^\s*(?:Number of cells:\s*(\d+)|(\d+)\s+cells)\s*$', block)
    return (match[1] or match[2]) if marker and match else 'unreported'


def publication(root, phase, sections, observations):
    if phase == 2:
        valid = {r['id'] for r in requirements(root, 1)}
        for req, chosen, alternative, constraint, cost in evidence_rows(sections['2'], 5, 'ARCH'):
            require(req in valid and chosen.casefold() != alternative.casefold()
                    and constraint != cost, f'ARCH: compare distinct options against {req}')
    elif phase == 3:
        ref = record(root, 3, 'timing-checks.json')
        expected = dict(line.split() for line in text(root, root / ref['oracle']).splitlines())
        for case, ticks, unit, launch, sample in evidence_rows(sections['3'], 5, 'uARCH'):
            require(expected.get(case) == ticks and unit == ref['unit'] and launch != sample,
                    f'uARCH: check timing reference and edge ordering for {case}')
    elif phase == 4:
        plan = {m['name']: m for m in record(root, 3, 'module-plan.json')['modules']}
        runs = record(root, 4, 'synthesis.json')
        rows = evidence_rows(sections['2'], 5, 'RTL')
        require({r[0] for r in rows} == set(plan), 'RTL: cover each planned module')
        for name, port, behavior, count, impact in rows:
            require(port in plan[name]['ports'] and behavior != impact,
                    f'RTL: explain implementation at a declared port of {name}')
            require(count == module_cells(root, name, runs[name]), f'RTL: check synthesis count for {name}')
    elif phase in (5, 6):
        totals = {}
        for _, point, _, count in observations:
            totals[point] = totals.get(point, 0) + count
        label, chapter = ('DV', '1') if phase == 5 else ('REVIEW', '4')
        rows = evidence_rows(sections[chapter], 5, label)
        if phase == 5:
            require({r[0] for r in rows} == set(totals), 'DV: cover every measured point')
        for point, count, a, b, c in rows:
            require(point in totals and count == str(totals[point]),
                    f'{label}: wrong observation count for {point}')
            require(len({a.casefold(), b.casefold(), c.casefold()}) == 3,
                    f'{label}: separate descriptions for {point}')


def check_phase(root, phase, observations=None):
    result = {'check': 'engineering handoff', 'passed': False}
    try:
        folder = phase_folder(root, phase)
        sections = chapters(root, active(root, phase), folder.name[3:], True)
        chapters(root, folder / 'agent/handoff.md', 'handoff', False)
        if phase <= 3:
            trace(root, phase)
        if phase == 2:
            allocation(root)
        if phase in (3, 4):
            interfaces(root, phase)
        if phase == 3:
            timing(root)
            require(report_passes(root / 'reviews/phase-3-uarch/uarch-review.md'),
                    'missing or failed microarchitecture review')
        if phase == 5:
            adverse(root)
        if phase == 6:
            disposition(root)
        if phase in (5, 6) and observations is None:
            from gates.simulation_points import simulation_point_checks
            observations = []
            checks = simulation_point_checks(root, observations=observations)
            require(all(c['passed'] for c in checks), 'invalid observation evidence')
        publication(root, phase, sections, observations)
        from gates.details import verify
        verify(root, phase, observations)
        result['passed'] = True
    except (ValueError, TypeError, KeyError, AttributeError, IndexError, RuntimeError, OSError) as exc:
        result['reason'] = str(exc)
    return result
