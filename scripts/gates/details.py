"""Reconstruct the reader's detailed views from phase evidence. No EDA dependency."""
from collections import Counter
from html import escape
from pathlib import Path
import re

from document_paths import phase_folder
from gates.design_structure import IGNORE, ownership, require
from gates.documents import active, record, requirements, text
from gates.simulation_points import read_plan
from gates.release import manifest, matrix
from project_layout import ProjectLayout
from verify_evidence import digest, point_plan


def field(value):
    require(isinstance(value, str) and value.strip().lower() not in
            {'', 'tbd', 'todo', '-', 'n/a', 'placeholder'} and
            not re.search(r'[\r\n|]|{{', value), 'expected a single descriptive field')
    return value


def identifier(value):
    require(re.fullmatch(r'[A-Za-z_]\w*', value), f'invalid identifier {value}')
    return value


def table(header, rows):
    def line(row):
        return '| ' + ' | '.join(map(str, row)) + ' |\n'
    return line(header) + line(['---'] * len(header)) + ''.join(map(line, rows))


def architecture(root):
    ip, groups = ownership(root)
    wiring = record(root, 2, 'functional-groups.json')['connections']
    nodes = {k: f'G{i}' for i, k in enumerate(groups)}
    graph = [f'    {node}["{name}"]' for name, node in nodes.items()]
    rows, seen = [], set()
    for src, dst, signals, domain, contract in wiring:
        for key in [src, dst]:
            if key not in nodes:
                require(identifier(key).startswith('ext_'), f'unknown endpoint {key}')
                nodes[key] = f'X{len(nodes)}'
                graph.append(f'    {nodes[key]}(["{key[4:]}"])')
        require(src != dst and (src in groups or dst in groups), 'invalid group connection')
        require(re.fullmatch(r'[\w ,./+-]+', field(signals)), 'invalid signal bundle')
        require((src, dst, signals) not in seen, 'repeated interface')
        seen.add((src, dst, signals))
        graph.append(f'    {nodes[src]} -->|{signals}| {nodes[dst]}')
        rows.append([src, dst, signals, field(domain), field(contract)])
    require(all(any(k in pair[:2] for pair in rows) for k in groups), 'unconnected functional group')
    heading = f'# {ip} · Interfaces\n\n```mermaid\nflowchart LR\n'
    body = heading + '\n'.join(graph) + '\n```\n\n'
    body += table(['Source', 'Sink', 'Bundle', 'Domain', 'Transfer rule'], rows)
    body += '\n' + table(['Group', 'Responsibility', 'State'], [
        [name, g['responsibility'], ', '.join(g['states']) or '—'] for name, g in groups.items()])
    return {'figures/interfaces.md': body}


def state_graph(plan):
    if not plan.get('transitions'):
        require(all(m['reset'].lower() == 'stateless' for m in plan['modules']),
                'stateful design needs a behavior diagram')
        return field(plan['stateless_reason'])
    edges, seen, reachable = [], set(), {'[*]'}
    for src, dst, trigger in plan['transitions']:
        for key in (src, dst):
            if key != '[*]':
                identifier(key)
        require(not re.search(r'[;<>`%]', field(trigger)), 'unsafe transition label')
        require((src, trigger) not in seen and (src, dst) != ('[*]', '[*]'), 'ambiguous transition')
        seen.add((src, trigger))
        edges.append(f'    {src} --> {dst} : {trigger}')
    for _ in edges:
        reachable.update(dst for src, dst, _ in plan['transitions'] if src in reachable)
    require(all(src in reachable for src, _, _ in plan['transitions']), 'unreachable state or no reset')
    return '```mermaid\nstateDiagram-v2\n' + '\n'.join(edges) + '\n```'


