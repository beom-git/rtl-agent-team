from tests.contracts import read_contract
import json
import os
import re
import string
import subprocess
from pathlib import Path

import pytest

from tests.conftest import REPO_ROOT, extract_marked_block

SKILLS_DIR = REPO_ROOT / "skills"
AGENTS_DIR = REPO_ROOT / "agents"
RTL_ORCHESTRATE_SKILL = SKILLS_DIR / "rtl-orchestrate" / "SKILL.md"
AGENTS_MD = REPO_ROOT / "AGENTS.md"
P5S_FUNC_VERIFY_ORCHESTRATOR = AGENTS_DIR / "p5s-func-verify-orchestrator.md"
P5S_FUNC_VERIFY_POLICY = SKILLS_DIR / "rtl-p5s-func-verify-policy" / "SKILL.md"
CODE_REVIEW_POLICY = SKILLS_DIR / "code-review-policy" / "SKILL.md"
REFACTOR_POLICY = SKILLS_DIR / "refactor-classification-policy" / "SKILL.md"
VERIFICATION_RECHECK_POLICY = SKILLS_DIR / "verification-recheck-policy" / "SKILL.md"
SIM_TOOL_PROFILES = SKILLS_DIR / "sim-tool-profiles" / "SKILL.md"
LINT_TOOL_PROFILES = SKILLS_DIR / "lint-tool-profiles" / "SKILL.md"
CDC_TOOL_PROFILES = SKILLS_DIR / "cdc-tool-profiles" / "SKILL.md"
SYN_TOOL_PROFILES = SKILLS_DIR / "syn-tool-profiles" / "SKILL.md"
RAT_SETUP_SKILL = SKILLS_DIR / "rat-setup" / "SKILL.md"
RAT_SETUP_INSTALL_COMMANDS = RAT_SETUP_SKILL.parent / "references" / "install-commands.md"
RAT_SETUP_TOOL_CHECK_COMMANDS = RAT_SETUP_SKILL.parent / "references" / "tool-check-commands.md"
RAT_SETUP_DOCKER_ENVIRONMENT = RAT_SETUP_SKILL.parent / "references" / "docker-environment.md"
RAT_PLUGIN_DEBUG_SKILL = SKILLS_DIR / "rat-doctor" / "SKILL.md"
RTL_LINT_CHECK_SKILL = SKILLS_DIR / "rtl-lint-check" / "SKILL.md"
RTL_P5S_SVA_POLICY = SKILLS_DIR / "rtl-p5s-sva-policy" / "SKILL.md"


def _skill_user_invocable(skill_name):
    return (REPO_ROOT / ".agents/skills" / skill_name / "SKILL.md").is_file()


def _rat_setup_delivered_content() -> str:
    """SKILL.md plus its on-demand references/ files.

    Static install/check/template content was extracted to
    skills/rat-setup/references/*.md (loaded via Read at the decision points
    where SKILL.md instructs it). The remediation contract is delivered by the
    combined content, so contract assertions check the combination.
    """
    content = read_contract(RAT_SETUP_SKILL)
    refs_dir = RAT_SETUP_SKILL.parent / "references"
    if refs_dir.is_dir():
        for ref in sorted(refs_dir.glob("*.md")):
            content += "\n" + read_contract(ref)
    return content


