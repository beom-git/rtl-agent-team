"""Check P2 ownership, P3 contracts and the generic RTL release hierarchy."""
from collections import Counter, defaultdict
import json
import re

from document_paths import metadata
from verify_evidence import POINT_PLAN, source_paths

NAME = re.compile(r'[a-z][a-z0-9]*(?:_[a-z0-9]+)*')
KINDS = {'cell': 'cells', 'primitive': 'rams', 'ram': 'rams', 'module': 'modules'}
RAM_PORTS = re.compile(r'(?:[1-9][0-9]*rw?|[1-9][0-9]*w)+(?:_dc)?')


def require(value, message):
    if not value:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def fields(row, *keys):
    for key in keys:
        value = row.get(key)
        require(isinstance(value, str) and value.strip(), f"{row.get('name', 'design')}: missing {key}")


def identifier(name):
    require(isinstance(name, str) and NAME.fullmatch(name), f'invalid snake_case name {name!r}')
    return name


def names(rows, prefix):
    require(isinstance(rows, list), 'expected an array of named records')
    result = {}
    for row in rows:
        name = identifier(row['name'])
        require(name.startswith(prefix + '_') and name not in result, f'unscoped or duplicate name {name}')
        result[name] = row
    return result


def ownership(root):
    spec = load(metadata(root, 1, 'iron-requirements.json'))
    if isinstance(spec, dict):
        spec = spec.get('requirements', spec.get('iron_requirements'))
    for item in spec:
        fields(item, 'id')
    required = {item['id'] for item in spec}
    require(len(required) == len(spec), 'duplicate P1 requirement ID')
    arch = load(metadata(root, 2, 'functional-groups.json'))
    ip = identifier(arch['ip'])
    groups = names(arch['groups'], ip)
    require(groups and required, 'empty P1 requirements or P2 groups')
    owners = {}
    covered = set()
    for name, row in groups.items():
        fields(row, 'responsibility', 'interface')
        ids = row['requirements']
        require(isinstance(ids, list) and ids and set(ids) <= required, f'{name}: expected P1 IDs')
        covered.update(ids)
        require(isinstance(row['states'], list), f'{name}: states must be a list')
        for state in row['states']:
            identifier(state)
            require(state not in owners, f'{state}: multiple owners {owners.get(state)}, {name}')
            owners[state] = name
    require(covered == required, f'unallocated P1 requirements {sorted(required - covered)}')
    return ip, groups


def partition(root, ip, groups):
    plan = load(metadata(root, 3, 'module-plan.json'))
    modules = names(plan['modules'], ip)
    models = names(plan['models'], ip)
    require(groups.keys() <= modules.keys(), 'each group needs a same-named entry module')
    reserved = {ip + '_top_pkg', ip + '_top_wrapper'}
    require(not (modules.keys() & models.keys() or reserved & (modules.keys() | models.keys())),
            'duplicate RTL, package, wrapper or model name')
    for name, row in modules.items():
        require(not name.endswith('_ram') and not name.startswith(ip + '_ram_'),
                f'{name}: move memory bindings to models/rams')
        require(row['group'] in groups and (name not in groups or row['group'] == name),
                f'{name}: wrong P2 group')
        fields(row, 'rationale', 'interface', 'timing')
    points = {p['id']: p for p in load(root / POINT_PLAN)['points']} if models else {}
    for name, row in models.items():
        kind = row['kind']
        require(kind in KINDS, f'{name}: unknown technology resource')
        fields(row, 'interface', 'timing', 'reset')
        if kind == 'primitive':
            require(name.startswith(ip + '_ram_') and RAM_PORTS.fullmatch(name.removeprefix(ip + '_ram_')),
                    f'{name}: RAM primitive name')
            continue
        require(row['point'] in points and points[row['point']]['kind'] in ('assertion', 'scoreboard')
                and 'docs/03_uARCH/metadata/module-plan.json' in points[row['point']].get('inputs', []),
                f'{name}: expected contract assertion or scoreboard with module-plan.json in inputs')
        if kind == 'ram':
            require(RAM_PORTS.fullmatch(row['ports']), f'{name}: invalid port configuration')
            require(name.endswith('_ram') and name != ip + '_ram', f'{name}: use a purpose-specific _ram suffix')
            fields(row, 'clocks', 'mask', 'collision')
            for key in ('depth', 'width', 'latency'):
                require(type(row[key]) is int and row[key] >= (0 if key == 'latency' else 1),
                        f'{name}: invalid {key}')
            primitive = ip + '_ram_' + row['ports']
            require(models.get(primitive, {}).get('kind') == 'primitive', f'{name}: missing {primitive}')
        else:
            require(not name.endswith('_ram') and not name.startswith(ip + '_ram_'),
                    f'{name}: RAMs belong in models/rams')
    return modules, models


def point_sources(root):
    """Count a model check only in runs that compiled the resource it exercises."""
    path = metadata(root, 3, 'module-plan.json')
    required = defaultdict(set)
    if path.is_file():
        for row in load(path)['models']:
            if row['kind'] != 'primitive':
                source = root / 'models' / KINDS[row['kind']] / (row['name'] + '.sv')
                required[row['point']].add(source)
                if row['kind'] == 'ram':
                    ip = load(metadata(root, 2, 'functional-groups.json'))['ip']
                    required[row['point']].add(source.with_name(f"{ip}_ram_{row['ports']}.sv"))
    return required


