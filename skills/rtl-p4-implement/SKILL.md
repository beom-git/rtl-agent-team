---
name: rtl-p4-implement
description: "Phase 4 RTL from uarch with lint, review, and unit tests. sequentially. Use for 'implement RTL', 'write RTL', 'Phase 4 team'."
---

Apply `runtime/release-scope.md`. After generic synthesis regenerate and inspect [implementation inputs](metadata/physical-inputs.json). Link this inventory from RTL. Review changes to constraints and power intent.

Apply `runtime/engineering-handoff.md`. Compare P3 ports, reset rules and actual RTL connectivity. Link unit tests, synthesis and executable assertion checks. Reject unexplained differences and duplicate power strategies. Publish the numbered designer template and a separate `agent/handoff.md`. Record a distinct observation per review criterion.

For power work read `runtime/power-intent.md`. Check both logical endpoints and UPF controls before insertion. Inspect any explicit-cell exception and reject duplicate insertion. Exclude simulation-only power models from all design filelists.


Apply `runtime/domain-contract.md`. Bind each planned path to active RTL or model instances and pins in `domain-implementation.json`. Obtain scoped UPF from `power-intent-designer` when needed. Resolve constraints and activity inputs. Preliminary structural checks remain open for P5.


Read `skills/rat-init-project/templates/guides/rtl-guide.md` and `models-guide.md` beside it under RAT_ROOT.
Build the IP-prefixed top package, wiring wrapper, group directories and generic models from the P3 plan. Isolate each independent SRAM behind a fixed wrapper in models/rams. Compile shared sources once via rtl/filelist_top.f.

Implement the requested modules from the P3 microarchitecture. Use
`rtl-p4s-bugfix` for a single bug and `rtl-p4-rapid-impl` for a rapid sanity check.

## Prerequisites

Phase 3 completion required:
- At least one μArch spec in `docs/03_uARCH/` must exist

If prerequisite is missing: WARNING — recommend running `$rtl-p3-uarch-design`.
Proceed with available artifacts — orchestrator will adapt scope.

## Sequential

adopt_role(role="p4-implement-orchestrator",
     prompt="Execute Phase 4 RTL implementation. User input: <user request>")

## Compliance Notes

Derive module test expectations from the uArch spec. At handoff, trace lint, functional
unit results, synthesizability and applicable integration checks to P1–P3 iron requirements.

## Output

- `rtl/<ip>_top_{pkg,wrapper}.sv`, `rtl/<group>/*.sv` and `rtl/filelist_top.f`
- Only the declared generic resources in `models/{cells,rams,modules}/` and their filelist
- `sim/*/tb_*.sv` — per-module unit test testbenches
- `docs/04_RTL/` — Stream B design documents and implementation summary
- `reviews/phase-4-rtl/` — lint reports, code review reports, and gate results
