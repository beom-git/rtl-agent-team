"""Separate verified RTL delivery from the site's physical implementation work."""
import json
from document_paths import metadata
from gates.domains import applicability, fields, local, read, require
from run_synthesis import inventory, validate as validate_synthesis
from verify_evidence import digest

STATUS = {'PASS', 'FAIL', 'NOT_APPLICABLE', 'NOT_RUN', 'DEFERRED'}
BASE = {'mapping', 'place_route', 'sta', 'ppa'}
CONDITIONAL = {'cdc_signoff': 'cdc', 'rdc_signoff': 'rdc', 'low_power_cells': 'power_intent'}
PHYSICAL = BASE | set(CONDITIONAL)
LOGICAL = {'functional', 'synthesis', 'cdc', 'rdc', 'power'}


def load(root, phase, name):
    return read(local(root, metadata(root, phase, name + '.json')))


def scope(root):
    spec = load(root, 1, 'domain-scope')
    logical = applicability(spec) | {'functional', 'synthesis'}
    declared = spec['required_physical']
    config = root / 'rat_config.json'
    mandated = read(local(root, config)).get('required_physical', []) if config.exists() else []
    for keys in [declared, mandated]:
        require(isinstance(keys, list) and len(keys) == len(set(keys)) and set(keys) <= PHYSICAL,
                'expected unique physical check IDs')
    require(set(mandated) <= set(declared), 'P1 omits a project-mandated physical check')
    required = set(declared)
    applicable = BASE | required | {key for key, flag in CONDITIONAL.items() if spec[flag]}
    return logical, applicable, required


def plan(root, applicable):
    rows = load(root, 2, 'physical-plan')
    require(isinstance(rows, dict) and set(rows) == applicable, 'physical plan differs from P1 scope')
    for key, row in rows.items():
        fields(row, 'owner tool acceptance reason')
        needs = row['site_inputs']
        require(isinstance(needs, list) and needs, f'{key}: identify missing site inputs')
        for value in [row[k] for k in ('owner', 'tool', 'acceptance', 'reason')] + needs:
            fields({'value': value}, 'value')
            require(value.strip().lower() not in {'none', 'pass', 'deferred', 'not_run', 'placeholder'}
                    and not any(c in value for c in '\n\r|'), f'{key}: invalid transfer field')
    return rows


def manifest(root):
    """Freeze the actual handoff, including constraints outside the synthesis file list."""
    _, applicable, _ = scope(root)
    plan(root, applicable)
    validate_synthesis(root, load(root, 4, 'synthesis'))
    inputs = inventory(root)
    for phase, name in [(1, 'domain-scope'), (2, 'physical-plan'), (2, 'functional-groups'),
                        (3, 'timing-checks'), (4, 'synthesis')]:
        p = metadata(root, phase, name + '.json')
        inputs[p.relative_to(root).as_posix()] = digest(local(root, p))
    impl = metadata(root, 4, 'domain-implementation.json')
    if impl.exists():
        implementation = read(local(root, impl))
        inputs[impl.relative_to(root).as_posix()] = digest(impl)
        files = [implementation[k] for k in ('constraints', 'upf') if k in implementation]
        for name in files + implementation.get('upf_fragments', []):
            inputs[name] = digest(local(root, name))
    for p in (root / 'syn').rglob('*.sdc'):
        inputs[p.relative_to(root).as_posix()] = digest(local(root, p))
    return json.dumps(inputs, sort_keys=True, indent=2) + '\n'


def statuses(root):
    logical, applicable, required = scope(root)
    tasks = plan(root, applicable)
    data = load(root, 5, 'release-status')
    require(isinstance(data, dict) and set(data) == LOGICAL | PHYSICAL,
            'release-status must enumerate every logical and physical check exactly once')
    for key, status in data.items():
        require(status in STATUS, f'{key}: invalid release status')
        if key not in logical | applicable:
            require(status == 'NOT_APPLICABLE', f'{key}: P1 excludes this check')
        elif key in logical:
            require(status == 'PASS', f'{key}: mandatory logical check is {status}')
        else:
            # No physical tool adapter ships with the portable RTL framework.
            # Neither a generic netlist nor a handwritten PASS is a site receipt.
            require(status != 'PASS', f'{key}: no qualified physical signoff adapter')
            require(key not in required, f'{key}: required physical evidence missing ({status})')
            require(status == 'DEFERRED', f'{key}: expected an explicit handoff, got {status}')
    return data, tasks


def release_check(root, phase):
    result = {'check': 'release scope', 'passed': False}
    try:
        logical, applicable, required = scope(root)
        result.update(required_physical=sorted(required), applicable_logical=sorted(logical))
        if phase >= 2:
            plan(root, applicable)
        if phase >= 4:
            path = metadata(root, 4, 'physical-inputs.json')
            require(local(root, path).read_text(encoding='utf8') == manifest(root),
                    'physical inputs changed, regenerate and review P4')
        if phase >= 5:
            data, _ = statuses(root)
            result.update(scope='RTL', statuses=data, deferred=sorted(applicable))
        result['passed'] = True
    except (OSError, TypeError, ValueError, KeyError, AttributeError, RuntimeError) as exc:
        result['reason'] = str(exc)
    return result


def matrix(root):
    """Display declared outcomes. The original phase and specialist gates still own PASS."""
    status, tasks = statuses(root)
    body = ('\n## RTL release scope\n\n'
            'Recorded decisions require the current Gate and original reports. '
            'Physical signoff is outside this RTL verdict.\n\n'
            '| Check | Status | Owner | Tool | Site inputs | Acceptance | Basis |\n'
            '|---|---|---|---|---|---|---|\n')
    for key in sorted(LOGICAL) + sorted(PHYSICAL):
        row = tasks.get(key)
        values = [key, status[key]]
        if row:
            values += [row['owner'], row['tool'], ', '.join(row['site_inputs']),
                       row['acceptance'], row['reason']]
        else:
            basis = 'P1 domain scope' if status[key] == 'NOT_APPLICABLE' else 'Mandatory RTL gate'
            values += ['—'] * 4 + [basis]
        body += '| ' + ' | '.join(values) + ' |\n'
    body += ('\n[Source inventory](../../04_RTL/metadata/physical-inputs.json) · '
             '[Scope](../../01_SPEC/metadata/domain-scope.json) · '
             '[Decisions](../../05_DV/metadata/release-status.json)\n')
    return body
