from tests.contracts import read_contract
import re

from tests.conftest import REPO_ROOT


ACTIVE_SUFFIXES = {".json", ".md", ".py", ".sdc", ".sh"}
LEGACY_REQUIREMENTS = re.compile(r"(?<!iron-)(?<!open-)requirements\.json")
EXCLUDED_PATHS = {
    "agents/ppa-optimizer-dc-orchestrator.md",
    "agents/ppa-optimizer-dc.md",
}
EXCLUDED_PREFIXES = (
    "skills/ppa-optimizer-dc-policy/",
    "skills/rat-ultraloop-ppa/",
    "skills/rtl-ppa-optimize-dc/",
)


def test_active_non_ppa_consumers_use_phase_one_requirement_artifacts() -> None:
    # Given: active agent and skill artifacts outside the separate PPA contract.
    candidates = (
        path
        for root in (REPO_ROOT / "agents", REPO_ROOT / "skills")
        for path in root.rglob("*")
        if path.is_file() and path.suffix in ACTIVE_SUFFIXES
    )

    # When: bare references to the retired flat requirement artifact are collected.
    violations: list[str] = []
    for path in candidates:
        relative_path = path.relative_to(REPO_ROOT).as_posix()
        if (
            relative_path in EXCLUDED_PATHS
            or relative_path.startswith(EXCLUDED_PREFIXES)
        ):
            continue

        for number, line in enumerate(read_contract(path).splitlines(), 1):
            if LEGACY_REQUIREMENTS.search(line):
                violations.append(f"{relative_path}:{number}")

    assert violations == []
