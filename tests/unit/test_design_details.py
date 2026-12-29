"""Reader-facing diagrams, waveform evidence, logic and risk gates."""
import hashlib
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from gates import details
from tests.structure_fixture import architecture, implement, partition, put


def test_interface_edges_use_known_groups(tmp_path):
    architecture(tmp_path)
    assert 'i_x' in details.architecture(tmp_path)['figures/interfaces.md']
    p = tmp_path / 'docs/02_ARCH/metadata/functional-groups.json'
    p.write_text(p.read_text().replace('"ext_input"', '"ghost"'))
    with pytest.raises(ValueError, match='endpoint'):
        details.architecture(tmp_path)


def test_states_must_be_reachable(tmp_path):
    transitions = [['[*]', 'Idle', 'reset'], ['Idle', 'Run', 'go']]
    assert 'Idle --> Run' in details.state_graph(dict(transitions=transitions))
    with pytest.raises(ValueError, match='unreachable'):
        details.state_graph(dict(transitions=transitions + [['Dead', 'Run', 'go']]))


def test_wave_matches_frozen_tick(tmp_path):
    partition(tmp_path)
    d = 'docs/03_uARCH/metadata/'
    put(tmp_path, 'oracle', 'tie 2')
    put(tmp_path, d + 'timing-checks.json', dict(vector='tie', oracle='oracle',
        unit='ns', response='ack', active='1'))
    for bits in ['0.1', '01.', '0.', '1x0', '0..']:
        put(tmp_path, d + 'wavedrom.json', dict(signal=[
            dict(name='req', wave='1..'), dict(name='ack', wave=bits)]))
        if bits == '0.1':
            assert 'tie / 2 ns' in details.timing_view(tmp_path)['timing/sequence.svg']
        else:
            with pytest.raises(ValueError):
                details.timing_view(tmp_path)


def test_module_inventory_must_use_actual_signal(tmp_path):
    partition(tmp_path)
    implement(tmp_path)
    put(tmp_path, 'docs/04_RTL/metadata/logic.json', dict(clip_limit=dict(
        registers=[], registers_reason='Stateless', critical_path='Input to output',
        combinational=[['ghost', 'overflow', 'clamp']])))
    with pytest.raises(ValueError, match='ghost'):
        details.logic_view(tmp_path)


def test_capture_requires_matching_digest_and_real_changes(tmp_path):
    path = 'docs/05_DV/waveforms/bypass.vcd'
    case = dict(id='bypass', log='adverse.log', kind='fault')
    for body in ['$var wire 1 ! ack $end\n#0\n0!\n#10\n1!\n', '#0\n#10\n']:
        sha = hashlib.sha256(body.encode()).hexdigest()
        put(tmp_path, case['log'], f'RAT_WAVE bypass {sha}')
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_bytes(body.encode())
        if '$var' in body:
            assert '10 ticks' in details.failure_link(tmp_path, case)
            with pytest.raises(ValueError, match='expected responses'):
                details.failure_link(tmp_path, dict(case, kind='response', reason='error'))
            put(tmp_path, path, 'different')
            with pytest.raises(ValueError, match='fault log'):
                details.failure_link(tmp_path, case)
        else:
            with pytest.raises(ValueError, match='empty VCD'):
                details.failure_link(tmp_path, case)


def test_quality_counts_unique_runs_and_requires_impact(tmp_path, monkeypatch):
    from tests.structure_fixture import scope, physical_plan, release_status
    scope(tmp_path)
    physical_plan(tmp_path)
    release_status(tmp_path)
    monkeypatch.setattr(details, 'read_plan', lambda root: {'check': {}, 'ack': {}})
    monkeypatch.setattr(details, 'record', lambda *args: [])
    observations = [('a', 'check', 'run', 20), ('b', 'ack', 'run', 2)]
    row = ['check', '20', 'High / data loss', 'owner', 'retry']
    body = details.review_view(tmp_path, [row], observations)['figures/quality.md']
    assert '| Selected runs | 1 |' in body and '| High | 1 |' in body
    row[2] = 'Unrated'
    with pytest.raises(ValueError):
        details.review_view(tmp_path, [row], observations)