def check_list(root, path, expected):
    details = {}
    source_paths(root, [], path, details)
    actual = [p.relative_to(root).as_posix() for p in details['sources']]
    require(set(actual) == expected, f'{path}: missing or unexpected {sorted(set(actual) ^ expected)}')
    counts = Counter(details['filelist_args'])
    for src in details['sources']:
        require(counts[str(src)] == 1, f'{path}: duplicate source {src}')
    return actual, {p.relative_to(root).as_posix() for p in details['filelists']}


# Scan the project's one-unit-per-file, named-instance style. Elaboration and
# behavioral equivalence still require the actual compiler and testbench.
IGNORE = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"', re.S)
INSTANCE = re.compile(r'\b(\w+)\s+(?:#\s*\([^;]*?\)\s*)?(u_\w+)\s*(?:\[[^;]*?\]\s*)?\(')


def implementation(root, ip, groups, modules, models):
    top, pkg = ip + '_top_wrapper', ip + '_top_pkg'
    files = {top: f'rtl/{top}.sv', pkg: f'rtl/{pkg}.sv'}
    files.update({n: f"rtl/{r['group']}/{n}.sv" for n, r in modules.items()})
    files.update({n: f"models/{KINDS[r['kind']]}/{n}.sv" for n, r in models.items()})
    sources = {p.relative_to(root).as_posix() for base in ('rtl', 'models')
               for p in (root / base).rglob('*') if p.suffix in ('.v', '.sv')}
    require(sources == set(files.values()), f'RTL/model layout mismatch {sorted(sources ^ set(files.values()))}')
    order, lists = check_list(root, 'rtl/filelist_top.f', sources)
    require(order[0] == files[pkg] and order[-1] == files[top], 'compile package first and wrapper last')
    for group in groups:
        path = f'rtl/filelist_{group}.f'
        require(path in lists, f'top filelist must include {path}')
        check_list(root, path, {files[n] for n, r in modules.items() if r['group'] == group})
    if models:
        path = 'models/filelist_models.f'
        require(path in lists, f'top filelist must include {path}')
        check_list(root, path, {files[n] for n in models})

    positions = {path: i for i, path in enumerate(order)}
    children = {}
    for name, path in files.items():
        text = IGNORE.sub(' ', (root / path).read_text(encoding='utf-8'))
        units = re.findall(r'\b(module|package)\s+(?:automatic\s+)?(\w+)', text)
        require(units == [('package' if name == pkg else 'module', name)], f'{path}: declaration mismatch')
        require(not re.search(r'\b(?:DW_|SRAM_|RAMB\d|BUFG|XPM_|xpm_)\w*|'
                              r'`(?:ifdef|ifndef|elsif)\s+(?:ASIC|FPGA|RAT_MEM_)\w*', text),
                f'{path}: vendor binding in generic release')
        if name == top:
            require(not re.search(r'\b(?:always_ff|always_latch|always|initial)\b', text),
                    f'{name}: keep state in functional groups')
        kids = {child for child, _ in INSTANCE.findall(text)}
        children[name] = kids
        for child in kids:
            require(child in modules or child in models, f'{name}: undeclared instance type {child}')
            require(positions[files[child]] < positions[path], f'{name}: compile {child} first')
            if child in modules:
                require((name == top and child in groups) or
                        (name in modules and modules[name]['group'] == modules[child]['group']),
                        f'{name}: crossed group boundary to {child}')
            if models.get(child, {}).get('kind') == 'primitive':
                require(models.get(name, {}).get('kind') == 'ram', f'{name}: bypassed unique RAM wrapper')
        if models.get(name, {}).get('kind') == 'ram':
            row = models[name]
            primitive = ip + '_ram_' + row['ports']
            require(not re.search(rf'\bmodule\s+{name}\s*#', text), f'{name}: fixed RAM wrapper required')
            require(primitive in kids, f'{name}: instantiate {primitive}')
            for key in ('width', 'depth'):
                require(re.search(rf'\.{key.upper()}\s*\(\s*{row[key]}\s*\)', text),
                        f'{name}: bind literal {key.upper()}={row[key]} from P3')
    require(groups.keys() <= children[top], f'{top}: connect all group entries')
    reached, pending = set(), [top]
    while pending:
        current = pending.pop()
        if current not in reached:
            reached.add(current)
            pending.extend(children[current])
    unused = (modules.keys() | models.keys()) - reached
    require(not unused, f'unreachable RTL or unused model {sorted(unused)}')


def structure_check(root, phase, point_results=()):
    label = ('implementation constraints', 'functional ownership', 'module and model contracts',
             'RTL and model hierarchy', 'verified model contracts', 'release hierarchy')[phase - 1]
    try:
        if phase == 1:
            fields(load(metadata(root, 1, 'judgment.json')), 'implementation_constraints')
        if phase >= 2:
            ip, groups = ownership(root)
        if phase >= 3:
            modules, models = partition(root, ip, groups)
        if phase >= 4:
            implementation(root, ip, groups, modules, models)
        if phase >= 5 and models:
            passed = {r['check'] for r in point_results if r['passed']}
            for name, row in models.items():
                if row['kind'] != 'primitive':
                    require('simulation point ' + row['point'] in passed, f'{name}: unverified contract')
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError, RuntimeError) as exc:
        return {'check': label, 'passed': False, 'reason': str(exc)}
    return {'check': label, 'passed': True, 'reason': ''}
