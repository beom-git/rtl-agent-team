"""The RTL handoff must never silently approve site work."""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from gates import release
from tests.structure_fixture import scope, physical_plan, release_status, put


@pytest.fixture
def project(tmp_path):
    scope(tmp_path)
    physical_plan(tmp_path)
    release_status(tmp_path)
    return tmp_path


def change(root, **changes):
    data = release.load(root, 5, 'release-status')
    put(root, 'docs/05_DV/metadata/release-status.json', data | changes)


def test_release_matrix(project):
    text = release.matrix(project)
    assert text.count('| DEFERRED |') == 4
    assert text.count('| PASS |') == 2
    assert text.count('| NOT_APPLICABLE |') == 6
    assert 'technology library' in text and 'physical-inputs.json' in text


@pytest.mark.parametrize('status', ['FAIL', 'NOT_RUN', 'NOT_APPLICABLE', 'DEFERRED', 'unknown'])
def test_no_waiver_for_logical_work(project, status):
    change(project, functional=status)
    with pytest.raises(ValueError):
        release.statuses(project)


@pytest.mark.parametrize('status', ['PASS', 'FAIL', 'NOT_RUN', 'NOT_APPLICABLE'])
def test_no_unqualified_physical_claim(project, status):
    change(project, sta=status)
    with pytest.raises(ValueError):
        release.statuses(project)


def test_project_minimum_and_explicit_requirements(project):
    put(project, 'rat_config.json', dict(required_physical=['sta']))
    assert not release.release_check(project, 1)['passed']
    scope(project, required_physical=['sta'])
    assert release.release_check(project, 2)['passed']
    with pytest.raises(ValueError, match='required physical'):
        release.statuses(project)
    scope(project, required_physical=['sta', 'sta'])
    assert not release.release_check(project, 1)['passed']


@pytest.mark.parametrize('field,value', [('owner', 'TBD'), ('tool', ''), ('reason', 'none'),
                                         ('site_inputs', []), ('acceptance', 'pass')])
def test_incomplete_transfer(project, field, value):
    plan = release.load(project, 2, 'physical-plan')
    plan['mapping'][field] = value
    put(project, 'docs/02_ARCH/metadata/physical-plan.json', plan)
    assert not release.release_check(project, 2)['passed']


def test_domains_and_budget_are_independent(project):
    scope(project, power_budget_mw=1.0)
    with pytest.raises(ValueError, match='power'):
        release.statuses(project)
    change(project, power='PASS')
    assert 'low_power_cells' not in release.statuses(project)[1]
    scope(project, power_intent=True, cdc=True, rdc=True)
    assert not release.release_check(project, 2)['passed']
    plan = release.load(project, 2, 'physical-plan')
    for key in release.CONDITIONAL:
        plan[key] = plan['mapping']
    put(project, 'docs/02_ARCH/metadata/physical-plan.json', plan)
    change(project, cdc='PASS', rdc='PASS', **dict.fromkeys(release.CONDITIONAL, 'DEFERRED'))
    assert len(release.statuses(project)[1]) == 7
    change(project, power='DEFERRED')
    with pytest.raises(ValueError, match='power'):
        release.statuses(project)


@pytest.mark.parametrize('path', ['syn/top.sdc', 'power/top.upf', 'power/core.upf',
                                  'docs/03_uARCH/metadata/timing-checks.json'])
def test_physical_inputs_are_current(project, monkeypatch, path):
    # Isolate the handoff from the independent synthesis provenance checks.
    monkeypatch.setattr(release, 'validate_synthesis', lambda *args: None)
    monkeypatch.setattr(release, 'inventory', lambda root: {})
    for key in ('02_ARCH/metadata/functional-groups', '03_uARCH/metadata/timing-checks',
                '04_RTL/metadata/synthesis'):
        put(project, 'docs/' + key + '.json', {})
    put(project, 'docs/04_RTL/metadata/domain-implementation.json',
        dict(upf='power/top.upf', upf_fragments=['power/core.upf']))
    for key in ['syn/top.sdc', 'power/top.upf', 'power/core.upf']:
        put(project, key, 'original')
    put(project, 'docs/04_RTL/metadata/physical-inputs.json', release.manifest(project))
    assert release.release_check(project, 6)['passed']
    put(project, path, 'changed')
    assert not release.release_check(project, 4)['passed']
    assert not release.release_check(project, 6)['passed']
