---
name: p2-arch-design
description: "Phase 2 architecture sequentially. Use for 'architecture design', 'Phase 2', 'block design', 'arch team', 'parallel architecture'."
---

Design the block architecture and a runnable C reference model from P1 requirements.
Use `arch-review` for an existing architecture, `rat-dse` for requested design exploration,
or `ref-model` for the reference model alone.

## Prerequisites

Phase 1 completion required:
- `docs/phase-1-research/iron-requirements.json` must exist
- `docs/phase-1-research/open-requirements.json` (optional — absent if P1 had no open items)
- `docs/phase-1-research/io_definition.json` must exist

If prerequisites are missing: WARNING — recommend running `$p1-spec-research`.
Proceed with available artifacts — orchestrator will adapt scope.

## Sequential

adopt_role(role="p2-arch-orchestrator",
     prompt="Execute Phase 2 architecture design. With --resume, continue from docs/phase-2-architecture/ and reviews/phase-2-architecture/. User input: <user request>")

## Workflow Notes

- Open Resolution: resolve all OPEN-1-* items from Phase 1 `open-requirements.json`
- Compliance Check: verify REQ-A-* architecture requirements against P1 iron requirements
- Exit gate includes `open-resolved`, `compliance-pass`, and `ambiguity-pass`