def timing_view(root):
    cfg = record(root, 3, 'timing-checks.json')
    wave = record(root, 3, 'wavedrom.json')
    signals = wave['signal']
    require(set(wave) == {'signal'} and isinstance(signals, list) and len(signals) >= 2,
            'use the binary WaveDrom profile')
    traces = {}
    for lane in signals:
        name, code = identifier(lane['name']), lane['wave']
        require(set(lane) == {'name', 'wave'} and name not in traces and
                re.fullmatch(r'[01][01.]*', code), 'invalid or duplicate WaveDrom signal')
        states = []
        for bit in code:
            states.append(states[-1] if bit == '.' else bit)
        traces[name] = ''.join(states)
    vector = cfg['vector']
    oracle = dict(line.split() for line in text(root, root / cfg['oracle']).splitlines())
    ticks = int(oracle[vector])
    values = traces[cfg['response']]
    require(len({len(v) for v in traces.values()}) == 1 and values.find(cfg['active']) == ticks
            and cfg['active'] in ('0', '1'), 'response does not match the selected timing vector')
    # One column per simulated tick, drawn without browser plugins or remote dependencies.
    width = max(165, 9 * max(map(len, traces)) + 30)
    step = max(14, min(68, 920 // len(values)))
    size = width + len(values) * step + 28
    height = 105 + 42 * len(traces)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{height}" '
           f'viewBox="0 0 {size} {height}" font-family="monospace" font-size="14" fill="#17324d">',
           '<rect width="100%" height="100%" fill="#f5f9fc"/>',
           f'<text x="18" y="26">Model · {escape(vector)} / {ticks} {escape(cfg["unit"])}</text>']
    for t in range(len(values)):
        x = width + t * step
        if t == ticks or (t % (1 if step >= 38 else 5) == 0 and abs(t-ticks)*step >= 30):
            svg += [f'<path d="M{x} 57V{height-24}" stroke="#b6ccda"/>',
                    f'<text x="{x}" y="50" text-anchor="middle">{t}</text>']
    for i, (name, bits) in enumerate(traces.items()):
        y = 82 + 42 * i
        coords = ''.join(f'V{y + (9 if b=="0" else -9)}h{step}' for b in bits)
        svg += [f'<text x="18" y="{y+4}">{escape(name)}</text>',
                f'<path d="M{width} {y + (9 if bits[0]=="0" else -9)}{coords}" '
                'stroke="#096976" stroke-width="2.5" fill="none"/>']
    svg.append(f'<path d="M{width+ticks*step} 56V{height-18}" stroke="#d04723" '
               'stroke-width="2" stroke-dasharray="5 4"/></svg>')
    graph = state_graph(record(root, 3, 'module-plan.json'))
    doc = (f'# {vector} · {ticks} {cfg["unit"]}\n\n![Model](sequence.svg)\n\n'
           '[WaveDrom](../metadata/wavedrom.json) · [Oracle](reference.txt)\n\n'
           '## Control\n\n' + graph + '\n')
    return {'timing/sequence.md': doc.replace('(reference.txt)', '(' + Path(cfg['oracle']).name + ')'),
            'timing/sequence.svg': '\n'.join(svg) + '\n'}


def logic_view(root):
    modules = record(root, 3, 'module-plan.json')['modules']
    data = record(root, 4, 'logic.json')
    require(set(data) == {m['name'] for m in modules}, 'missing module logic analysis')
    pages = {}
    for m in modules:
        name = m['name']
        src = ProjectLayout.detect(root).module_source(root, m).as_posix()
        rtl = IGNORE.sub(' ', text(root, root / src))
        item = data[name]
        page = f'# [{name}](../../../{src})\n\n'
        page += f"{m['reset']}\n\n{m['priority']}\n\n"
        rows, used = [], set()
        for key, description in [('registers', 'State'), ('combinational', 'Combinational')]:
            if not item[key]:
                rows.append([description, '—', '—', field(item[key + '_reason'])])
            for net, condition, effect in item[key]:
                require(net not in used and re.search(r'\b' + identifier(net) + r'\b', rtl),
                        f'{name}: missing or duplicate RTL signal {net}')
                used.add(net)
                rows.append([description, net, field(condition), field(effect)])
        require(used, f'{name}: no logic analysis')
        page += table(['Function', 'Signal', 'Condition', 'Effect'], rows)
        pages[f'modules/{name}.md'] = page + '\n' + field(item['critical_path']) + '\n'
    return pages


def failure_link(root, case):
    label = case['id']
    kind = case['kind']
    require(re.fullmatch(r'[A-Za-z0-9_-]+', label), 'invalid adverse ID')
    if kind == 'response':
        log = text(root, root / case['log'])
        require('waveform' not in case and not any(line.startswith(f'RAT_WAVE {label} ')
                for line in log.splitlines()), 'expected responses cannot claim failure traces')
        return field(case['reason'])
    require(kind == 'fault', 'classify adverse case as fault or response')
    relative = 'waveforms/' + label + '.vcd'
    path = phase_folder(root, 5) / relative
    require(path.is_file() and path.resolve() == path, 'missing or unsafe failure waveform')
    sha = digest(path)
    marker = f'RAT_WAVE {label} {sha}'
    require(text(root, root / case['log']).splitlines().count(marker) == 1,
            f'{label}: waveform does not match the fault log')
    stamps, signals, changes = 0, set(), 0
    end = -1
    with path.open(encoding='utf8') as stream:
        for line in stream:
            parts = line.strip().split()
            if len(parts) >= 5 and parts[0] == '$var':
                signals.add(parts[3])
            if line.startswith('#'):
                tick = int(line[1:])
                require(tick >= end, 'nonmonotonic VCD')
                end = tick
                stamps += 1
            if end > 0 and parts and (parts[0][0] in '01xzXZ' and parts[0][1:] in signals
                                    or parts[0][0] in 'bB' and parts[-1] in signals):
                changes += 1
    require(signals and stamps >= 2 and changes, f'{label}: empty VCD')
    return f'[VCD · {end} ticks](../{relative})'


def testcase_view(root, rows, observations):
    plan = read_plan(root)
    runs = {}
    for _, point, run, count in observations:
        runs.setdefault(point, []).append((run, count))
    require(set(plan) == set(runs) == {r[0] for r in rows}, 'testcase inventory mismatch')
    adverse = record(root, 5, 'adverse-tests.json')
    contracts = {row['id']: {ac['ac_id'] for ac in row['acceptance_criteria']
                               if isinstance(ac, dict)} for row in requirements(root, 3)}
    faults = {}
    for case in adverse:
        point = case['point']
        require(point in plan, 'adverse case needs an active point')
        ids = contracts[case['requirement']]
        require(not ids or plan[point]['requirement'] in ids, 'fault linked to the wrong acceptance criterion')
        faults.setdefault(point, []).append([case['id'], case['expected'], failure_link(root, case)])
    pages, index = {}, []
    for i, (point, count, trigger, outcome, fail) in enumerate(rows, 1):
        test = plan[point]
        name = f'TC-{i:03}.md'
        index.append([f'[{point}]({name})', test['requirement'], test['kind'], count])
        body = f"# {point} · {test['requirement']}\n\n"
        body += table(['Stimulus', 'Expected', 'Reject'], [[trigger, outcome, fail]])
        body += f"\n{test['kind']} · {test['basis']}\n\n"
        body += f"[Plan](../../../{point_plan(root).relative_to(root).as_posix()}) · {test['source']}\n\n"
        body += table(['Selected run', 'Observations'], sorted(runs[point]))
        if point in faults:
            body += '\n' + table(['Adverse case', 'Signature', 'Evidence'], faults[point])
        pages['testcases/' + name] = body
    pages['testcases/index.md'] = '# Testcases\n\n' + table(
        ['Case', 'AC', 'Checker', 'Observations'], index)
    pages['testcases/index.md'] += matrix(root)
    return pages


def review_view(root, rows, observations):
    measured = {point for _, point, _, count in observations if count > 0}
    plan = read_plan(root)
    require(measured == set(plan), 'review needs all measured points')
    adverse = record(root, 5, 'adverse-tests.json')
    faults = [c for c in adverse if c['kind'] == 'fault']
    for item in adverse:
        require(item['point'] in measured, 'unmeasured adverse point')
        failure_link(root, item)
    counts, risks = Counter(), []
    for point, count, risk, owner, follow in rows:
        level, _, impact = risk.partition(' / ')
        require(level in {'High', 'Medium', 'Low'} and field(impact), 'classify each residual risk')
        counts[level] += 1
        risks.append([level, point, count, impact, owner, follow])
    body = '# Review scope\n\n' + table(['Metric', 'Count'], [
        ['Measured points / planned', f'{len(measured)}/{len(plan)}'],
        ['Selected runs', len({run for _, _, run, _ in observations})],
        ['Faults with retained VCD', len(faults)],
        ['Expected error responses', len(adverse) - len(faults)],
        *[(level, counts[level]) for level in ('High', 'Medium', 'Low')]])
    body += '\n' + table(['Impact', 'Point', 'Samples', 'Exposure', 'Owner', 'Closure'], risks)
    return {'figures/quality.md': body + matrix(root)}


def build(root, phase, observations=None):
    if phase in (2, 3, 4):
        outputs = {2: architecture, 3: timing_view, 4: logic_view}[phase](root)
        if phase == 4:
            outputs['metadata/physical-inputs.json'] = manifest(root)
        return outputs
    from gates.engineering import adverse, evidence_rows
    from gates.simulation_points import simulation_point_checks
    adverse(root)
    if observations is None:
        observations = []
        checks = simulation_point_checks(root, observations=observations)
        require(all(row['passed'] for row in checks), 'resolve simulation evidence first')
    chapter = 1 if phase == 5 else 4
    main = text(root, active(root, phase))
    body = re.sub(r'(?s)<!--.*?-->|```.*?```', '', main)
    sections = re.split(r'^## (.+)$', body, flags=re.M)
    chapters = {title.partition('. ')[0]: value for title, value in zip(sections[1::2], sections[2::2])}
    rows = evidence_rows(chapters[str(chapter)], 5, 'detail')
    totals = Counter()
    for _, point, _, count in observations:
        totals[point] += count
    require(all(r[0] in totals and r[1] == str(totals[r[0]]) for r in rows), 'stale point totals')
    return (testcase_view if phase == 5 else review_view)(root, rows, observations)


def verify(root, phase, observations=None):
    if phase == 1:
        return
    if phase == 6:
        verify(root, 5, observations)
    folder = phase_folder(root, phase)
    main = re.sub(r'(?s)<!--.*?-->|```.*?```', '', text(root, active(root, phase)))
    outputs = build(root, phase, observations)
    if phase == 5:
        for page in (folder / 'testcases').glob('TC-*.md'):
            if re.fullmatch(r'TC-\d+\.md', page.name):
                require('testcases/' + page.name in outputs, 'obsolete generated testcase')
    for rel, expected in outputs.items():
        if phase != 5 or rel == 'testcases/index.md':
            require(f']({rel})' in main, f'link {rel} from the reader document')
        require(text(root, folder / rel) == expected, f'stale detail {rel}')
