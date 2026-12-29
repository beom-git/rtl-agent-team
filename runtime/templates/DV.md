# {{project}} DV {{version}}

## 1. Plan and traceability

<!-- `requirement-tracer`, `test-plan-writer` — Requirements, points, oracles and pass criteria. -->
<!-- Cover every measured point. Include the counting unit, checker, run selection and oracle. A bin hit alone cannot establish correctness. -->
{{decision_and_evidence}}

| Point | Observations | Stimulus | Expected observation | Failure condition |
|---|---|---|---|---|
| {{key}} | {{value}} | {{detail}} | {{context}} | {{consequence}} |

## 2. Module and integration results

<!-- Tie each case to the selected runs. For each injected failure bind the original VCD and signature to its point. Inspect the first divergence and distinguish an expected error response. Link `testcases/index.md` after rendering. -->

<!-- `p5s-func-verify-orchestrator`, `p5s-integration-orchestrator` — Stimulus, configuration, seeds, mismatches and integration boundary. -->
{{decision_and_evidence}}

## 3. Coverage and specialist checks

<!-- `coverage-analyst` and applicable specialists — Show measured coverage and exclusions. Link lint, SVA/formal, CDC, protocol, performance, synthesis and code review results where run. -->
{{decision_and_evidence}}

## 4. Compliance and gaps

<!-- `p5-verify-orchestrator` — Reconcile `metadata/verification-tracker.json` and `metadata/judgment.json` with `reviews/phase-5-verify/final-compliance.md`. -->
<!-- Reconcile `metadata/release-status.json` with measurements and all required domain reviews. Link the release table in `testcases/index.md`. Block missing mandatory work. -->
{{decision_and_evidence}}
