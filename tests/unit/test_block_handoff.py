"""Exercise real linked worktrees without touching the checkout."""
import hashlib
import json
import subprocess

import pytest
from tests.conftest import REPO_ROOT
from tests.structure_fixture import put


def git(root, *args):
    return subprocess.check_output(['git', *args], cwd=root, text=True).strip()


@pytest.fixture
def trees(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(REPO_ROOT / 'scripts'))
    root = tmp_path / 'project'
    root.mkdir()
    git(root, 'init', '-q')
    git(root, 'config', 'user.name', 'test')
    git(root, 'config', 'user.email', 'test@example.invalid')
    put(root, 'rtl/unit/core.sv', 'assign y = a;\n')
    put(root, 'rtl/filelist_top.f', 'rtl/unit/core.sv\n')
    put(root, 'docs/03_uARCH/metadata/module-plan.json', {'modules': [
        {'name': 'engine', 'group': 'unit'}, {'name': 'producer', 'group': 'unit'}]})
    put(root, 'rtl/unit/producer.sv', 'assign b = x;\n')
    git(root, 'add', '.')
    git(root, 'commit', '-qm', 'base')
    tree = tmp_path / 'worker'
    git(root, 'worktree', 'add', '-qb', 'work', str(tree))
    return root, tree


@pytest.mark.parametrize('late_dependency', [True, False])
def test_preflight(trees, late_dependency):
    from block_handoff import preflight
    root, tree = trees
    base = git(root, 'rev-parse', 'HEAD')
    put(tree, 'rtl/unit/core.sv', 'assign y = b;\n')
    git(tree, 'commit', '-qam', 'change')
    commit = git(tree, 'rev-parse', 'HEAD')
    frozen = {p: hashlib.sha256((root / p).read_bytes()).hexdigest()
              for p in ['rtl/filelist_top.f', 'docs/03_uARCH/metadata/module-plan.json']}
    log = dict(commit=commit, log='results/run.log', verdict='PASS',
               sha256=hashlib.sha256(b'test log').hexdigest())
    put(root, 'results/run.log', 'test log')
    job = dict(owner='worker', branch='work', worktree=str(tree), paths=['rtl/unit/core.sv'],
               depends_on=[], state='tested', attempts=[], base=base, commit=commit,
               advice={'mode': 'none', 'reason': 'generic logic'}, frozen=frozen,
               tests=dict.fromkeys(('contract', 'unit', 'lint', 'rtl'), log),
               ac_ids=['AC1'], missing_ac_ids=['AC2'])

    def run(**changes):
        put(root, '.rat/state/block-parallel-state.json', {'blocks': {'engine': dict(job, **changes)}})
        return preflight(root, 'engine')

    assert run()['warnings'] == ['AC2']
    if late_dependency:
        put(root, 'rtl/unit/producer.sv', 'assign b = !x;\n')
        git(root, 'commit', '-qam', 'producer')
        prior = dict(owner='other', paths=['rtl/unit/producer.sv'], state='integrated',
                     merge=git(root, 'rev-parse', 'HEAD'))
        job['depends_on'] = ['producer']
        put(root, '.rat/state/block-parallel-state.json',
            dict(blocks=dict(producer=prior, engine=job)))
        with pytest.raises(ValueError, match='predecessor'):
            preflight(root, 'engine')
        return
    for invalid in (dict(state='failed'), dict(paths=['rtl/filelist_top.f']),
                    dict(advice=dict(mode='required')), dict(depends_on=['engine']),
                    dict(frozen={}), dict(branch='wrong')):
        with pytest.raises(ValueError):
            run(**invalid)
    notes = tree / 'unmerged.txt'
    notes.write_text('keep')
    with pytest.raises(ValueError, match='uncommitted changes'):
        run()
    assert notes.read_text() == 'keep'
    notes.unlink()
    assert run()['commit'] == commit
    git(root, 'merge', '--ff-only', commit)
    assert git(root, 'rev-parse', 'HEAD') == commit
    assert (root / 'rtl/unit/core.sv').read_text() == 'assign y = b;\n'
    put(root, 'rtl/filelist_top.f', 'changed')
    with pytest.raises(ValueError, match='freeze violation'):
        run()


def test_iteration_reversal_preserves_unrelated_data(trees):
    from ppa_restore import apply_or_restore
    _, tree = trees
    source = tree / 'rtl/unit/core.sv'
    original = source.read_bytes()
    patch = tree / 'docs/ppa-opt/iter-1/patch.diff'
    patch.parent.mkdir(parents=True)
    patch.write_text('diff --git a/rtl/unit/core.sv b/rtl/unit/core.sv\n'
                     '--- a/rtl/unit/core.sv\n+++ b/rtl/unit/core.sv\n'
                     '@@ -1 +1 @@\n-assign y = a;\n+assign y = b;\n')
    apply_or_restore(tree, 'unit', patch)
    assert source.read_text() == 'assign y = b;\n'
    extra = tree / 'rtl/unit/user-notes.txt'
    extra.write_text('keep')
    source.write_text('unrelated edit')
    with pytest.raises(ValueError, match='conflict'):
        apply_or_restore(tree, 'unit', patch, True)
    assert source.read_text() == 'unrelated edit'
    source.write_text('assign y = b;\n')
    apply_or_restore(tree, 'unit', patch, True)
    assert source.read_bytes() == original and extra.read_text() == 'keep'
