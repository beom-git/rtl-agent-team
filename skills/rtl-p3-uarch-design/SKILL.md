---
name: rtl-p3-uarch-design
description: "Phase 3 uArch sequentially: clock domains, FSM/SRAM, BFM. Use for 'uarch', 'microarchitecture', 'Phase 3', 'uarch team'."
---

Apply `runtime/release-scope.md`. Reconcile launch and capture edges, reset release and power sequencing with the P2 site plan. Identify the physical assumptions outside cycle-model evidence.

Apply `runtime/engineering-handoff.md`. Require per-module port declarations, state updates, priorities and edge timing. Freeze timing vectors independently of the BFM. Reject a comparator that accepts a latency perturbation. Publish the numbered designer template and a separate `agent/handoff.md`. Record a distinct observation per review criterion.

For power work read `runtime/power-intent.md`. Specify per-path insertion ownership and clamp requirements. Define refusal, outstanding work, safe timeout and wake order. Keep UPF-inserted cells out of the synthesizable module plan.


Apply `runtime/domain-contract.md`. Assign stable path IDs in the applicable crossing inventories. For each path record the endpoint pair, protection, test and constraints. Show partial reset and power sequencing in the timing section. Link planned simulation point IDs.


Read `skills/rat-init-project/templates/guides/rtl-guide.md` and `models-guide.md` beside it under RAT_ROOT.
Keep P2 group boundaries. Record each module, split rationale, interface, timing and generic model contracts in docs/03_uARCH/metadata/module-plan.json. Plan measured assertions or scoreboards for each replaceable resource.

Translate the accepted P2 architecture into implementable module specifications
and validate the BFM against the C reference model. Use `bfm-develop` for BFM-only work.

## Prerequisites

Phase 2 completion required:
- `docs/02_ARCH/agent/architecture.md` must exist
- `refc/` directory with C reference model must exist

If prerequisites are missing: WARNING — recommend running `$p2-arch-design`.
Proceed with available artifacts — orchestrator will adapt scope.

## Sequential

adopt_role(role="p3-uarch-orchestrator",
     prompt="Execute Phase 3 uArch design. User input: <user request>")

## Workflow Notes

- Open Resolution: resolve all OPEN-2-* items from Phase 2 `open-requirements.json`
- Zero-Opens Invariant: no unresolved OPEN-* items may pass to Phase 4
- Compliance Check: verify REQ-U-* uarch requirements against P1+P2 iron requirements
- Exit gate includes `open-resolved`, `zero-remaining-opens`, `compliance-pass`, and `ambiguity-pass`

At handoff, each iron REQ-U-* needs observable `acceptance_criteria` for the
phase gate. Legacy criteria without `ac_id` retain requirement-level traceability.
Report any Critical/High P1 REQ-F-* or P2 REQ-A-* missing a downstream `traces_to`
link as an advisory. Record the rationale for intentional omissions.
