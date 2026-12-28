# AXI4-Lite slave · P1–P6

This example implements four 32-bit read/write scratch registers behind an
8-bit local byte address. AW and W arrive independently. The slave holds
stalled responses, preserves unstrobed bytes and permits an independent
read alongside a write. A same-edge collision returns the previous value.

## Reproduce

Run from the source checkout on Linux or WSL with Python 3.9+, Bash, Git,
Make, GCC, SystemC 3.0.2, Verilator 5.024 and Yosys 0.49+10. SYSTEMC_HOME
defaults to /usr/local. The tested image is built from the repository Dockerfile.

```bash
docker build -t rtl-eda-tools docker/
out=$(mktemp -d /tmp/rat-axi.XXXXXX)
docker run --rm --network none --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$PWD:/src:ro" -v "$out:/out" -w /src rtl-eda-tools \
  python3 -B examples/axi4-lite/run.py /out/project
cat "$out/project/results/status.json"
```

With local tools, run `python3 examples/axi4-lite/run.py /tmp/new-axi-project`.
The output directory must be new and outside this checkout. Use a path
without spaces. Keep the same absolute project path when checking recorded
evidence again. For the container example, mount it at /out/project again.

The replay installs the framework, builds models, runs lint, synthesis,
simulation and bounded checks and replays the reviewed decisions. It
recomputes every gate. It does not call a model to produce new reviews.
`reviewed-files.json` pins the reviewed files. An edited design needs a new
review and affected measurements before updating those hashes. Use Codex in
the installed project for changes. The scripts keep local logs in the output
project. The source tree includes the [measurement summary](measurements.json).

## Handoffs

| Phase | Artifact | Entry | Handoff | Result |
|---|---|---:|---:|---|
| P1 | [Requirements](docs/phase-1-research/feature-coverage.md) | 1 | 29 | PASS |
| P2 | [Architecture](docs/phase-2-architecture/architecture.md) and [C11 model](refc/regs.c) | 5 | 33 | PASS |
| P3 | [Microarchitecture](docs/phase-3-uarch/axi_lite_regs.md) and [SystemC BFM](bfm/transactions.cpp) | 3 | 32 | PASS |
| P4 | [RTL](rtl/axi_lite_regs.sv) and [scoreboard](sim/tb_axi_lite_regs.cpp) | 3 | 20 | PASS |
| P5 | [Verification report](reviews/phase-5-verify/final-compliance.md) and [protocol assertions](formal/protocol.sv) | 7 | 32 | PASS |
| P6 | [Design note](reviews/phase-6-review/design-note.md) and [improvements](reviews/phase-6-review/improvements.md) | 14 | 45 | PASS |

The full gate evaluates 191 handoff checks, including repeated evidence
checks across phases. The separate skill gates check the same obligations.
The unit seed is 7. Regression seeds are 42, 123, 456, 789 and 1337.
The 12-step SAT bound covers the modeled control properties. No process-specific
timing, power, physical closure or exhaustive protocol certification is claimed.
