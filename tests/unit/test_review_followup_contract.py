from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

from tests.conftest import REPO_ROOT


def test_review_followup_contract(tmp_path: Path) -> None:
    import sys
    sync_script = REPO_ROOT / "scripts/sync_codex.py"
    subprocess.run([sys.executable, str(sync_script), "--check"], check=True)
    fixture = tmp_path / "scripts/sync_codex.py"
    fixture.parent.mkdir()
    shutil.copy2(sync_script, fixture)
    role = tmp_path / "agents/fixture.md"
    role.parent.mkdir()
    role.write_text('---\nname: fixture\ndescription: "Test role"\n---\nTest scope.\n')
    assert subprocess.run([sys.executable, str(fixture), "--check"]).returncode == 1
    original = role.read_text()
    for invalid in ['', '- Authority: R\n- Authority: W\n', '- Authority: X\n']:
        role.write_text(original + invalid)
        assert subprocess.run([sys.executable, str(fixture)]).returncode != 0
    role.write_text(original + '- Authority: R\n')
    assert subprocess.run([sys.executable, str(fixture), "--check"]).returncode == 1
    subprocess.run([sys.executable, str(fixture)], check=True)
    subprocess.run([sys.executable, str(fixture), "--check"], check=True)

    readme = (REPO_ROOT / "README.md").read_text()
    readme_kr = (REPO_ROOT / "README_kr.md").read_text()
    init_skill = (REPO_ROOT / "skills" / "rat-init-project" / "SKILL.md").read_text()
    eda_guide = (REPO_ROOT / "plugin_docs" / "eda-setup-guide.md").read_text()
    sva_agent = (REPO_ROOT / "agents" / "p5s-sva-orchestrator.md").read_text()
    sva_policy = (
        REPO_ROOT / "skills" / "rtl-p5s-sva-policy" / "SKILL.md"
    )
    sva_policy = (REPO_ROOT / "plugin_docs/agent-lib/policies/rtl-p5s-sva-policy.md").read_text()
    workflow = (
        REPO_ROOT / "plugin_docs" / "specs" / "workflow-ultracode-compat.md"
    ).read_text()
    block_spec = (
        REPO_ROOT
        / "plugin_docs"
        / "specs"
        / "2026-03-15-block-parallel-domain-expert-design.md"
    ).read_text()
    cascading_spec = (
        REPO_ROOT
        / "plugin_docs"
        / "specs"
        / "2026-03-14-cascading-requirements-design.md"
    ).read_text()
    lifecycle = (REPO_ROOT / "plugin_docs" / "README.md").read_text()
    test_readme = (REPO_ROOT / "tests" / "README.md").read_text()
    memory_spec = (
        REPO_ROOT
        / "plugin_docs"
        / "specs"
        / "2026-05-26-synth-memory-blackbox-design.md"
    ).read_text()

    dockerfile = (REPO_ROOT / "docker" / "Dockerfile").read_text()
    for tool in ("SLANG", "SVLENS"):
        version_arg = next(line.split(" ", 1)[1] for line in dockerfile.splitlines()
                           if line.startswith(f"ARG {tool}_VERSION="))
        assert f"--build-arg {version_arg}" in eda_guide
    for overview in (readme, readme_kr):
        assert "plugin_docs/eda-setup-guide.md" in overview
        assert "genus, vivado" not in overview.lower()
    assert "config.mk" in eda_guide
    assert "{syn_root}/scr/replay/" in eda_guide
    assert "Regression helpers generate per-seed and aggregate" in eda_guide
    assert "trusted project input" in init_skill
    assert "stale or unusable" in init_skill
    assert "trusted project input" in eda_guide
    assert "stale or unusable" in eda_guide
    assert "pip install sbyosys" not in sva_agent
    assert "pip install sbyosys" not in sva_policy
    assert "**Status**: Implemented" in block_spec
    assert "archival shipped record" in block_spec
    assert "**Status**: Implemented" in cascading_spec
    assert "Historical boundary" in cascading_spec
    for status in ("Draft", "Approved", "Implemented", "Historical", "Superseded"):
        assert f"`{status}`" in lifecycle
    assert "retained `make -C sim/{module}`" in workflow
    assert "explicit `sim` target" in workflow
    assert "10-30" in test_readme
    assert "- Status: Implemented" in memory_spec
    assert "Historical boundary" in memory_spec
