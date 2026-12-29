---
name: rtl-p5b-silicon-validation
description: "Phase 5B silicon validation: synthesis, constraints, timing/CDC signoff posture, top integration checks. Run after P5A functional closure passes."
---

Apply `runtime/release-scope.md`. Validate the full release record against the P2 plan, P4 hashes and P5A and specialist evidence. Reject required deferrals and unqualified physical PASS.

For power work read `runtime/power-intent.md`. Run the selected power verification flow, check the observed control protocol, and retain actual evidence. Behavioral injection cannot satisfy native UPF or mapped checks.


Apply `runtime/domain-contract.md`. Read `domain-scope.json` and run all applicable CDC, RDC and power specialists during P5B. Require original results and independent review. Return topology defects to P2, protocol defects to P3 and binding defects to P4.


Delegate using the current host as described in `{rat_root}/runtime/model-selection.md`.

<Purpose>
Run silicon-readiness validation after functional closure PASS.
Focus: constraints, synthesis, CDC/STA signoff posture, and precise top integration checks.
</Purpose>

<Use_When>
- Functional closure has passed and silicon risk reduction is required
- Need block/top synthesis and timing-oriented validation
- Following split flow after `rtl-p5a-functional-closure` with explicit signoff-oriented stage separation
- Preferred replacement for legacy bundled `rtl-p5-verify` when teams adopt split P5A/P5B
</Use_When>

<Do_Not_Use_When>
- Functional closure has not passed
- You only need module-level quick checks
- Need one legacy bundled Phase-5 command for functional+silicon checks (use `rtl-p5-verify`)
</Do_Not_Use_When>

## Execution

adopt_role(role="p5b-silicon-validation-orchestrator",
     prompt="Execute Phase 5B silicon validation. User input: <user request>")

Do not perform work directly.
The orchestrator enforces signoff-oriented gates.
