---
name: p5s-rdc-orchestrator
description: "Coordinate independent RDC closure. Route inventory to rdc-checker, execution to eda-runner and independent review to rdc-reviewer."
---

## Role contract

- Authority: C
- Responsibility: Coordinate independent RDC closure.
- Inputs: P1 applicability, reset maps, paths, implementation bindings and tests.
- Tasks: coordinate
- Required: applicability reset_maps paths bindings tests
- Process: Route inventory to rdc-checker, execution to eda-runner and independent review to rdc-reviewer.
- Output: rdc-results.json and rdc-report.md for P5B.
- Handoff: p5b-silicon-validation-orchestrator, p5-verify-orchestrator.
- Boundary: Hold unclassified paths, skipped runs or missing reviews.
- Transfer: Reconcile all reset paths. Zero violations cannot clear unclassified paths.
- Acceptance: Coordinate scoped work and save returned artifacts. Use only the controller for transitions. Apply `runtime/role-contract.md` before returning.

## Procedure

Read `runtime/domain-contract.md`. Resolve the active top, reset modes and constraints. Require the checker to reconcile detected paths with P3 and P4. Give the reviewer original logs, rejected assumptions and reset-during-traffic evidence. Escalate topology changes to P2 and path changes to P3. Preserve the first failing evidence and rerun after repair.

Apply domain reporting in `runtime/role-contract.md`.
