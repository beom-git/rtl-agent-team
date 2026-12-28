"""Tests for JSON configuration file validation."""

import json
from pathlib import Path

import pytest

from tests.conftest import REPO_ROOT


class TestPackageJson:
    """Validate package.json structure."""

    @pytest.fixture
    def pkg(self):
        path = REPO_ROOT / "package.json"
        assert path.exists()
        return json.loads(path.read_text())

    def test_has_name(self, pkg):
        assert "name" in pkg
        assert pkg["name"] == "rtl-agent-team"

    def test_has_version(self, pkg):
        assert "version" in pkg

    def test_files_listed(self, pkg):
        assert "files" in pkg
        assert isinstance(pkg["files"], list)
        assert len(pkg["files"]) > 0

    def test_required_dirs_in_files(self, pkg):
        files = pkg["files"]
        for required in ["skills", "agents", "scripts"]:
            assert required in files, f"'{required}' missing from package.json files"


class TestDomainManifest:
    """Validate domain-packages/video-codec/manifest.json."""

    @pytest.fixture
    def manifest(self):
        path = REPO_ROOT / "domain-packages" / "video-codec" / "manifest.json"
        if not path.exists():
            pytest.skip("Video codec domain package not present")
        return json.loads(path.read_text())

    def test_has_domain(self, manifest):
        assert "domain" in manifest

    def test_has_experts(self, manifest):
        experts = manifest.get("experts", manifest.get("agents", []))
        assert len(experts) > 0, "No experts defined"

    @pytest.mark.parametrize("domain", ["video-codec", "video-processing"])
    def test_agents_defer_model_selection_to_frontmatter(self, domain):
        # Given: a discoverable domain package manifest.
        manifest = json.loads((REPO_ROOT / "domain-packages" / domain / "manifest.json").read_text())
        # When: its agent routing metadata is inspected.
        agents = manifest["agents"]
        # Then: model selection is left to each registered agent's frontmatter.
        assert all("model" not in agent for agent in agents)

    def test_has_standards(self, manifest):
        assert "standards" in manifest or "supported_standards" in manifest


class TestAutopilotStateTemplate:
    """Validate autopilot state template."""

    @pytest.fixture
    def state_template(self):
        # Prefer the canonical template under skills/ over runtime state files
        template = REPO_ROOT / "skills" / "rat-auto-design" / "templates" / "autopilot-state.json"
        if template.exists():
            return json.loads(template.read_text())
        candidates = list(REPO_ROOT.rglob("autopilot-state.json"))
        if not candidates:
            pytest.skip("autopilot-state.json template not found")
        return json.loads(candidates[0].read_text())

    def test_has_phases(self, state_template):
        assert "phases" in state_template or "current_phase" in state_template

    def test_valid_json(self):
        candidates = list(REPO_ROOT.rglob("autopilot-state.json"))
        for path in candidates:
            json.loads(path.read_text())  # Should not raise


class TestAllJsonFilesValid:
    """Ensure all .json files in the repo parse without errors."""

    def test_all_json_parseable(self):
        errors = []
        for json_file in REPO_ROOT.rglob("*.json"):
            # Skip node_modules, .git, and test fixtures
            if any(p in json_file.parts for p in ("node_modules", ".git", "tests")):
                continue
            try:
                json.loads(json_file.read_text())
            except json.JSONDecodeError as e:
                errors.append(f"{json_file}: {e}")
        assert not errors, f"Invalid JSON files:\n" + "\n".join(errors)


class TestP4P5StateTemplates:
    """Validate new phase state templates for P4/P5A/P5B."""

    @pytest.mark.parametrize(
        "relpath",
        [
            "skills/rtl-p4-rapid-impl-policy/templates/p4-state.json",
            "skills/rtl-p5a-functional-closure-policy/templates/p5a-state.json",
            "skills/rtl-silicon-validation-policy/templates/p5b-state.json",
        ],
    )
    def test_state_template_exists_and_valid_json(self, relpath):
        path = REPO_ROOT / relpath
        assert path.exists(), f"Missing state template: {path}"
        data = json.loads(path.read_text())
        assert "schema_version" in data
        assert "phase" in data
        assert "gates" in data


class TestSkillCompletionCriteriaNewEntries:
    """Validate new cascading requirements criteria."""

    @pytest.fixture
    def criteria(self):
        path = REPO_ROOT / "skill-completion-criteria.json"
        return json.loads(path.read_text())

    @pytest.mark.parametrize("skill", ["p1-spec-research"])
    def test_p1_base_has_iron_open_classified(self, criteria, skill):
        assert "iron-open-classified" in criteria[skill]
        assert "ambiguity-pass" in criteria[skill]

    @pytest.mark.parametrize("skill", ["p2-arch-design"])
    def test_p2_base_has_compliance_pass(self, criteria, skill):
        assert "open-resolved" in criteria[skill]
        assert "compliance-pass" in criteria[skill]
        assert "ambiguity-pass" in criteria[skill]

    @pytest.mark.parametrize("skill", ["rtl-p3-uarch-design"])
    def test_p3_base_has_compliance_pass(self, criteria, skill):
        assert "open-resolved" in criteria[skill]
        assert "compliance-pass" in criteria[skill]
        assert "ambiguity-pass" in criteria[skill]
        assert "zero-remaining-opens" in criteria[skill]

    @pytest.mark.parametrize("skill", ["p2-arch-design", "rtl-p3-uarch-design"])
    def test_p2_p3_team_has_open_resolved(self, criteria, skill):
        """Merged phase skills keep open-resolved and ambiguity-pass."""
        assert "open-resolved" in criteria[skill]
        assert "ambiguity-pass" in criteria[skill]

    @pytest.mark.parametrize("skill", ["rtl-p3-uarch-design"])
    def test_p3_team_has_zero_remaining_opens(self, criteria, skill):
        assert "zero-remaining-opens" in criteria[skill]

    @pytest.mark.parametrize("skill", ["p1-spec-research"])
    def test_p1_base_and_team_have_feature_coverage_audited(self, criteria, skill):
        """v0.12.0: P1 solo + team completion criteria require the feature census
        audit (feature-coverage-audited), alongside the existing P1 tokens."""
        assert "feature-coverage-audited" in criteria[skill]
        assert "iron-open-classified" in criteria[skill]
        assert "ambiguity-pass" in criteria[skill]


class TestChallengeReportSchema:
    """Validate the adversarial challenge report schema (v0.12.0 OMISSION contract)."""

    @pytest.fixture
    def schema(self):
        path = (
            REPO_ROOT
            / "skills"
            / "p1-spec-research"
            / "templates"
            / "challenge-report-schema.json"
        )
        assert path.exists(), f"challenge-report-schema.json not found at {path}"
        return json.loads(path.read_text())

    def test_per_challenge_requires_challenge_type(self, schema):
        item_schema = schema["properties"]["challenges"]["items"]
        assert "challenge_type" in item_schema["required"], (
            "each challenge must require challenge_type (REINTERPRETATION vs OMISSION)"
        )

    def test_challenge_type_enum_is_reinterpretation_and_omission(self, schema):
        item_schema = schema["properties"]["challenges"]["items"]
        challenge_type = item_schema["properties"]["challenge_type"]
        assert challenge_type["enum"] == ["REINTERPRETATION", "OMISSION"]
