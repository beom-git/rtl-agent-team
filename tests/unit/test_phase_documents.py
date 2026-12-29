import hashlib
import json
import shutil

import pytest

from tests.conftest import REPO_ROOT
from tests.structure_fixture import put


@pytest.mark.parametrize('number', range(1, 7))
def test_active_document_is_required_and_unambiguous(tmp_path, monkeypatch, number):
    monkeypatch.syspath_prepend(str(REPO_ROOT / 'scripts'))
    from gates.documents import active, inspect_markdown
    from document_paths import phase_folder
    folder = phase_folder(tmp_path, number)
    folder.mkdir(parents=True)
    with pytest.raises(ValueError):
        active(tmp_path, number)
    name = 'Demo_' + folder.name[3:] + '_v1.0.md'
    path = folder / name
    path.write_text('# Header\n\nDesign.\n')
    with pytest.raises(ValueError):
        inspect_markdown(tmp_path, active(tmp_path, number))
    path.write_text('See [evidence](missing.md).')
    with pytest.raises(ValueError):
        inspect_markdown(tmp_path, path)
    path.write_text('REQ-01 transfers at the rising edge.')
    assert inspect_markdown(tmp_path, path)
    (folder / name.replace('1.0', '2.0')).write_text('Conflicting revision')
    with pytest.raises(ValueError):
        active(tmp_path, number)
    put(tmp_path, 'rat_config.json', {'active_documents': {str(number): name}})
    assert active(tmp_path, number) == path


def test_reject_mutated_docs_before_review(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(REPO_ROOT / 'scripts'))
    from gates.documents import document_check
    from gates.p6_cascade import check_p6
    shutil.copytree(REPO_ROOT / 'examples/axi4-lite', tmp_path, dirs_exist_ok=True)
    for phase, target in [(2, '02_ARCH/agent/architecture.md'), (3, '03_uARCH/modules/axi_lite_regs.md')]:
        assert document_check(tmp_path, phase)['passed']
        (tmp_path / 'docs' / target).write_text('Design.\n')
        assert not document_check(tmp_path, phase)['passed']
    assert check_p6(tmp_path)[-1]['passed']
    (tmp_path / 'reviews/phase-6-review/code-review.md').write_text('Different verdict')
    assert not check_p6(tmp_path)[-1]['passed']


def test_scoreboard_and_tracker_require_exact_links(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(REPO_ROOT / 'scripts'))
    from gates.documents import check_tracker
    from gates.simulation_points import check_p3_criteria
    put(tmp_path, 'docs/03_uARCH/metadata/iron-requirements.json',
        [dict(id='REQ-U-1', acceptance_criteria=[dict(ac_id='AC1', test_method='scoreboard')])])
    with pytest.raises(ValueError, match='no linked simulation point'):
        check_p3_criteria(tmp_path, {})
    check_p3_criteria(tmp_path, {'observe': dict(requirement='AC1', kind='scoreboard')})
    path = 'docs/05_DV/metadata/verification-tracker.json'
    row = dict(req_ids=['REQ-U-1'], ac_ids=['AC1'], status='PASS')
    put(tmp_path, path, [row])
    check_tracker(tmp_path)
    for change in [dict(ac_ids=['AC10']), dict(status='OPEN'), dict(req_ids=['REQ-U-10'])]:
        put(tmp_path, path, [dict(row, **change)])
        with pytest.raises(ValueError):
            check_tracker(tmp_path)


@pytest.mark.parametrize('verdict', [
    'Verdict: FAIL', '## Verdict\nFAIL', '**Verdict: FAIL**', 'Verdict: CONDITIONAL',
    'No verdict', 'Verdict: PASS\nVerdict: FAIL', 'Verdict: PASS\n## Verdict\nFAIL',
    '```text\nVerdict: PASS\n```', 'Verdict: PASS\nVerdict: PASS',
])
def test_cc_cannot_override_failing_original(tmp_path, monkeypatch, verdict):
    monkeypatch.syspath_prepend(str(REPO_ROOT / 'scripts'))
    from gates.p6_cascade import check_p6
    shutil.copytree(REPO_ROOT / 'examples/axi4-lite', tmp_path, dirs_exist_ok=True)
    original = tmp_path / 'reviews/phase-6-review/code-review.md'
    original.write_text(verdict + '\nThe active wrapper has a dropped response.')
    record = tmp_path / 'docs/06_REVIEW/metadata/consistency.json'
    data = json.loads(record.read_text())
    data['sources'][original.name] = hashlib.sha256(original.read_bytes()).hexdigest()
    record.write_text(json.dumps(data))
    result = check_p6(tmp_path)[-1]
    assert not result['passed'] and 'unresolved review' in result['reason']


@pytest.mark.parametrize('body,ok', [
    ('Draft to follow.', False), ('REQ-F-001', False), ('REQ-F-001 TBD', False),
    ('<!-- REQ-F-001 --> Summary pending', False), ('REQ-F-0010 saturates.', False),
    ('REQ-F-001 Clamp at 15.', True), ('REQ-F-001 리셋 시 0으로 초기화한다.', True),
])
def test_observation_evidence(tmp_path, monkeypatch, body, ok):
    monkeypatch.syspath_prepend(str(REPO_ROOT / 'scripts'))
    from gates.documents import document_check
    put(tmp_path, 'docs/01_SPEC/CHIP_SPEC_v1.0.md', body)
    put(tmp_path, 'docs/01_SPEC/metadata/iron-requirements.json', [dict(id='REQ-F-001')])
    assert document_check(tmp_path, 1)['passed'] is ok


def test_arch_graph_and_module_description(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(REPO_ROOT / 'scripts'))
    from gates.documents import diagram, check_modules
    assert not diagram('```mermaid\n```\n')
    assert not diagram('```mermaid\nflowchart LR\n%% A --> B\n```\n')
    assert diagram('```d2\nA -> B\n```\n')
    put(tmp_path, 'docs/03_uARCH/metadata/iron-requirements.json', [dict(id='REQ-U-001')])
    put(tmp_path, 'docs/03_uARCH/metadata/module-plan.json',
        dict(modules=[dict(name='buffer', requirements=['REQ-U-001'])]))
    put(tmp_path, 'docs/03_uARCH/modules/buffer.md', 'REQ-U-001')
    with pytest.raises(ValueError):
        check_modules(tmp_path, 3)
