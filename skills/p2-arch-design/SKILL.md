---
name: p2-arch-design
description: "Phase 2 architecture sequentially. Use for 'architecture design', 'Phase 2', 'block design', 'arch team', 'parallel architecture'."
---

Apply `runtime/release-scope.md`. Derive applicable site checks from P1. Publish `metadata/physical-plan.json` with owner, tool, site inputs, acceptance and reason per check.

Apply `runtime/engineering-handoff.md`. Assign one primary group per P1 requirement, separate contributors and external assumptions. Check transaction ownership, issue interval, stalls and the limits of refC. Publish the numbered designer template and a separate `agent/handoff.md`. Record a distinct observation per review criterion.

For power work read `runtime/power-intent.md`. Record the control supply and owners in power-control.json. For a PPU/PCSM integration, distinguish the device Q/P interface from the technology-specific PCSM P-Channel. Do not require a local controller.


Apply `runtime/domain-contract.md`. Obtain clock sources and relations from `clock-architect`, independent release sequences from `reset-architect` and supply modes from `power-architect`. Persist the applicable domain maps. Reconcile gated clocks during reset and wake.


Read `skills/rat-init-project/templates/guides/rtl-guide.md` and `models-guide.md` beside it under RAT_ROOT.
Allocate every P1 ID in docs/02_ARCH/metadata/functional-groups.json. Define cohesive responsibilities, observable interfaces and a single writer per named state. Derive group names from this IP.

Design the block architecture and a runnable C reference model from P1 requirements.
Use `arch-review` for an existing architecture, `rat-dse` for requested design exploration,
or `ref-model` for the reference model alone.

## Prerequisites

Phase 1 completion required:
- `docs/01_SPEC/metadata/iron-requirements.json` must exist
- `docs/01_SPEC/metadata/open-requirements.json` (optional — absent if P1 had no open items)
- `docs/01_SPEC/metadata/io_definition.json` must exist

If prerequisites are missing: WARNING — recommend running `$p1-spec-research`.
Proceed with available artifacts — orchestrator will adapt scope.

## Sequential

adopt_role(role="p2-arch-orchestrator",
     prompt="Execute Phase 2 architecture design. With --resume, continue from docs/02_ARCH/ and reviews/phase-2-architecture/. User input: <user request>")

## Workflow Notes

- Open Resolution: resolve all OPEN-1-* items from Phase 1 `open-requirements.json`
- Compliance Check: verify REQ-A-* architecture requirements against P1 iron requirements
- Exit gate includes `open-resolved`, `compliance-pass`, and `ambiguity-pass`
