#!/usr/bin/env python3
"""Check a real HDL edit against the installed runner and the Codex gate."""

import json
import os
import sys
from pathlib import Path
import subprocess
import tempfile

PLUGIN = Path(__file__).resolve().parents[2]
SCAFFOLD = PLUGIN / "evals/unit-mismatch/scaffold.sh"
SOURCE = Path("rtl/incrementer.sv")


def check(host, project):
    # Use only the synthetic project and the locally installed simulators.
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(project),
        "RAT_DATA_DIR": str(project / "plugin-data"),
    }
    subprocess.run(["bash", str(SCAFFOLD)], cwd=project, env=env, check=True, timeout=60)
    source = project / SOURCE
    before = source.read_text()
    after = before.replace("4'd1", "4'd2")
    if before == after:
        raise ValueError("Fixture does not contain the expected increment.")
    subprocess.run([sys.executable, str(PLUGIN / "scripts/rtl_change_snapshot.py"),
                    "--root", str(project)], env=env, check=True)
    source.write_text(after)

    run = subprocess.run(
        ["bash", "scripts/run_sim.sh", "--sim", "iverilog", "--top", "tb_incrementer",
         "--filelist", "sources.f"], cwd=project, env=env, capture_output=True,
        text=True, timeout=90,
    )
    state = project / ".rat/state"
    evidence = state / "verify-evidence.json"
    if not evidence.exists():
        raise RuntimeError(f"{host}: runner produced no evidence\n{run.stdout}\n{run.stderr}")
    record, = json.loads(evidence.read_text())["runs"]
    runtime_log = Path(record["runtime_log"]["path"]).read_text()
    if (run.returncode == 0 or record["top"] != "tb_incrementer" or record["verdict"] != "FAIL"
            or "REQ-U-001 expected=5 actual=6" not in runtime_log or "unrelated smoke" in runtime_log):
        raise RuntimeError(f"{host}: incorrect simulation evidence\n{run.stdout}\n{run.stderr}")
    gate = subprocess.run([sys.executable, str(PLUGIN / "scripts/verify_gate.py"),
                           "--root", str(project), "--rtl"], env=env, text=True, capture_output=True)
    verdict = json.loads(gate.stdout)
    if gate.returncode != 1 or verdict["verdict"] != "FAIL" or str(SOURCE) not in verdict["checks"][0]["changed"]:
        raise RuntimeError(f"Gate failed to retain the mismatch: {gate.stdout}")
    print("Codex: tb_incrementer measured 6, expected 5. FAIL retained by the RTL gate.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="rat-host-eval-") as directory:
        check("Codex", Path(directory).resolve())
