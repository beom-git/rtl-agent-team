# Design Documentation

## Phase documents

Follow `runtime/release-scope.md` in RAT_ROOT for required_physical, the P2 physical plan,
P3 timing assumptions, P4 input hashes and P5/P6 release tables. State the scope of approval.

For P2–P6 run `python3 "$RAT_ROOT/scripts/render_details.py" --root . --phase N` before review.
Use the chapter tables in `runtime/templates/` under RAT_ROOT. Check the first table in each designated chapter against `runtime/engineering-handoff.md` before publishing.
Use one folder per phase. Save the main document as `<project>_<type>_v<version>.md`.
Keep the existing handoff artifacts beside it and link to them. Write each phase's
JSON directly under its `metadata/` directory. Keep non-JSON source data in `data/`.
Store original input in `specs/original/`, decisions in `docs/decisions/` and review
evidence under `reviews/`. Keep executable inputs, run logs and controller state in
their existing locations, including `sim/verification-points.json` and `.rat/`.

| Phase | Directory | Type | Additional folders |
|---|---|---|---|
| P1 | docs/01_SPEC | SPEC | figures, tables |
| P2 | docs/02_ARCH | ARCH | figures, tables |
| P3 | docs/03_uARCH | uARCH | modules, figures, timing |
| P4 | docs/04_RTL | RTL | modules, figures |
| P5 | docs/05_DV | DV | testcases, coverage, waveforms |
| P6 | docs/06_REVIEW | REVIEW | figures |

Keep each main document specific to its phase. Omit empty sections, repeated
summaries and administrative checklists. Link detailed evidence instead of
copying it. Use the paths in `phase-registry.json` for all gate inputs.

## Two readers in one phase folder

Use `runtime/templates/<type>.md` from the installed framework for the reader.
Localize the headings, retain their numbers and add a concrete design decision
and local evidence link in each chapter. Keep detailed module notes, diagrams
and timing under their original folders. Put internal handoff Markdown in
`agent/`, including `handoff.md` per `runtime/templates/handoff.md`, the
coverage inventory, architecture working notes and Stream B files. In this
guide bare internal filenames resolve under `agent/`. Keep the original
review verdicts in `reviews/`. See `runtime/engineering-handoff.md`.

## Chapter ownership

The phase owner in `phase-registry.json` assembles the main document from the
listed roles' work, checks upstream IDs and links the original evidence. These
are responsibilities within the existing workflow. Use the roles selected for
the job. Do not start extra agents or claim that a reviewer signed off by name.

Use the numbered topics below as headings in the project's language. Keep the numbered headings. Explain inapplicable topics using design constraints. Keep required handoff
artifacts even when a topic needs only one sentence. Each requirement has one
source. Link downstream decisions and results by ID instead of restating it.

### P1 SPEC

`p1-research-orchestrator` hands a testable external contract to P2 and DV. Capture target, portability and clock, reset and storage constraints in the implementation_constraints string of docs/01_SPEC/metadata/judgment.json. Distinguish unspecified constraints from requirements.

| Chapter | Responsible role | Content and evidence |
|---|---|---|
| 1. Scope and system boundary | `spec-analyst` | Input clauses, supported functions, external responsibilities. Use `goal-clarifier` for a material ambiguity. |
| 2. Functional requirements | `spec-analyst` | Observable triggers, responses, exceptions and IDs in `metadata/iron-requirements.json`. Record unresolved choices separately in `metadata/open-requirements.json`. |
| 3. Interfaces and reset | `spec-analyst` | Ports, protocols, clocks and reset behavior from `metadata/io_definition.json`. |
| 4. Programming or data model | `spec-analyst` | Registers, formats, side effects and invalid inputs where applicable. |
| 5. Timing and performance | `spec-analyst` | External latency, throughput, assumptions and examples from `metadata/timing_constraints.json`. |

`rtl-architect` checks the feature inventory and `feature-coverage.md` against
the inputs. Record the review in `reviews/phase-1-research/research-review.md`.

### P2 ARCH

`p2-arch-orchestrator` allocates P1 requirements to blocks and hands P3 an
architecture and a runnable reference. Allocate every P1 ID in docs/02_ARCH/metadata/functional-groups.json. Define cohesive responsibilities, observable interfaces and a single writer per named state. Derive group names from this IP.

