"""Validate declared domain intent and evidence, never infer physical signoff."""
import hashlib
import json
import math
import re

from document_paths import metadata
from gates import power
from gates.design_structure import IGNORE, INSTANCE
from gates.verdicts import evidence_lines, report_passes
from run_synthesis import inventory
from verify_evidence import digest

KINDS = ('cdc', 'rdc', 'power')
TABLES = {
    'clock': ('clocks', 'source relation'),
    'reset': ('resets', 'source assertion release sequence'),
    'power': ('supplies', 'voltage modes controls'),
}
POLICIES = {
    'cdc': 'protocol synchronization constraints',
    'rdc': 'protection ordering recovery',
    'power': 'isolation level_shift retention wake',
}
REVIEW = 'reviews/phase-5-verify'


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def fields(row, keys):
    for key in keys.split():
        value = row.get(key)
        require(isinstance(value, str) and value.strip().lower() not in
                ('', '-', 'n/a', 'tbd', 'unknown', 'todo'), f'missing or unresolved {key}')


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def local(root, name):
    path = root / name
    require(path.is_relative_to(root) and path.resolve() == path and path.is_file()
            and path.stat().st_size, f'missing or unsafe evidence {name}')
    return path


def unique(pairs):
    data = {}
    for key, value in pairs:
        require(key not in data, f'duplicate key {key}')
        data[key] = value
    return data


def read(path):
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique)


def applicability(scope):
    for key, _ in TABLES.values():
        names = scope[key]
        require(isinstance(names, list) and all(isinstance(n, str) and n.strip() for n in names)
                and len(set(names)) == len(names), f'invalid {key}')
    require(scope['supplies'], 'declare the supply, including always-on designs')
    for key, domain in [('cdc', 'clocks'), ('rdc', 'resets'), ('power_intent', 'supplies')]:
        require(type(scope[key]) is bool, f'declare {key}')
        if not scope[key]:
            require(len(scope[domain]) <= 1, f'{domain} require {key} analysis')
            fields(scope['rationale'], key)
    budget = scope['power_budget_mw']
    if budget is None:
        fields(scope['rationale'], 'budget')
    else:
        require(number(budget), 'invalid power budget')
    return {k for k in KINDS if (scope[k] if k != 'power' else
                                scope['power_intent'] or budget is not None)}


def connected_pin(source, instance, pin):
    """Check one explicit local named port binding, leaving connectivity to elaboration."""
    text = IGNORE.sub(' ', source)
    matches = [m for m in INSTANCE.finditer(text) if m[2] == instance]
    if len(matches) != 1 or not re.fullmatch(r'[a-zA-Z_][\w$]*', pin):
        return False
    # Split at top-level commas only. A reference to a field or a function
    # inside another port expression is not a connection to the requested pin.
    start = matches[0].end()
    depth = 0
    bound = False
    for i in range(start, len(text)):
        token = text[i]
        if token == ';':
            break
        if depth == 0 and token in ',)':
            port = text[start:i].strip()
            if re.fullmatch(r'\.\s*' + re.escape(pin) + r'\s*\(\s*\S.*\)', port, re.S):
                bound = True
            if token == ')':
                return bound
            start = i + 1
        elif token in '([{':
            depth += 1
        elif token in ')]}':
            depth -= 1
    return False


