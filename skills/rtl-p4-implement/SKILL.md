---
name: rtl-p4-implement
description: "Phase 4 RTL from uarch with lint, review, and unit tests. sequentially. Use for 'implement RTL', 'write RTL', 'Phase 4 team'."
---

Implement the requested modules from the P3 microarchitecture. Use
`rtl-p4s-bugfix` for a single bug and `rtl-p4-rapid-impl` for a rapid sanity check.

## Prerequisites

Phase 3 completion required:
- At least one μArch spec in `docs/phase-3-uarch/` must exist

If prerequisite is missing: WARNING — recommend running `$rtl-p3-uarch-design`.
Proceed with available artifacts — orchestrator will adapt scope.

## Sequential

adopt_role(role="p4-implement-orchestrator",
     prompt="Execute Phase 4 RTL implementation. User input: <user request>")

## Compliance Notes

Derive module test expectations from the uArch spec. At handoff, trace lint, functional
unit results, synthesizability and applicable integration checks to P1–P3 iron requirements.

## Output

- `rtl/*/*.sv` — lint-clean SystemVerilog modules
- `sim/*/tb_*.sv` — per-module unit test testbenches
- `docs/phase-4-rtl/` — Stream B design documents and implementation summary
- `reviews/phase-4-rtl/` — lint reports, code review reports, and gate results
