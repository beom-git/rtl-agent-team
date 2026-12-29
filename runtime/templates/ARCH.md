# {{project}} ARCH {{version}}

## 1. Partition and interfaces

<!-- Own every bundle direction, sampling domain and transfer condition. Challenge one return path against both endpoint responsibilities. Link `figures/interfaces.md` after rendering. -->

<!-- `arch-designer` — Block responsibilities, boundaries and upstream IDs in `architecture.md`. -->
{{decision_and_evidence}}

## 2. Data and control flow

<!-- `arch-designer` — Data movement, arbitration, buffering, ordering and tradeoffs. -->
<!-- Compare credible alternatives using the same load, ownership boundary and ordering rule. State the decision reversal condition. -->
{{decision_and_evidence}}

| P1 ID | Selected design | Alternative | Deciding constraint | Accepted cost |
|---|---|---|---|---|
| {{key}} | {{value}} | {{detail}} | {{context}} | {{consequence}} |

## 3. Resource and performance budgets

<!-- `arch-designer` — Storage, bandwidth and assumptions in `metadata/bandwidth_report.json`. Consult `clock-architect` for clock-domain choices. -->
{{decision_and_evidence}}

## 4. Reference model

<!-- `ref-model-dev` — Model API, precision, supported behavior, limitations and self-test in `refc/`. -->
<!-- Derive applicable site checks from P1. Publish `metadata/physical-plan.json` with owner, tool, site inputs, acceptance and reason per check. -->
{{decision_and_evidence}}