def contracts(root, phase, inputs):
    def load(n, name):
        path = local(root, metadata(root, n, name + '.json'))
        inputs[path.relative_to(root).as_posix()] = digest(path)
        return read(path)

    scope = load(1, 'domain-scope')
    active = applicability(scope)
    power.scope_check(scope)
    paths = {k: {} for k in active}
    sources = {}
    if phase >= 4 and (root / 'rtl/filelist_top.f').exists():
        # Reject obvious undeclared event controls even for an all-out-of-scope claim.
        # This conservative source check does not recover connectivity or reset cones.
        sources = inventory(root)
        require(not any(name.startswith(('sim/', 'models/cells/power/')) for name in sources),
                'simulation-only power resources in design filelist')
        for name in sources:
            if name.endswith(('.sv', '.v')):
                text = re.sub(r'//[^\n]*|/\*.*?\*/', '', local(root, name).read_text(), flags=re.S)
                for event in re.findall(r'@\s*\(([^)]*)\)', text):
                    edges = re.findall(r'\b(?:posedge|negedge)\s+(\w+)', event)
                    if edges and not scope['cdc']:
                        require(edges[0] in scope['clocks'], f'undeclared clock {edges[0]} in {name}')
                    if not scope['rdc']:
                        require(set(edges[1:]) <= set(scope['resets']), f'undeclared reset in {name}')
    if phase >= 3:
        for kind in KINDS:
            if kind not in active or (kind == 'power' and not scope['power_intent']):
                require(not metadata(root, 3, kind + '-crossings.json').exists(),
                        f'{kind} crossings contradict scope')
    if phase < 2 or not active:
        return scope, paths
    intent = scope['power_intent']
    if intent:
        control = load(2, 'power-control')
        power.control_check(scope, control, fields)
    required = ['clock', 'reset'] if active - {'power'} or intent else []
    if 'power' in active:
        required.append('power')
    for table in required:
        names, keys = TABLES[table]
        rows = load(2, table + '-domains')
        require(isinstance(rows, dict) and set(rows) == set(scope[names]), f'{table} map mismatch')
        for row in rows.values():
            fields(row, keys)
            if table == 'reset':
                require(row['clock'] in scope['clocks'], 'reset release clock missing')
    if phase < 3:
        return scope, paths

    tests = set()
    for kind, table in [('cdc', 'clock'), ('rdc', 'reset'), ('power', 'power')]:
        if kind not in active or (kind == 'power' and not intent):
            continue
        spec = load(3, kind + '-crossings')
        if kind == 'power' and scope['controller'] == 'ppu_pcsm':
            fields(spec['transition'], 'shutdown restart denial timeout')
        crossings = spec['paths']
        require(isinstance(crossings, dict), f'invalid {kind} paths')
        if not crossings:
            fields(spec, 'no_crossing_reason')
        for key, row in crossings.items():
            require(key.startswith(kind + '.') and len(key) > len(kind) + 1, f'invalid ID {key}')
            fields(row, 'source destination test ' + POLICIES[kind])
            if kind == 'power':
                power.path_check(row, fields)
                if row['implementation'] == 'UPF_INSERTED' and row.get('strategy_type', 'isolation') == 'isolation':
                    require(row['supply'].split('.')[0] in scope['supplies'], 'unknown isolation supply')
                    if scope['controller'] == 'ppu_pcsm':
                        require(row['supply'].split('.')[0] != control['switched_supply'],
                                'isolation loses power during shutdown')
            if not row['test'].startswith('tool.'):
                tests.add(row['test'])
            domains = scope[TABLES[table][0]]
            require(row['from'] in domains and row['to'] in domains and row['from'] != row['to'],
                    f'invalid {kind} endpoints for {key}')
        paths[kind] = crossings
    if tests:
        plan = local(root, 'sim/verification-points.json')
        inputs['sim/verification-points.json'] = digest(plan)
        require(tests <= {row['id'] for row in read(plan)['points']}, 'unplanned domain test')
    if phase < 4:
        return scope, paths

    impl = load(4, 'domain-implementation')
    require(sources, 'missing active RTL filelist')
    inputs.update(sources)
    expected = {key for group in paths.values() for key in group}
    require(set(impl['paths']) == expected, 'implementation path inventory mismatch')
    if intent:
        files = [impl['upf'], *impl.get('upf_fragments', [])]
        commands = []
        for name in files:
            require(name.startswith('power/') and name.endswith('.upf'), 'expected power/*.upf')
            path = local(root, name)
            inputs[name] = digest(path)
            commands.extend(power.upf_commands(path.read_text(encoding='utf-8')))
    for key, item in impl['paths'].items():
        fields(item, 'file')
        name = item['file']
        require(name in sources and name.endswith(('.v', '.sv')), f'{key} outside active RTL')
        if key.startswith('power.'):
            power.binding(paths['power'][key], item, local(root, name).read_text(encoding='utf-8'),
                          commands, connected_pin)
            continue
        fields(item, 'instance pin')
        require(connected_pin(local(root, name).read_text(encoding='utf-8'), item['instance'], item['pin']),
                f"{key} missing or ambiguous binding {item['instance']}.{item['pin']} in {name}")
    if active - {'power'}:
        name = impl['constraints']
        require(name.endswith('.sdc'), 'invalid constraints')
        inputs[name] = digest(local(root, name))
    return scope, paths


def measurement(root, result, budget, inputs):
    fields(result, 'pvt workload activity library')
    for key in ('activity', 'library'):
        path = local(root, result[key])
        require(digest(path) == result[key + '_sha256'], f'stale {key}')
        require(inputs[key] == result[key], f'unplanned {key}')
    coverage = result['coverage_pct']
    require(number(coverage) and 0 < coverage <= 100 and coverage >= inputs['min_coverage_pct'],
            'insufficient activity coverage')
    require(number(result['total_mw']) and result['total_mw'] <= budget, 'missing or excessive total_mw')


