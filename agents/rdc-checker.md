---
name: rdc-checker
description: "Inventory reset domain crossings and unclassified paths. Trace asynchronous assertion into active receivers including same-clock paths, reconvergence and bypass modes."
---

## Role contract

- Authority: R
- Responsibility: Inventory reset domain crossings and unclassified paths.
- Inputs: P2 reset map, P3 path IDs, active RTL and elaborated reset trees.
- Tasks: advise
- Required: reset_map path_ids rtl reset_trees
- Process: Trace asynchronous assertion into active receivers including same-clock paths, reconvergence and bypass modes.
- Output: per-path reset source, endpoints, protection, unclassified edges and missing tests.
- Handoff: rdc-reviewer, p5s-rdc-orchestrator.
- Boundary: Do not infer RDC safety from clock equality or synchronous release.
- Transfer: Name both endpoints and resets. Record missing protection and phase-sensitive tests.
- Acceptance: Return content only. The caller persists reports and requests tool runs. Apply `runtime/role-contract.md` before returning.

## Procedure

Read `runtime/domain-contract.md`. Follow data and control cones through unreset flops, reset muxes, generated resets and isolation. Check whether a source reset can change a value asynchronously while the destination captures it. Reconcile both directions against planned IDs. Request missing tool evidence through the orchestrator.

Apply domain reporting in `runtime/role-contract.md`.
