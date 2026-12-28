---
name: rtl-p5-verify
description: "Phase 5 legacy bundled verification sequentially. Triggers 'verify', 'Phase 5', 'verify team'. New flows: prefer split P5A/P5B."
---

Read `skills/rat-init-project/templates/guides/rtl-guide.md` and `models-guide.md` beside it under RAT_ROOT.
Verify group interfaces and side effects under stalls and reset. Check every P3 model contract with selected runtime points, including RAM collisions, latency, masks and CDC where applicable. Recheck changed bindings.

Run bundled P5 module, integration and final compliance checks. For a new split flow,
use `rtl-p5a-functional-closure` followed by `rtl-p5b-silicon-validation`.
For functional regression alone, use `rtl-p5s-func-verify`.

## Prerequisites

Phase 4 completion required:
- `rtl/**/*.sv` files must exist
- One of the following completion proofs must exist:
  - `reviews/phase-4-rtl/lint-report.md` (full `rtl-p4-implement` path)
  - `.rat/state/p4-state.json` with `gates.p4_exit.verdict` = `pass` (rapid `rtl-p4-rapid-impl` path)

If prerequisites are missing: WARNING — recommend running `$rtl-p4-rapid-impl`
or `$rtl-p4-implement`. Proceed with available artifacts — orchestrator will adapt scope.

## Sequential

adopt_role(role="p5-verify-orchestrator",
     prompt="Execute Phase 5 verification. User input: <user request>")

## Compliance Notes

- Verification must confirm all iron requirement `acceptance_criteria` are met.
  When structured acceptance_criteria (with ac_id) exist from P3, verification
  tracks compliance at the individual criterion level (ac_id granularity).
  When acceptance_criteria is in string-array format (P1/P2), verification
  operates at REQ level.
- Final compliance check compares test results against P1+P2+P3 `acceptance_criteria`
- The [simulation point contract](../../runtime/verification-points.md) links spec and refC selections to actual bin hits, assertion activations and oracle comparisons.
- Phase 5 PASS requires zero unmet iron requirements across all verification categories

## Output

- `reviews/phase-5-verify/` — reports for applicable verification categories (lint, formal, CDC, protocol, functional, coverage, performance, synthesis, code review)
- `reviews/phase-5-verify/final-compliance.md` — overall PASS/FAIL verdict with requirement traceability
