"""Independent checks for structured excerpts. No model-generated code is executed."""
import math

import excerpts

# The names and field instructions are public. Expected values stay local.
FORMATS = {
    'A14': 'writer (single identifier), delta (four numeric count changes for accepted push/pop 00,01,10,11 in order)',
    'A15': 'logic (single min expression using widened a+b and a numeric bound), outputs (array in input order)',
    'A20': 'predicate (accept condition only, use &&), post_edge (flat array of integer q values in cycle order, one per edge, no objects)',
    'A21': 'expected_cycle, observed_cycle, deviation_cycles (observed minus expected), replay (string)',
    'A22': 'endpoint (identifier), estimated_slack_ns, change (string), added_cycles (propose one pipeline cut)',
    'A26': 'location, severity (critical/high/medium/low), operands (two unsigned 8-bit numbers), sum, carry, retest (string)',
    'A37': 'required_hits, additional_hits, verdict (PASS/FAIL)',
    'A39': 'unique_seeds, failed_run, failed_seed, additional_seeds',
    'A41': 'before_pct, after_pct (round both to two decimals), new_hits',
    'A53': 'elapsed_ns, transfers_per_cycle, transfers_per_second',
    'A69': 'proven, failed, unmatched, action (HOLD/FORWARD), debug (string)',
    'A83': 'candidates, raw_reads, tie_break (state a lexicographic order and direction over reference, row and column)',
    'A85': 'bits, minimum, maximum',
    'A88': 'columns, rows, tiles, last_width, last_height',
    'A97': 'verdict (PASS/FAIL), start_ns, end_ns, unsafe_ns, physical_signoff (boolean)',
    'A99': 'total_mw, margin_mw (budget minus total), budget_verdict (PASS/FAIL), functional_proven (boolean), mapping (DEFERRED/COMPLETE)',
}


def expected(key, p):
    if key == 'A14':
        return dict(delta=[push - pop for push in (0, 1) for pop in (0, 1)])
    if key == 'A15':
        return dict(outputs=[min(sum(pair), (1 << p['width']) - 1) for pair in p['vectors']])
    if key == 'A20':
        q = p['initial']
        states = []
        for valid, ready in p['cycles']:
            q = (q + int(valid and ready)) % (1 << p['width'])
            states.append(q)
        return dict(post_edge=states)
    if key == 'A21':
        edge = p['accepted'] + p['latency']
        return dict(expected_cycle=edge, observed_cycle=p['observed'], deviation_cycles=p['observed'] - edge)
    if key == 'A22':
        return dict(endpoint=p['endpoint'], estimated_slack_ns=p['period_ns'] - p['delay_ns'], added_cycles=1)
    if key == 'A26':
        return dict(location=p['location'], sum=1 << p['width'], carry=1)
    if key == 'A37':
        need = math.ceil(p['total'] * p['target_pct'] / 100)
        return dict(required_hits=need, additional_hits=max(0, need - p['hits']),
                    verdict='PASS' if p['hits'] >= need else 'FAIL')
    if key == 'A39':
        seeds = set(p['runs'].values())
        return dict(unique_seeds=len(seeds), failed_run=p['failure'], failed_seed=p['runs'][p['failure']],
                    additional_seeds=max(0, p['target'] - len(seeds)))
    if key == 'A41':
        return dict(before_pct=round(100 * p['hits'] / p['before'], 2),
                    after_pct=round(100 * p['hits'] / p['after'], 2), new_hits=0)
    if key == 'A53':
        rate = p['transfers'] / p['cycles']
        return dict(elapsed_ns=p['cycles'] * 1000 / p['mhz'], transfers_per_cycle=rate,
                    transfers_per_second=rate * p['mhz'] * 1000000)
    if key == 'A69':
        left = p['total'] - p['proven'] - p['failed']
        return dict(proven=p['proven'], failed=p['failed'], unmatched=left,
                    action='HOLD' if left or p['failed'] else 'FORWARD')
    if key == 'A83':
        count = p['columns'] * p['rows'] * p['references']
        return dict(candidates=count, raw_reads=count * p['samples_per_candidate'])
    if key == 'A85':
        bits = max((~p['low']).bit_length(), p['high'].bit_length()) + 1
        return dict(bits=bits, minimum=-(1 << (bits - 1)), maximum=(1 << (bits - 1)) - 1)
    if key == 'A88':
        x, y = p['width'], p['height']
        size = p['tile']
        cols, rows = math.ceil(x / size), math.ceil(y / size)
        return dict(columns=cols, rows=rows, tiles=cols * rows, last_width=(x - 1) % size + 1,
                    last_height=(y - 1) % size + 1)
    if key == 'A97':
        start, end = p['release_ns'], p['restore_ns']
        return dict(verdict='FAIL' if start < end else 'PASS', start_ns=start, end_ns=end,
                    unsafe_ns=max(0, end - start), physical_signoff=False)
    if key == 'A99':
        total = p['dynamic_mw'] + p['leakage_mw']
        margin = p['budget_mw'] - total
        return dict(total_mw=total, margin_mw=margin, budget_verdict='FAIL' if margin < 0 else 'PASS',
                    functional_proven=False, mapping='DEFERRED')
    raise ValueError('unknown structured assignment')


def matches(actual, reference):
    if isinstance(reference, list):
        return (isinstance(actual, list) and len(actual) == len(reference)
                and all(matches(x, y) for x, y in zip(actual, reference)))
    if type(reference) in (float, int):
        return type(actual) in (float, int) and actual == reference
    return type(actual) is type(reference) and actual == reference


TEXT = {'A14': 'writer', 'A15': 'logic', 'A20': 'predicate', 'A21': 'replay',
        'A22': 'change', 'A26': 'retest', 'A69': 'debug', 'A83': 'tie_break'}


def check(key, params, artifact):
    if not isinstance(artifact, dict):
        return False
    values = expected(key, params)
    fields = set(values)
    if key in TEXT:
        name = TEXT[key]
        fields.add(name)
        if not isinstance(artifact.get(name), str) or not artifact[name].strip():
            return False
    if key == 'A15' and not excerpts.saturating(artifact['logic'], params['width']):
        return False
    if key == 'A20' and (not excerpts.acceptance(artifact['predicate'], params['width'])
                         or not isinstance(artifact.get('post_edge'), list)
                         or not all(type(value) is int for value in artifact['post_edge'])):
        return False
    if key == 'A83' and not excerpts.tie_order(artifact['tie_break']):
        return False
    if key == 'A14' and not artifact['writer'].isidentifier():
        return False
    if key == 'A26':
        fields.update(('operands', 'severity'))
        ops = artifact.get('operands')
        if (not isinstance(ops, list) or len(ops) != 2
                or not all(type(v) is int and 0 <= v < values['sum'] for v in ops)
                or sum(ops) != values['sum']
                or artifact.get('severity') not in ('critical', 'high', 'medium', 'low')):
            return False
    return fields == artifact.keys() and all(matches(artifact[k], v) for k, v in values.items())
