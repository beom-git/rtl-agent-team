---
name: p1-spec-research
description: "Phase 1 spec research sequentially. Triggers: 'research', 'spec analysis', 'Phase 1', 'research team', 'parallel research'."
---

Apply `runtime/release-scope.md`. Record `required_physical` in `metadata/domain-scope.json`. Trace customer obligations and project minima before deciding whether site work can be deferred.

Apply `runtime/engineering-handoff.md`. Compare every binding source clause against observable triggers and separate ACs for ordering, reset edges, exceptions and recovery. Return gaps before allocation. Publish the numbered designer template and a separate `agent/handoff.md`. Record a distinct observation per review criterion.

For power work read `runtime/power-intent.md`. Declare power intent, controller boundary and required verification level in SPEC. Ask who owns quiescence, supplies, sequencing and retention before choosing the scope.


Apply `runtime/domain-contract.md`. Classify clock, reset, power intent and budget independently in `domain-scope.json`. Trace external asynchronous inputs, warm resets and supply modes to the specification. Resolve unknown scope before release.


Read `skills/rat-init-project/templates/guides/rtl-guide.md` and `models-guide.md` beside it under RAT_ROOT.
Capture target, portability and clock, reset and storage constraints in the implementation_constraints string of docs/01_SPEC/metadata/judgment.json. Distinguish unspecified constraints from requirements.

Turn the supplied specification or idea into requirements and I/O definitions for P2.
Answer standalone factual questions from the relevant reference. Use `domain-consult` for a requested expert or an unresolved domain interpretation.

Read the project input from `specs/original/` when supplied.

## Sequential

adopt_role(role="p1-research-orchestrator",
     prompt="Execute Phase 1 spec research. User input: <user request>")

## Output Artifacts

Write `docs/01_SPEC/<project>_SPEC_v<version>.md` around externally observable
requirements, interfaces, and timing. Include a register map and error behavior
when applicable. Keep requirement IDs beside the behavior they identify. Link
the trace table. Leave implementation choices to ARCH and uARCH, test procedures
to DV, and approval records to REVIEW.

- `docs/01_SPEC/metadata/iron-requirements.json` — settled functional/performance requirements (REQ-F-*, REQ-P-*)
- `docs/01_SPEC/metadata/open-requirements.json` — research topics deferred to Phase 2 (OPEN-1-*)
- `docs/01_SPEC/metadata/io_definition.json` — I/O interface definitions
- Classification verification step confirms each requirement is tagged as either iron (acceptance_criteria defined) or open (research_needed).
