# {{project}} RTL {{version}}

## 1. Source and hierarchy

<!-- `rtl-coder` — Top, files, parameters, instances and build entry in `rtl/` and `module-descriptions.md`. -->
{{decision_and_evidence}}

## 2. Implementation mapping

<!-- Account for registered updates, enables, combinational cones and bypasses per module. Check RTL names and distinguish a path to inspect from STA evidence. Link `modules/<name>.md` after rendering. -->

<!-- `rtl-coder` — Map uARCH decisions to actual logic. Link module notes and explain deviations. -->
<!-- Cover every P3 module and a real port. Explain inference, optimization or a warning with the final synthesis log and its technology limits. -->
{{decision_and_evidence}}

| Module | Port | Implemented behavior | Cells | Interpretation |
|---|---|---|---|---|
| {{key}} | {{value}} | {{detail}} | {{context}} | {{consequence}} |

## 3. Lint and unit tests

<!-- `lint-checker`, `p4s-unit-test-orchestrator` — Lint scope, unit stimulus, oracle and results in `sim/**/*_unit_results.json`. -->
{{decision_and_evidence}}

## 4. Verification handoff

<!-- `p4-implement-orchestrator` — Link the three `stream-b-*.md` files for assertion, CDC and testbench work. Identify remaining P5 checks. -->
<!-- After generic synthesis regenerate and inspect [implementation inputs](metadata/physical-inputs.json). Link this inventory from RTL. Review changes to constraints and power intent. -->
{{decision_and_evidence}}