class TestRatSetupRuntimeContract:
    """Lock required-tool remediation guidance for rat-setup."""

    def test_rat_setup_requires_install_when_required_tools_missing(self):
        content = read_contract(RAT_SETUP_SKILL)
        assert 'required by the requested phase' in content
        assert 'missing dependencies' in content
        assert 'remote_unprobed' in content

    def test_rat_setup_includes_user_local_install_fallback(self):
        content = _rat_setup_delivered_content()
        assert "~/.local/bin" in content
        assert '"$RAT_EDA_VENV/bin/python" -m pip install cocotb' in content
        assert 'CMAKE_INSTALL_PREFIX="$HOME/.local"' in content
        assert 'ln -sf "$HOME/tools/oss-cad-suite/bin/yosys" "$HOME/.local/bin/yosys"' in content

    def test_rat_setup_prompts_for_global_local_or_skip(self):
        content = read_contract(RAT_SETUP_SKILL)
        assert 'already authorized' in content
        assert 'before making' in content
        assert 'user-local' in content

    def test_rat_setup_prefers_upstream_install_for_recent_verilator_and_systemc(self):
        content = _rat_setup_delivered_content()
        assert "VERILATOR_LATEST_TAG" in content
        assert "SYSTEMC_LATEST_TAG" in content
        assert 'git checkout "$VERILATOR_LATEST_TAG"' in content
        assert "git clone https://github.com/verilator/verilator.git" in content
        assert "verilator.org/guide/latest/install.html" in content
        assert "git clone https://github.com/accellera-official/systemc.git" in content

    def test_install_commands_download_verible_archive_before_extracting_it(self):
        content = read_contract(RAT_SETUP_INSTALL_COMMANDS)
        download = content.index("github.com/chipsalliance/verible/releases/download")
        extract = content.index("tar xzf", download)
        assert download < extract

    def test_install_commands_resolve_slang_server_from_plugin_root(self):
        content = read_contract(RAT_SETUP_INSTALL_COMMANDS)
        assert '$RAT_ROOT/scripts/install-slang-server.sh' in content
        assert "bash scripts/install-slang-server.sh" not in content

    def test_docker_build_context_resolves_from_plugin_root(self):
        install_commands = read_contract(RAT_SETUP_INSTALL_COMMANDS)
        docker_environment = read_contract(RAT_SETUP_DOCKER_ENVIRONMENT)
        assert 'docker build -t rtl-eda-tools "$RAT_ROOT/docker/"' in install_commands
        assert '  "$RAT_ROOT/docker/"' in docker_environment
        assert '--mount "type=bind,src=$(pwd),dst=/workspace"' in docker_environment

    def test_install_commands_cover_required_open_source_lint_and_cdc_tools(self):
        content = read_contract(RAT_SETUP_INSTALL_COMMANDS)
        assert "https://github.com/MikePopoloski/slang.git" in content
        assert 'cmake --install "$HOME/tools/slang-src/build"' in content
        assert (
            'git clone --depth 1 --branch "$SVLENS_VERSION" '
            'https://github.com/babyworm/svlens.git'
        ) in content
        assert 'cmake --install "$HOME/tools/svlens/build"' in content
        macos = content.split("## macOS (Homebrew)", 1)[1].split("## Docker fallback", 1)[0]
        assert 'cmake --install "$HOME/tools/slang-src/build"' in macos
        assert 'cmake --install "$HOME/tools/svlens/build"' in macos

    def test_pipeline_probes_cannot_hide_not_found_status(self):
        content = "\n".join(
            [
                read_contract(RAT_SETUP_TOOL_CHECK_COMMANDS),
                read_contract(RAT_PLUGIN_DEBUG_SKILL),
            ]
        )
        hidden_failure = re.compile(r"\|\s*head\s+-1\s*\|\|\s*echo\s+\"?(?:NOT_FOUND|NO_IMAGE)")
        assert not hidden_failure.search(content)

    def test_codex_registration(self):
        assert _skill_user_invocable('rat-setup')
        assert _skill_user_invocable('rat-init-project')

    def test_owned_skill_docs_use_canonical_plugin_commands(self):
        content = "\n".join(
            [
                read_contract(RAT_SETUP_INSTALL_COMMANDS),
                read_contract(RAT_PLUGIN_DEBUG_SKILL),
                read_contract(RTL_LINT_CHECK_SKILL),
                read_contract(RTL_P5S_SVA_POLICY),
            ]
        )
        assert "$rat-setup" in content
        assert "$rat-init-project" in read_contract(AGENTS_MD)
        assert not re.search(r"`/(?:rat-setup|rat-init-project)`", content)
        assert "pip install slang" not in content
        assert "pip install sbyosys" not in content

    def test_rat_setup_bash_fences_are_syntactically_valid(self):
        content = read_contract(RAT_SETUP_SKILL)
        for block_number, match in enumerate(re.finditer(r"```bash\n(.*?)\n```", content, re.DOTALL), 1):
            result = subprocess.run(
                ["bash", "-n"], input=match.group(1), text=True, capture_output=True, check=False
            )
            assert result.returncode == 0, f"bash block {block_number}: {result.stderr}"