| Chapter | Responsible role | Content and evidence |
|---|---|---|
| 1. Partition and interfaces | `arch-designer` | Block responsibilities, boundaries and upstream IDs in `architecture.md`. |
| 2. Data and control flow | `arch-designer` | Data movement, arbitration, buffering, ordering and tradeoffs. |
| 3. Resource and performance budgets | `arch-designer` | Storage, bandwidth and assumptions in `metadata/bandwidth_report.json`. Consult `clock-architect` for clock-domain choices. |
| 4. Reference model | `ref-model-dev` | Model API, precision, supported behavior, limitations and self-test in `refc/`. |

`rtl-architect` coordinates architecture review. `ref-model-dev` checks model
consistency and `ref-model-reviewer` reviews new or substantially changed models.
Link `reviews/phase-2-architecture/architecture-review.md`.

### P3 uARCH

`p3-uarch-orchestrator` specifies cycle behavior for P4 and records the initial
verification points in `sim/verification-points.json`. Keep P2 group boundaries. Record each module, split rationale, interface, timing and generic model contracts in docs/03_uARCH/metadata/module-plan.json. Plan measured assertions or scoreboards for each replaceable resource.

| Chapter | Responsible role | Content and evidence |
|---|---|---|
| 1. Module contracts | `uarch-designer` | Interfaces, widths, ownership and REQ-U mapping in `modules/*.md`. |
| 2. Datapath and control | `uarch-designer` | Storage, state transitions, pipeline stages, backpressure and hazards. |
| 3. Cycle timing and domains | `uarch-designer` | Edge ordering, reset priority, clock domains and protocol assignments. |
| 4. BFM validation | `bfm-dev` | Build, reference comparison and observed latency or interface logs from `bfm/`. |

`rtl-architect` coordinates the review with `timing-advisor`, `ref-model-dev`
and `bfm-dev`. Record assumptions and gaps in `reviews/phase-3-uarch/uarch-review.md`.

### P4 RTL

`p4-implement-orchestrator` hands P5 the implemented design and its unit evidence. Build the IP-prefixed top package, wiring wrapper, group directories and generic models from the P3 plan. Isolate each independent SRAM behind a fixed wrapper in models/rams. Compile shared sources once via rtl/filelist_top.f.

| Chapter | Responsible role | Content and evidence |
|---|---|---|
| 1. Source and hierarchy | `rtl-coder` | Top, files, parameters, instances and build entry in `rtl/` and `module-descriptions.md`. |
| 2. Implementation mapping | `rtl-coder` | Map uARCH decisions to actual logic. Link module notes and explain deviations. |
| 3. Lint and unit tests | `lint-checker`, `p4s-unit-test-orchestrator` | Lint scope, unit stimulus, oracle and results in `sim/**/*_unit_results.json`. |
| 4. Verification handoff | `p4-implement-orchestrator` | Link the three `stream-b-*.md` files for assertion, CDC and testbench work. Identify remaining P5 checks. |

`rtl-critic` reviews implementation quality. Use `test-plan-writer` for stimulus
refinement and `equivalence-checker` for refactors when applicable.

### P5 DV

`p5-verify-orchestrator` consolidates module, top-level and final compliance
evidence. Include only applicable verification categories and distinguish
planned, measured, waived and unverified items. Verify group interfaces and side effects under stalls and reset. Check every P3 model contract with selected runtime points, including RAM collisions, latency, masks and CDC where applicable. Recheck changed bindings.

| Chapter | Responsible role | Content and evidence |
|---|---|---|
| 1. Plan and traceability | `requirement-tracer`, `test-plan-writer` | Requirements, points, oracles and pass criteria. |
| 2. Module and integration results | `p5s-func-verify-orchestrator`, `p5s-integration-orchestrator` | Stimulus, configuration, seeds, mismatches and integration boundary. |
| 3. Coverage and specialist checks | `coverage-analyst` and applicable specialists | Show measured coverage and exclusions. Link lint, SVA/formal, CDC, protocol, performance, synthesis and code review results where run. |
| 4. Compliance and gaps | `p5-verify-orchestrator` | Reconcile `metadata/verification-tracker.json` and `metadata/judgment.json` with `reviews/phase-5-verify/final-compliance.md`. |