def normalized(log):
    """The site adapter appends its measured summary to the captured tool transcript."""
    lines = log.read_text(encoding='utf-8').splitlines()
    records = [line[11:] for line in lines if line.startswith('RAT_DOMAIN ')]
    require(len(records) == 1 and any(line.strip() and not line.startswith('RAT_DOMAIN ')
                                     for line in lines), 'expected tool transcript and one RAT_DOMAIN record')
    obj = json.loads(records[0], object_pairs_hook=unique)
    require(isinstance(obj, dict) and not {'log', 'log_sha256'} & obj.keys(), 'invalid adapter record')
    return obj


def evidence(root, kind, paths, scope, fingerprint):
    path = local(root, metadata(root, 5, kind + '-results.json'))
    result = read(path)
    fields(result, 'tool command log')
    require(result['inputs_sha256'] == fingerprint, f'stale {kind} inputs')
    require(result['kind'] == kind and result['verdict'] == 'PASS', f'{kind} not PASS')
    for key in ('exit_code', 'violations', 'unclassified'):
        require(type(result[key]) is int and result[key] == 0, f'{kind} unresolved {key}')
    log = local(root, result['log'])
    require(log.suffix in ('.log', '.rpt') and digest(log) == result['log_sha256'],
            f'{kind} stale run log')
    summary = normalized(log)
    expected_record = dict(summary, log=result['log'], log_sha256=digest(log))
    require(json.dumps(result, sort_keys=True) == json.dumps(expected_record, sort_keys=True),
            'result differs from adapter record')
    require(not re.search(r'(?i)(structural|\bgrep\b|manual|mock)', result['tool'] + ' ' + result['command']),
            'preliminary analysis cannot close signoff')
    required = set()
    if kind != 'power':
        required.add(kind)
    else:
        if scope['power_intent']:
            required.update(power.evidence(root, scope, result, log, local))
        if scope['power_budget_mw'] is not None:
            required.add('power_measurement')
            measurement(root, result, scope['power_budget_mw'],
                        read(metadata(root, 4, 'domain-implementation.json')))
    require(result['checks'] == dict.fromkeys(required, 'PASS'), f'{kind} incomplete checks')
    expected = {key: {'test': row['test'], 'verdict': 'PASS'} for key, row in paths.items()}
    require(result['paths'] == expected, f'{kind} missing or failed path/test')
    report = root / REVIEW / f'{kind}-report.md'
    require(report_passes(report), f'{kind} report missing or not PASS')
    lines = list(evidence_lines(report.read_text(encoding='utf-8')))
    reviewers = {kind + '-reviewer'} if kind != 'power' else set()
    if kind == 'power':
        if scope['power_intent']:
            reviewers.add('power-verifier')
        if scope['power_budget_mw'] is not None:
            reviewers.add('power-analyzer')
    require({line[10:] for line in lines if line.startswith('Reviewer: ')} == reviewers,
            f'{kind} reviewer missing')
    require([line for line in lines if line.startswith('Results-SHA256:')] == [f'Results-SHA256: {digest(path)}'],
            f'{kind} review does not bind current results')
    signed = {'results': digest(path), 'review': digest(report)}
    if kind == 'power' and scope['power_intent']:
        signed.update(power_flow=scope['power_flow'], controller=scope['controller'])
    return signed


def validate(root, phase, only=None):
    inputs = {}
    scope, paths = contracts(root, phase, inputs)
    if only:
        require(only in paths, f'{only} outside declared scope')
    if phase >= 4 and paths:
        for name in ('rat_config.json', 'docs/02_ARCH/metadata/functional-groups.json'):
            if (root / name).exists():
                inputs[name] = digest(local(root, name))
    if phase >= 4 and scope['power_budget_mw'] is not None:
        impl = read(metadata(root, 4, 'domain-implementation.json'))
        limit = impl['min_coverage_pct']
        require(number(limit) and 0 < limit <= 100, 'set activity coverage threshold')
        for key in ('activity', 'library'):
            inputs[impl[key]] = digest(local(root, impl[key]))
    fingerprint = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    signed = {}
    if phase >= 5:
        for kind in KINDS:
            if only and kind != only:
                continue
            if kind in paths:
                signed[kind] = evidence(root, kind, paths[kind], scope, fingerprint)
            else:
                require(not (root / REVIEW / f'{kind}-report.md').exists()
                        and not metadata(root, 5, kind + '-results.json').exists(),
                        f'{kind} evidence contradicts scope')
        if phase >= 6:
            signoff = metadata(root, 6, 'domain-signoff.json')
            if signed or signoff.exists():
                require(read(local(root, signoff)) == signed, 'stale or incomplete domain signoff')
    return {'applicable': sorted(paths), 'inputs_sha256': fingerprint, 'signoff': signed}


def domain_check(root, phase, only=None):
    check = {'check': 'domain evidence' if not only else only + ' evidence'}
    try:
        return dict(check, passed=True, **validate(root, phase, only))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError, OverflowError) as exc:
        return dict(check, passed=False, reason=str(exc))