class TestRatInitProjectRuntimeContract:
    """Lock runtime behavior contract for rat-init-project."""

    RAT_INIT_PROJECT_SKILL = SKILLS_DIR / "rat-init-project" / "SKILL.md"

    def test_skill_exists(self):
        assert self.RAT_INIT_PROJECT_SKILL.exists()

    def test_non_destructive_policy(self):
        content = read_contract(self.RAT_INIT_PROJECT_SKILL)
        assert "Non-destructive" in content or "non-destructive" in content

    def test_recommends_rat_setup(self):
        content = read_contract(self.RAT_INIT_PROJECT_SKILL)
        assert "rat-setup" in content

    def test_project_setup_manifest(self):
        assert ".rat/codex-files.json" in read_contract(REPO_ROOT / "scripts/init_project.py")
        assert "rat_config.json" in read_contract(self.RAT_INIT_PROJECT_SKILL)

    def test_directory_structure_defined(self):
        content = read_contract(self.RAT_INIT_PROJECT_SKILL)
        for d in ["rtl/", "refc/", "sim/", "docs/", "reviews/", "lint/", "syn/"]:
            assert d in content, f"Missing directory {d} in rat-init-project"

    def test_diagram_rules_fallback(self):
        content = read_contract(self.RAT_INIT_PROJECT_SKILL)
        assert "<markdown_diagram_rule>" in content


class TestExpertTriggerContracts:
    """Verify that the 4 conditional expert agents have trigger contracts in SSOT
    and are referenced by the relevant orchestrators."""

    EXPERT_CONTRACTS = {
        "rtl-planner": {
            "ssot_pattern": r"rtl-planner.*P3",
            "orchestrators": ["p3-uarch-orchestrator"],
            "pattern_in_orchestrator": r"rtl-planner",
        },
        "clock-architect": {
            "ssot_pattern": r"clock-architect.*P3.*P4.*P5|clock-architect.*multi-clock",
            "orchestrators": ["p3-uarch-orchestrator", "p5-verify-orchestrator"],
            "pattern_in_orchestrator": r"clock-architect",
        },
        "ref-model-reviewer": {
            "ssot_pattern": r"ref-model-reviewer.*P2",
            "orchestrators": ["p2-arch-orchestrator"],
            "pattern_in_orchestrator": r"ref-model-reviewer",
        },
        "equivalence-checker": {
            "ssot_pattern": r"equivalence-checker.*P4.*refactor|equivalence-checker.*P5B",
            "orchestrators": ["p5b-silicon-validation-orchestrator"],
            "pattern_in_orchestrator": r"equivalence.checker",
        },
    }

    def test_ssot_defines_all_expert_trigger_cues(self):
        """Phase-Aware Invocation Cues section must define all 4 experts."""
        content = read_contract(RTL_ORCHESTRATE_SKILL)
        assert "Phase-Aware Invocation Cues" in content
        cues_section = content.split("Phase-Aware Invocation Cues")[1].split("## Phase 1")[0]
        for expert in self.EXPERT_CONTRACTS:
            # Agent names may be wrapped in backticks in SSOT
            assert expert in cues_section, f"{expert} missing from Phase-Aware Invocation Cues"

    @pytest.mark.parametrize("expert", list(EXPERT_CONTRACTS.keys()))
    def test_expert_referenced_in_orchestrators(self, expert):
        """Each expert must be referenced in at least one relevant orchestrator."""
        contract = self.EXPERT_CONTRACTS[expert]
        for orch_name in contract["orchestrators"]:
            orch_file = AGENTS_DIR / f"{orch_name}.md"
            assert orch_file.exists(), f"Orchestrator {orch_name} not found"
            content = read_contract(orch_file)
            assert re.search(contract["pattern_in_orchestrator"], content), (
                f"{expert} not referenced in {orch_name}.md"
            )

    def test_equivalence_checker_in_p4_wave9_section(self):
        content = read_contract(AGENTS_DIR / 'p4-implement-orchestrator.md')
        assert 'equivalence-checker' in content
        assert 'refactor' in content.lower()
        assert 'functional' in content

    def test_cdc_reviewer_in_p5_cdc_escalation(self):
        content = read_contract(AGENTS_DIR / 'p5-verify-orchestrator.md')
        assert 'CDC' in content
        assert 'structural CDC scan is signoff evidence' in content
        assert 'affected checks' in content

    def test_gate_instructions_reach_codex(self):
        text = read_contract(AGENTS_MD)
        assert 'verify_gate.py' in text and '--handoff' in text and 'mandatory' in text.lower()


