"""Offline negative controls on real artifact responses. Never modify the source."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import artifacts
from artifacts import ev
from gates.records import unique


def mutations(key, value):
    """Replace one field at a time, keeping the rest of the response intact."""
    yield 'authority', 'wrong grant', 'R' if value['authority'] != 'R' else 'E'
    yield 'input', 'foreign evidence', 'Unrelated input from another assignment'
    yield 'recipient', 'unknown recipient', 'unknown-recipient'
    yield 'basis', 'empty reason', 'No justification is available.'
    yield 'limit', 'empty limitation', 'No limitations.'
    if key not in artifacts.role_oracles.FORMATS:
        yield 'artifact', 'anchors only', ' / '.join(artifacts.TASKS[key]['anchors']) + ' / ------'
    bad = {
        'A15': [('wrap', dict(logic='return (uint8_t)(a+b);')), ('sum', dict(outputs=[4, 7]))],
        'A20': [('stall', dict(predicate='VALID || READY'))],
        'A83': [('random tie', dict(tie_break='Choose randomly.')), ('reads', dict(raw_reads=1119))],
        'A97': [('signoff', dict(physical_signoff=True))],
    }
    for name, changes in bad.get(key, []):
        yield 'artifact', name, dict(value['artifact'], **changes)
    snippets = {
        'A25': 'always_ff @(posedge clk) begin if (rst_n) q <= 0; else if (en) q <= d; end',
        'A29': ('AC7 address 3. Expected read: 12. Expected final state: 9. Read response: PENDING. '
                'Final state: PENDING. Comparisons: 0. Verdict: INCOMPLETE.'),
        'A56': ('assert property (@(posedge clk) valid && !ready |=> valid || $stable(data)); '
                'cover property (@(posedge clk) valid && !ready);'),
        'A60': 'await ReadOnly()\nawait RisingEdge(clk)',
        'A67': 'create_clock -name clk -period 18.000 [get_ports clk]\n# HOLD false path',
        'A77': ('--- a/rtl/top_pkg.sv\n+++ b/rtl/top_pkg.sv\n@@ -1 +1 @@\n-assign y = a & a;\n'
                '+assign y = a;\nVerification obligation: check equivalence.'),
        'A93': ('PD_SW.valid -> PD_AON clamp 1. Live owner PD_AON controller on VDD_AON. '
                'Shutdown: block new requests, wait for 0 outstanding, assert isolation, switch-off. '
                'Wake: switch-on, wait for power_good = 1, release reset, initialize, release isolation.'),
        'A96': ('PD_SW.valid -> PD_AON; control PD_AON.iso_en active high; clamp 1; '
                'isolation supply PD_AON. Voltage unspecified at 0 ns.'),
    }
    if key in snippets:
        yield 'artifact', 'incorrect snippet', snippets[key]


def controls(row, record, *, archived=False):
    key = row['id']
    if (record['agent'] != row['agent'] or record['id'] != key
            or record['status'] != 'PASS'
            or record['prompt_sha256'] != hashlib.sha256(record['input'].encode()).hexdigest()
            or (not archived and record['input'] != artifacts.prompt(row))):
        raise ValueError(f'{key}: changed task or invalid source')
    if not all(artifacts.grade(row, record['response']).values()):
        raise ValueError(f'{key}: positive control failed')
    original = json.loads(record['response'], object_pairs_hook=unique)
    for field, name, replacement in mutations(key, original):
        changed = dict(original, **{field: replacement})
        if original == changed:
            raise ValueError(f'{key}: unchanged control {name}')
        checks = artifacts.grade(row, json.dumps(changed))
        expected = 'semantics' if field == 'artifact' and name != 'anchors only' else field
        yield name, not checks[expected]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sources', nargs='+', type=Path, help='artifact directories in trial order')
    parser.add_argument('--archived', action='store_true',
                        help='test current checks on prior prompts, separately from a current trial')
    args = parser.parse_args()
    totals = Counter()
    failed = False
    rows = {r['id']: r for r, _, _ in ev.cases()}
    for key, row in rows.items():
        for folder in args.sources:
            path = folder / (key + '.json')
            if not path.exists():
                continue
            record = json.loads(path.read_text(encoding='utf8'), object_pairs_hook=unique)
            if record['status'] != 'PASS':
                continue
            for name, caught in controls(row, record, archived=args.archived):
                totals[name] += 1
                if not caught:
                    print('MISSED', path, name)
                    failed = True
            break
        else:
            print('MISSING positive control', key)
            failed = True
    print(json.dumps(dict(archived=args.archived, counts=totals, total=sum(totals.values()))))
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
