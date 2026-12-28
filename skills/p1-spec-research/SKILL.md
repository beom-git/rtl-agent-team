---
name: p1-spec-research
description: "Phase 1 spec research sequentially. Triggers: 'research', 'spec analysis', 'Phase 1', 'research team', 'parallel research'."
---

Turn the supplied specification or idea into requirements and I/O definitions for P2.
Answer standalone factual questions from the relevant reference. Use `domain-consult` for a requested expert or an unresolved domain interpretation.

## Prerequisites

None — this is the first phase entry point.
Specification documents should be available in `specs/` directory.

## Sequential

adopt_role(role="p1-research-orchestrator",
     prompt="Execute Phase 1 spec research. User input: <user request>")

## Output Artifacts

- `docs/phase-1-research/iron-requirements.json` — settled functional/performance requirements (REQ-F-*, REQ-P-*)
- `docs/phase-1-research/open-requirements.json` — research topics deferred to Phase 2 (OPEN-1-*)
- `docs/phase-1-research/io_definition.json` — I/O interface definitions
- Classification verification step confirms each requirement is tagged as either iron (acceptance_criteria defined) or open (research_needed).