class TestBfmRetryParity:
    """Verify BFM retry limit consistency across policy and orchestrators."""

    POLICY = SKILLS_DIR / "rtl-p3-uarch-policy" / "SKILL.md"
    SOLO_ORCH = AGENTS_DIR / "p3-uarch-orchestrator.md"
    TEAM_ORCH = AGENTS_DIR / "p3-uarch-orchestrator.md"

    def test_policy_defines_max_2(self):
        content = read_contract(self.POLICY)
        assert re.search(r"max\s+2\s+iteration", content, re.IGNORECASE)

    def test_solo_orchestrator_matches_policy(self):
        content = read_contract(self.SOLO_ORCH)
        assert re.search(r"max\s+2\s+iteration", content, re.IGNORECASE), (
            "Solo orchestrator BFM retry limit must match policy (max 2)"
        )

    def test_team_orchestrator_matches_policy(self):
        content = read_contract(self.TEAM_ORCH)
        assert re.search(r"Max\s+2\s+iteration", content, re.IGNORECASE), (
            "Team orchestrator BFM retry limit must match policy (max 2)"
        )


class TestP5abP6ArtifactChain:
    """Verify P5A→P5B→P6 artifact connection is closed."""

    P5A = AGENTS_DIR / "p5a-functional-closure-orchestrator.md"
    P5B = AGENTS_DIR / "p5b-silicon-validation-orchestrator.md"

    def test_p5b_generates_final_compliance(self):
        content = read_contract(self.P5B)
        assert "final-compliance.md" in content, (
            "P5B must generate final-compliance.md as P6 entry artifact"
        )

    def test_p5b_requires_p5a_pass(self):
        content = read_contract(self.P5B)
        assert "p5a_exit" in content and "pass" in content.lower()

    def test_p5a_documents_no_final_compliance(self):
        content = read_contract(self.P5A)
        assert "final-compliance" in content, (
            "P5A must document its relationship to final-compliance.md"
        )


class TestSkillDescriptionLengthContract:
    """User-invocable skill descriptions must stay within the 160-char budget.

    Descriptions are always-on context (Layer 4 frontmatter loads at session
    start for every skill). The 160-char cap keeps the progressive-disclosure
    budget bounded; a runaway description silently inflates every session.
    """

    MAX_DESCRIPTION_CHARS = 160

    def _skill_description(self, skill_name: str) -> str:
        skill_file = SKILLS_DIR / skill_name / "SKILL.md"
        content = read_contract(skill_file)
        parts = content.split("---", 2)
        assert len(parts) >= 3, f"Missing YAML frontmatter: {skill_file}"
        frontmatter = parts[1]
        match = re.search(r"^description:\s*(.*)$", frontmatter, re.MULTILINE)
        assert match, f"Missing description field in: {skill_file}"
        desc = match.group(1).strip()
        if len(desc) >= 2 and desc[0] in "\"'" and desc[-1] == desc[0]:
            desc = desc[1:-1]
        return desc

    def test_user_invocable_skill_descriptions_within_limit(self):
        violations = []
        for skill_dir in sorted(SKILLS_DIR.iterdir()):
            if not skill_dir.is_dir() or not (skill_dir / "SKILL.md").exists():
                continue
            if not _skill_user_invocable(skill_dir.name):
                continue
            desc = self._skill_description(skill_dir.name)
            if len(desc) > self.MAX_DESCRIPTION_CHARS:
                violations.append(f"{skill_dir.name}: {len(desc)} chars")
        assert violations == [], (
            f"User-invocable skills exceeding {self.MAX_DESCRIPTION_CHARS}-char "
            f"description limit:\n" + "\n".join(violations)
        )