Return implementation failures to P4 and microarchitecture failures to P3.
Separate functional closure from physical sign-off.

### P6 REVIEW

`p6-review-orchestrator` reconciles the first two reviews at CC1, then checks
the design note and improvements against them at CC2. Link the four distinct
artifacts under `reviews/phase-6-review/`. Trace requirements, state owners and module contracts to the released hierarchy and filelists. Review replacement boundaries, runtime evidence and unverified mapping assumptions in design-review.md.

| Chapter | Responsible role | Content and evidence |
|---|---|---|
| 1. Code quality | `code-quality-reviewer` | Findings, severity and disposition from `code-review.md`. |
| 2. Design quality | `design-quality-reviewer` | Architectural compliance, evidence limits and residual risks from `design-review.md`. |
| 3. Design note | `design-note-writer` | Integration and usage decisions in `design-note*.md`. |
| 4. Improvements | `improvement-analyst` | Prioritized follow-up and affected phase in `improvements.md`. |
| 5. Review decision | `p6-review-orchestrator` | CC1 and CC2 outcomes, blocking issues and the exact reviewed scope. |

Keep each original review and its verdict intact. Record user approval only
when explicitly provided.

## Handoff checks

One active version per phase is required. With multiple versions select the
exact filename in rat_config.json under `active_documents` by phase number
as a string. Use numeric version components. Check all local links. A merged
chapter still needs the decisions and evidence of its constituent roles.
Explain material non-applicability. No minimum page or heading count applies.

- For structured ACs in P1 and P3, use `| REQ ID | trigger | expected result |`
  or a sentence with separate trigger and result clauses. Cite the AC IDs
  beside the behavior for other prose formats. Keep the
  stimulus and observable result clear in the project language. Confirm that
  the next role can derive the test without access to a reference solution.
- P1 cites each functional requirement ID with the observable outcome in the
  same paragraph or table row. The architecture owner checks trigger, result
  and source. Keep a short explanation even when a detailed table is linked.
- P2 embeds a Mermaid or D2 diagram in ARCH or architecture.md, or links a
  local PNG, JPEG, WebP or SVG with Markdown image syntax. Include an actual
  connection in inline graphs. Check actual data paths against the figure.
- P3 lists each module's REQ-U IDs in `requirements` in module-plan.json
  and explains each ID in `modules/<name>.md` with its event and result. Explain partition rationale,
  clock/reset domains, protocols, scheduling, resources and state, timing
  including stalls and collisions, and signal names where applicable.
- P4 records `metadata/synthesis.json` keyed by every P3 module. Provide
  run_id, method, verdict, project-relative log and sha256 from scripts/run_synthesis.py. Cite the reached module
  in the log. Verify actual reachability in the tool output, not just a
  mention in a command. Retain untested targets as gaps.
- P5 records a list of features in `metadata/verification-tracker.json`.
  Each verified P3 AC must occur in `ac_ids` with its owning requirement
  in `req_ids` and a PASS status. Include the measured table from
  `scripts/trace_audit.py --root .` in traceability-audit.md. Follow the
  non-simulation evidence rules in `runtime/role-contract.md` and record
  the reviewer's verdict separately from the generated measurements.
- P6 stores CC1 and CC2 in `metadata/consistency.json` per
  `runtime/role-contract.md`. Never edit the original verdicts to agree.

## Evidence and figures

Resolve material conflicts with the owning phase before changing downstream
expectations. Link detailed tables, test logs and decision records. Keep a
phase summary when the context manifest requires one. Use `.rat/scratch/` for
temporary work. Keep editable figure sources beside rendered figures. Label
waveforms as examples or measured traces and specify the sampling edge.

<!-- rat-version: 1.10.0 -->

## Clock, reset and power evidence

Follow `.rat/framework/runtime/domain-contract.md`. In the existing phase chapters
record scope in SPEC, maps in ARCH, crossing policies and timing in uARCH, bindings
in RTL, measured runs in DV and release disposition in REVIEW. Store JSON only in
the corresponding `metadata/` directory. Use the P1 scope to select later artifacts.
