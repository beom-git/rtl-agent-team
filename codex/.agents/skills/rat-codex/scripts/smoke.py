#!/usr/bin/env python3
"""Run the upstream RAT starter example and index the measured results."""

import argparse
import json
import os
from pathlib import Path
import subprocess


def run_step(project, env, steps, name, command):
    log_path = project.parent / f"{name}.log"
    with log_path.open("w", encoding="utf-8") as log:
        completed = subprocess.run(
            command, cwd=project, env=env, stdout=log, stderr=subprocess.STDOUT
        )
    steps[name] = {"exit_code": completed.returncode, "log": log_path.name}
    if completed.returncode:
        raise RuntimeError(f"{name} exited with {completed.returncode}. See {log_path}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rat_root", type=Path, help="upstream checkout or plugin directory")
    parser.add_argument("output", type=Path, help="new directory for the project and results")
    args = parser.parse_args()

    init_scripts = args.rat_root.resolve() / "skills" / "rat-init-project" / "scripts"
    installer = init_scripts / "install_project_templates.sh"
    if not installer.is_file():
        parser.error(f"RAT template installer not found: {installer}")

    output = args.output
    try:
        output.mkdir()
    except OSError as exc:
        parser.error(str(exc))
    output = output.resolve()

    project = output / "project"
    result_path = output / "result.json"
    result = {"status": "FAIL", "steps": {}}
    try:
        project.mkdir()
        env = dict(os.environ, RAT_PROJECT_ROOT=str(project), RAT_DATA_DIR=str(output / "plugin-data"))
        steps = result["steps"]
        run_step(project, env, steps, "templates", ["bash", str(installer), str(project)])
        run_step(
            project, env, steps, "guidance",
            ["bash", str(init_scripts / "inject_claude_md.sh"), "."],
        )
        run_step(
            project, env, steps, "configuration",
            ["bash", str(init_scripts / "generate_config.sh"), ".", project.name],
        )
        run_step(
            project, env, steps, "lint",
            ["bash", "lint/scripts/run_lint.sh", "--tool", "verilator",
             "--top", "top_module", "-f", "rtl/filelist_top.f"],
        )
        try:
            run_step(
                project, env, steps, "simulation", ["make", "sim_example", "PREF_SIM=verilator"],
            )
        finally:
            # The fresh project has at most one simulation attempt, including failures.
            evidence_paths = list((project / ".rat/state/verify-runs").glob("*.json"))
            if len(evidence_paths) == 1:
                evidence_path = evidence_paths[0]
                result["simulation_evidence"] = str(evidence_path.relative_to(output))

        if len(evidence_paths) != 1:
            raise RuntimeError("Expected one upstream simulation evidence record.")
        record = json.loads(evidence_paths[0].read_text(encoding="utf-8"))
        if (
            record.get("verdict") != "PASS"
            or record.get("top") != "tb_top_module"
            or record.get("tool") != "verilator"
            or record.get("sources_fresh") is not True
        ):
            raise RuntimeError(
                f"Expected fresh Verilator PASS evidence for tb_top_module. See {evidence_paths[0]}."
            )
        result["status"] = "PASS"
    except (OSError, ValueError, RuntimeError) as exc:
        result["error"] = str(exc)

    result_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"{result['status']} {result_path}")
    if "error" in result:
        print(result["error"])
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
