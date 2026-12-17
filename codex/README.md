# RTL Agent Team on Codex

The fork's `main` tracks `babyworm/main`. Codex changes live under `codex/` on
`develop`. Merge upstream updates through `main`, then rerun the starter smoke
test on `develop`. Both hosts use the same starter RTL, lint and simulation
runners, and simulation evidence format.

## Load the upstream plugin

In a local Codex CLI session, register this checkout as a marketplace and install
the existing plugin. Start Codex from the RTL project's directory.

```sh
codex plugin marketplace add "$RAT_CHECKOUT"
codex plugin add rtl-agent-team@rtl-agent-marketplace
```

The marketplace already provides `rat-init-project`, `rtl-lint-check`, and the
phase skills. Hook discovery and trust are handled by Codex. The smoke test
checks the runner output and recorded evidence directly.

## Run the starter smoke test

Copy the `.agents/skills/rat-codex/` folder from this directory into
`<rtl-project>/.agents/skills/` to discover it in an existing project, then invoke
`$rat-codex`. Give it the checkout path and a new output directory. The runner
creates a separate starter project under that output directory.

The same runner can be used directly on Linux or in WSL. Set `RAT_CHECKOUT` to
the absolute checkout path in the execution environment first.

```sh
run_parent=$(mktemp -d /tmp/rat-codex.XXXXXX)
python3 "$RAT_CHECKOUT/codex/.agents/skills/rat-codex/scripts/smoke.py" \
  "$RAT_CHECKOUT" "$run_parent/run"
```

Use Python 3.9+, Bash, GNU Make, and Verilator with a compatible C++ compiler.
Verilator's timed testbench can require a compiler with C++20 coroutine support.
If the Verilator build omits the C++ standard flag, use a compatible toolchain
with `CXXFLAGS=-std=c++20` in the run environment.
Use an output path made from ordinary ASCII path components without spaces, as
required by the upstream lint wrapper.

The runner checks the exit code of the Verilator lint wrapper directly. The
upstream `make lint` target continues after errors from individual tools.
Simulation uses `make sim_example PREF_SIM=verilator` and the upstream
self-checking testbench. Read `result.json` for step exit codes, log locations,
and the simulation evidence path. The runner returns a nonzero exit code if a
step fails or the evidence does not establish a fresh PASS.

## Verified baseline

Upstream commit `5ca2465ba6afcd2f94a8426d6fedbcb8b85b5bae` was checked with
Codex CLI 0.177.4 and Verilator 5.045 with GCC 14.2.1 on Rocky Linux 8 under
WSL. Verilator lint reported zero errors and warnings across nine source files.
The SRAM testbench printed `RAT_SIM_PASS` and the runner recorded a fresh
`PASS` for `tb_top_module`.
