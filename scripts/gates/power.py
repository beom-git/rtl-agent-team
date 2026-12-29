"""Power ownership and logical observations. Never execute project Tcl."""
import re

from gates.design_structure import IGNORE, INSTANCE
from verify_evidence import digest


FLOWS = {
    'behavioral': {'intent_review', 'behavioral_transitions'},
    'native_upf': {'static_lp', 'upf_transitions'},
    'mapped': {'static_lp', 'upf_transitions', 'cell_mapping', 'supply_connectivity'},
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def scope_check(scope):
    if scope['power_intent']:
        check(scope['power_flow'] in FLOWS, 'choose the required power verification flow')
        check(scope['controller'] in ('external', 'local', 'ppu_pcsm'), 'unknown power controller')


def control_check(scope, control, fields):
    fields(control, 'policy_owner sequence')
    check(scope['controller'] == control['controller'], 'power controller changed after SPEC')
    check(control['control_supply'] in scope['supplies'], 'unknown controller supply')
    if control['controller'] == 'ppu_pcsm':
        fields(control, 'pcsm_owner quiescence switch_feedback retention')
        check(control['policy_owner'] != control['pcsm_owner'], 'separate policy and switch sequencing')
        check(control['device_channel'] in ('Q', 'P') and control['pcsm_channel'] == 'P',
              'device Q/P and PCSM P channels are distinct')
        check(control['control_supply'] != control['switched_supply']
              and control['switched_supply'] in scope['supplies'], 'PCSM needs a live supply')


def path_check(row, fields):
    mode = row['implementation']
    check(mode in ('UPF_INSERTED', 'RTL_INSTANTIATED', 'NONE'), 'invalid power implementation')
    if mode != 'UPF_INSERTED':
        fields(row, 'rationale')
        check('strategy' not in row, 'duplicate UPF insertion or inconsistent exception')
        return
    fields(row, 'strategy location')
    check(row['location'] in ('parent', 'self', 'fanout'), 'invalid insertion location')
    kind = row.get('strategy_type', 'isolation')
    check(kind in ('isolation', 'level_shifter'), 'unsupported crossing strategy type')
    if kind == 'isolation':
        fields(row, 'control supply')
        check(row['sense'] in ('high', 'low') and type(row['clamp']) is int and row['clamp'] in (0, 1),
              'expected explicit isolation sense and binary clamp')


def upf_commands(text):
    # Static cross-check of literal strategy declarations in the delivered UPF.
    # No Tcl substitution, command execution or interpretation of supply semantics.
    return [re.findall(r'\{[^{}]*\}|\S+', line) for line in re.sub(r'\\\r?\n', ' ', text).splitlines()
            if line.strip() and not line.lstrip().startswith('#')]


def option(words, flag):
    check(words.count(flag) == 1 and words.index(flag) + 1 < len(words), f'missing/ambiguous {flag}')
    return words[words.index(flag) + 1].strip('{}')


def named_net(source, endpoint):
    instance, pin = endpoint.rsplit('.', 1)
    matches = [m for m in INSTANCE.finditer(source) if m[2] == instance]
    check(len(matches) == 1, f'missing/ambiguous endpoint {endpoint}')
    body = source[matches[0].end():].split(';', 1)[0]
    nets = re.findall(r'(?:^|,)\s*\.' + re.escape(pin) + r'\s*\(\s*([\w$]+)\s*\)', body)
    check(len(nets) == 1, f'expected one named scalar or bus connection at {endpoint}')
    return nets[0]


def covers(words, endpoint):
    names = {endpoint.replace('.', '/'), endpoint.rsplit('.', 1)[0]}
    for key in ('-elements', '-exclude_elements'):
        if key in words:
            members = option(words, key).split()
            check(members and all(re.fullmatch(r'[\w$/]+', m) for m in members),
                  f'expected literal {key} list')
            if bool(names.intersection(members)) == (key == '-exclude_elements'):
                return False
    return True


def strategies(row, commands):
    """Resolve direct local ports in the documented literal UPF subset."""
    found = []
    for side, key, target in [('outputs', 'from', 'source'), ('inputs', 'to', 'destination')]:
        domain, endpoint = row[key], row[target]
        domains = [w for w in commands if w[:2] == ['create_power_domain', domain]]
        check(len(domains) == 1 and covers(domains[0], endpoint), f'check {endpoint} in {domain}')
        for words in commands:
            if words[0] not in ('set_isolation', 'set_level_shifter'):
                continue
            if option(words, '-domain') != domain or not covers(words, endpoint):
                continue
            direction = option(words, '-applies_to')
            check(direction in ('inputs', 'outputs'), 'ambiguous strategy direction')
            if direction == side and '-no_isolation' not in words and '-no_shift' not in words:
                found.append(words)
    return found


def binding(row, item, source, commands, connected):
    text = IGNORE.sub(' ', source)
    mode = row['implementation']
    keys = {'file', 'source', 'destination'}
    if mode == 'RTL_INSTANTIATED':
        keys.update(('instance', 'input_pin', 'output_pin'))
    check(set(item) == keys, 'power binding must match insertion owner')
    nets = []
    for key in ('source', 'destination'):
        endpoint = item[key]
        check(endpoint == row[key] and connected(source, *endpoint.rsplit('.', 1)),
              f'unresolved power {key} {endpoint}')
        nets.append(named_net(text, endpoint))
    applicable = strategies(row, commands)
    if mode != 'UPF_INSERTED':
        check(not applicable, 'unexpected UPF insertion on exempt or pre-instantiated path')
    if mode == 'RTL_INSTANTIATED':
        pins = [item['instance'] + '.' + item[k] for k in ('input_pin', 'output_pin')]
        check(nets[0] != nets[1] and [named_net(text, p) for p in pins] == nets, 'RTL cell disconnected')
        return
    check(nets[0] == nets[1], 'power path is not direct, check duplicate insertion')
    if mode == 'NONE':
        return
    kind = row.get('strategy_type', 'isolation')
    candidates = [w for w in applicable if w[0] == 'set_' + kind]
    check(len(candidates) == 1 and candidates[0][1] == row['strategy'],
          'missing, mismatched or duplicate UPF strategy')
    words = candidates[0]
    check(option(words, '-location') == row['location'], 'incorrect UPF insertion location')
    extras = [w for w in applicable if w != words]
    if kind == 'isolation' and 'level_shifter_strategy' in row:
        check(len(extras) == 1 and extras[0][:2] == ['set_level_shifter', row['level_shifter_strategy']]
              and option(extras[0], '-location') == row['level_shifter_location'],
              'incorrect companion level shifter')
    else:
        check(not extras, 'undeclared strategy applies to power path')
    if kind == 'isolation':
        check(option(words, '-isolation_supply') == row['supply'], 'wrong isolation supply')
        check(option(words, '-clamp_value') == str(row['clamp'])
              and option(words, '-isolation_signal') == row['control']
              and option(words, '-isolation_sense') == row['sense'], 'UPF isolation policy mismatch')
        check(re.search(r'(?<![\w$])' + re.escape(row['control']) + r'(?![\w$])', text),
              'unresolved isolation control')


def pcsm_trace(lines):
    """Validate sampled ON/OFF P-Channel transitions, including delayed switch feedback."""
    previous = '00'
    target = None
    completed = 0
    last_time = -1
    for line in lines:
        if not line.startswith('RAT_PCSM '):
            continue
        _, tick, state, req, accept, idle, isolated, good = line.split()
        check(int(tick) > last_time and all(b in ('0', '1') for b in (req, accept, idle, isolated, good)),
              'invalid PCSM sample')
        last_time = int(tick)
        current = req + accept
        check(current in (previous, {'00': '10', '10': '11', '11': '01', '01': '00'}[previous]),
              'PCSM request/accept order')
        if previous == '00' and current == '10':
            check(state == ('0008' if completed % 2 else '0000'), 'expected OFF then ON')
            target = state
        if target is not None:
            check(state == target, 'PCSM state changed during handshake')
            check(idle == isolated == '1', 'device must be quiescent and isolated during switch')
            if current != '10':
                check(good == ('1' if state == '0008' else '0'), 'PCSM completed before feedback')
            if current == '00':
                completed += 1
                target = None
        if good == '0':
            check(idle == isolated == '1', 'live device while supply unavailable')
        previous = current
    check(previous == '00' and completed >= 2 and completed % 2 == 0, 'missing complete OFF and ON handshakes')


def evidence(root, scope, result, log, local):
    flow = scope['power_flow']
    check(result['power_flow'] == flow, 'power evidence scope mismatch')
    files = result['test_inputs']
    check(isinstance(files, dict) and files, 'missing power test inputs')
    for name, sha in files.items():
        check(digest(local(root, name)) == sha, f'stale power test input {name}')
    if flow != 'behavioral':
        keys = ['static_lp', 'native_sim'] + (['mapping', 'pg'] if flow == 'mapped' else [])
        check(len({result['reports'][k] for k in keys}) == len(keys), 'provide distinct tool reports')
        for key in keys:
            report = result['reports'][key]
            check(report in files and report.endswith(('.log', '.rpt')), f'missing {key} tool report')
    checks = FLOWS[flow].copy()
    if scope['controller'] == 'ppu_pcsm':
        checks.update(('device_quiescence', 'pcsm_handshake', 'wake_service'))
        pcsm_trace(log.read_text(encoding='utf-8').splitlines())
    return checks
