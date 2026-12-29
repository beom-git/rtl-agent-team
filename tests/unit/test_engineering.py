import hashlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from gates.engineering import adverse, allocation, disposition, interfaces, timing, trace
from gates.findings import distinct_decisions
from tests.structure_fixture import architecture, put


def test_bulk_pass():
    checks = {key: dict(verdict='PASS', basis=key + ' — Everything OK.') for key in ['rtl', 'timing']}
    with pytest.raises(ValueError):
        distinct_decisions(checks)
    checks['timing']['basis'] = 'Response observed after two edges'
    distinct_decisions(checks)


def test_criterion_substrings_do_not_mask_identical_approvals():
    with pytest.raises(ValueError, match='distinct observation'):
        distinct_decisions({key: dict(verdict='PASS', basis='all checks satisfied')
                            for key in ('a', 'b')})


def test_literal_clause_and_primary_owner(tmp_path):
    architecture(tmp_path)
    p = 'docs/01_SPEC/metadata/iron-requirements.json'
    req = dict(id='REQ-F-001', trigger='overflow', source='specs/user.md', clause='saturate',
               acceptance_criteria=[dict(ac_id='AC1', expected_result='return 255')])
    put(tmp_path, p, [req])
    put(tmp_path, 'specs/user.md', 'Do saturate')
    trace(tmp_path, 1)
    allocation(tmp_path)
    put(tmp_path, 'specs/user.md', 'Wrap instead')
    with pytest.raises(ValueError):
        trace(tmp_path, 1)
    group = dict(states=[], interface='x', requirements=['REQ-F-001'], responsibility='limit')
    put(tmp_path, 'docs/02_ARCH/metadata/functional-groups.json', dict(ip='clip', groups=[
        dict(group, name='clip_a'), dict(group, name='clip_b')]))
    with pytest.raises(ValueError, match='primary'):
        allocation(tmp_path)


def test_timing_needs_discriminating_oracle(tmp_path):
    data = dict(unit='ticks', derivation='two active edges', oracle='docs/03_uARCH/timing/reference.txt',
                model='bfm/m.cpp', log='results/bfm.log')
    def setup(log):
        for key, content in [('oracle', 'slow 2'), ('model', 'model'), ('log', log)]:
            put(tmp_path, data[key], content)
        data['sha256'] = {data[k]: hashlib.sha256((tmp_path / data[k]).read_bytes()).hexdigest()
                          for k in ['model', 'oracle', 'log']}
        put(tmp_path, 'docs/03_uARCH/metadata/timing-checks.json', data)
    setup('RAT_TIMING slow 2\nRAT_TIMING_FAULT slow 99')
    timing(tmp_path)
    for bad in ['RAT_TIMING slow 2', 'RAT_TIMING slow 99\nRAT_TIMING_FAULT slow 99']:
        setup(bad)
        with pytest.raises(ValueError):
            timing(tmp_path)


def test_interface_mismatch(tmp_path):
    put(tmp_path, 'docs/03_uARCH/metadata/module-plan.json', dict(modules=[
        dict(name='x', group='x', ports={'i_a': 'input logic'}, priority='reset first',
             reset='active low', latency='one edge')]))
    put(tmp_path, 'docs/03_uARCH/modules/x.md', 'i_a sampled on clock')
    for direction in ['input', 'output']:
        put(tmp_path, 'rtl/x/x.sv', f'module x({direction} logic i_a); endmodule')
        if direction == 'input':
            interfaces(tmp_path, 4)
        else:
            with pytest.raises(ValueError):
                interfaces(tmp_path, 4)


def test_reject_missing_negative_and_unresolved_review(tmp_path):
    put(tmp_path, 'docs/05_DV/metadata/adverse-tests.json', [])
    with pytest.raises(ValueError):
        adverse(tmp_path)
    put(tmp_path, 'docs/06_REVIEW/metadata/consistency.json',
        dict(cc1=dict(basis='code'), cc2=dict(basis='timing'), findings=[
             dict(id='F1', owner='dv', impact='miss', reason='busy', status='open')]))
    with pytest.raises(ValueError):
        disposition(tmp_path)


def table(*rows):
    return '| ID | Data | Source | Limit | Effect |\n|---|---|---|---|---|\n' + ''.join(
        '| ' + row + ' |\n' for row in rows)


def test_reader_decisions_and_timing(tmp_path):
    from gates.engineering import publication
    architecture(tmp_path)
    row = 'REQ-F-001 | Saturate | Wrap | Overflow | Extra logic'
    publication(tmp_path, 2, {'2': table(row)}, [])
    for bad in [row.replace('001', '002'), row.replace('Wrap', 'Saturate'),
                row.replace('Wrap', 'TBD'), row.replace('Extra logic', '')]:
        with pytest.raises(ValueError):
            publication(tmp_path, 2, {'2': table(bad)}, [])
    put(tmp_path, 'docs/03_uARCH/metadata/timing-checks.json', dict(oracle='vectors', unit='ns'))
    put(tmp_path, 'vectors', 'edge 7\n')
    row = 'edge | 7 | ns | Launch request | Capture ACK'
    publication(tmp_path, 3, {'3': table(row)}, [])
    for bad in [row.replace('7', '8'), row.replace('ns', 'cycles'), row.replace('edge', 'other')]:
        with pytest.raises(ValueError, match='timing'):
            publication(tmp_path, 3, {'3': table(bad)}, [])


def test_reader_synthesis_is_per_module(tmp_path):
    from gates.engineering import publication
    from tests.structure_fixture import partition
    partition(tmp_path)
    put(tmp_path, 'docs/04_RTL/metadata/synthesis.json', dict(clip_limit=dict(method='yosys', log='stat')))
    put(tmp_path, 'stat', '=== clip_limit ===\nNumber of cells: 91\n7. Printing statistics.\n'
        '=== clip_limit ===\nNumber of cells: 4\n=== other ===\nNumber of cells: 9\n'
        '=== design hierarchy ===\nNumber of cells: 13\n')
    row = 'clip_limit | i_x | Clamp | 4 | No memory'
    publication(tmp_path, 4, {'2': table(row)}, [])
    for bad in [row.replace('i_x', 'i_y'), row.replace('clip_limit', 'other'),
                *(row.replace('4', v) for v in ('91', '9', '13', 'unreported'))]:
        with pytest.raises(ValueError):
            publication(tmp_path, 4, {'2': table(bad)}, [])


@pytest.mark.parametrize('phase,chapter', [(5, '1'), (6, '4')])
def test_reader_uses_measured_totals(tmp_path, phase, chapter):
    from gates.engineering import publication
    obs = [('AC', 'read', 'a', 4), ('AC', 'read', 'b', 5), ('AC2', 'write', 'a', 2)]
    row = 'read | 9 | Request | Return old | Wrong word'
    other = 'write | 2 | Store | Commit | Lost update'
    publication(tmp_path, phase, {chapter: table(row, other)}, obs)
    for bad in [table(row, row), table(row.replace('9', '4'), other),
                table(row.replace('read', 'unknown'), other), 'unmeasured']:
        with pytest.raises(ValueError):
            publication(tmp_path, phase, {chapter: bad}, obs)
    if phase == 6:
        publication(tmp_path, phase, {chapter: table(row)}, obs)
    else:
        with pytest.raises(ValueError):
            publication(tmp_path, phase, {chapter: table(row)}, obs)
