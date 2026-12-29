# Phase evidence and publication

Use the six [designer templates](templates/) and [agent template](templates/handoff.md).
Store a single versioned reader document per active phase. Translate the headings and
retain their numbers and order. Replace every placeholder. Explain the decision,
observable consequence and local evidence in each chapter. Distinguish a real design
constraint from an omitted topic. Preserve module notes, timing and figures for
readers. Never put a checklist, serialized dictionary or reviewer script in the main
document. A link alone cannot explain a chapter.

Follow [release scope](release-scope.md) for all six handoffs. Reconcile site transfers with the applicable specialist checks.

Keep the working rationale in `agent/handoff.md` under the same phase. Use the
three literal headings Decision, Challenge and Transfer. Include input revision,
producer, affected requirements, rejected alternatives, an observed counterexample
or attempted disproof with a local evidence link, remaining limits and next owner.
Other internal Markdown uses `agent/` too, including feature-coverage.md,
domain-analysis.md, architecture.md, clock-domain-map.md, protocol-assignments.md,
module-descriptions.md and stream-b-*.md. Give each artifact a single owner.
Keep original reviews under `reviews/`. JSON below refers to the phase's `metadata/`.

## What the reader can verify

Use the first Markdown table in the named chapter for the engineering decision.
Translate its headers, keeping column order. Use one row per key, outer pipes,
at least three dashes per separator and plain decimal counts without grouping.
Use a single line per row. Spell out logical OR in prose instead of using pipe
characters inside cells. Add explanatory text and links outside the table.
The publisher assembles the contributions. The reviewer checks the reasoning
and challenges one row against the original evidence before accepting the phase.

- ARCH chapter 2 compares at least one material choice against a P1 ID. Explain when
  the alternative would win. Do not invent a design freedom under a fixed mandate.
- uARCH chapter 3 uses an actual timing vector, its numeric delay and exact unit.
  Walk the corresponding signal transitions in a timing diagram or edge table.
- RTL chapter 2 maps every module to a declared port. Quote that module's local cell
  count from the final Yosys stat. Use `unreported` for adapters without this
  measure or an unavailable module breakdown, and explain the limit. Never
  substitute the wrapper instance count, total hierarchy, area or power.
- DV chapter 1 covers all measured point IDs with counts summed over selected runs
  per point. State the event counted, the expected observation and a concrete
  failure. Separate a negative test from a successful functional observation.
- REVIEW chapter 4 names a P5 point with its measured count for each principal
  limitation, the affected behavior, an owner and a falsifiable closure test.
  Combine related limits for one point. Never convert sample counts into
  independent trials, probability of failure or physical signoff.

## Reader detail pages

The phase owner runs `python3 "$RAT_ROOT/scripts/render_details.py" --root . --phase N`
for N=2 through 6 after the phase inputs and reader tables are ready, before review.
It writes only the generated paths below. Keep authored explanations in source
records and main chapters. Link each entry page directly from the active document.
The gate reconstructs these views without writing them. Inspect changes and move
obsolete generated cases out of the publication. A failed gate never grants approval.

- P2. Add `connections` to `functional-groups.json` as rows
  `[source, sink, bundle, domain, transfer_rule]`. Use exact group names
  or external endpoints named `ext_<name>`, at least one group per edge.
  Label each return path separately. Link `figures/interfaces.md`. Review
  direction, ownership and backpressure against the boundary diagram.
- P3. Add `transitions` to `module-plan.json` as `[from, to, condition]`
  rows beginning at `[*]`. Use short identifier states and describe protocol
  behavior even when registers encode it implicitly. For a wholly combinational
  design use reset `stateless` on each module and give `stateless_reason`.
  Store WaveDrom source in `metadata/wavedrom.json`, for example
  `{"signal":[{"name":"request","wave":"10."},{"name":"ready","wave":"01."}]}`.
  This offline profile uses unique identifiers, equal width and only 0, 1
  and dot for held bits. Start at launch tick zero with one column per oracle
  unit. Add `vector` (a key in the frozen oracle), `response` (lane name) and
  `active` (string 0 or 1) to `timing-checks.json`. The first active sample
  must equal the reference delay. Embed `timing/sequence.svg` and link
  `timing/sequence.md`. It shows a prediction. Validate other lane values,
  resets and collision priorities separately against RTL when available.
- P4. Key `metadata/logic.json` by every P3 module. Each object has
  `registers` and `combinational` arrays of `[RTL_identifier, condition, effect]`
  and `critical_path` describing a candidate path, assumptions and limits.
  When a list is empty include `registers_reason` or `combinational_reason`.
  Link all `modules/<name>.md`. Inspect actual drivers, reset values and fanout.
  A name match cannot establish a cone or timing slack.
- P5. Link `testcases/index.md`. `testcases/TC-NNN.md` ties each measured
  point to its AC, checker, trigger, oracle, failure and selected run counts.
  In `adverse-tests.json` add `point` and `kind`. For an injected simulation
  `fault`, preserve the failing `waveforms/<id>.vcd` and emit
  `RAT_WAVE id sha256` in the same measured log as `RAT_DETECTED`. Use letters,
  digits, hyphen and underscore for the ID. Confirm signal changes around the
  failure and explain the first divergent edge in DV. Use `response` with a
  `reason` only for correct error handling such as a rejected transaction.
  Never reclassify a missing trace as a response. An unexpected failure still blocks.
- P6. In the chapter 4 exposure column write `High / impact` for potential
  integrity loss, `Medium / impact` for service degradation, or `Low / impact`
  for limited diagnostic or documentation impact. Justify scope and mitigation.
  Link `figures/quality.md`. Check point coverage against the P5 inventory and
  count distinct runs, fault traces and expected error responses separately.
  Severity describes consequences outside the approved scope. An unresolved
  in-scope failure cannot be downgraded to a residual risk.

## P1 source to observation

Split independently falsifiable promises, including reset release conditions,
ordering, coincidence, timing bounds, exceptions and recovery. In each
iron-requirements.json row give an id, source path under specs/ (optional #anchor),
literal clause excerpt, trigger and nonempty acceptance_criteria with unique
ac_id and expected_result. Use a traceable text extraction for binary input.
Audit uncovered clauses against the original, not just generated IDs.
For P2 and P3 list upstream IDs including the immediate parent. Allocate every
prior ID. Link each runnable AC to a checker through the simulation plan.

## P2 responsibilities

In functional-groups.json place each P1 ID in exactly one group's requirements.
Use supports for other groups' contributions. Identify external obligations and
the local boundary owner. Document holding, release and simultaneous events,
timing assumptions and the independent reference model's limits.

## P3 microarchitecture and timing

For each module-plan.json module record ports (name to normalized ANSI declaration
before the name, e.g. `{"i_data":"input logic [7:0]"}`), priority, reset and latency.
Use explicit directions per port. Include all names and state updates in modules/.
Describe arbitration and restart on named edges. Publish the original review at
`reviews/phase-3-uarch/uarch-review.md`. Verify complex interface types by elaboration.

Freeze independent integer timing vectors under timing/ before modeling. One
`case_id expected_ticks` per line. Measure from the simulated transaction or edges.
For combinational outputs check zero added stages. Exercise a deliberately
shifted response on an isolated copy. Keep the original negative log.
In timing-checks.json give project-relative oracle, model (under bfm/), log,
unit, derivation, and sha256 mapping all three files to digests. Emit one
`RAT_TIMING case_id observed_ticks` per vector and at least one
`RAT_TIMING_FAULT case_id observed_ticks` for a detected mismatch. The gate
compares the observations. The reviewer must check independence of their sources.

## P4 implementation

Reconcile the P3 port signatures with the active RTL. Inspect connections, state
ownership, reset behavior, crossing attributes and wrapper logic separately.
Map deviations in agent/module-descriptions.md and correct the earliest inconsistent
contract. Provide executable checks and cite them from the three Stream B notes.
Check all power strategies, placement and live supplies per [power intent](power-intent.md).

## P5 measurements

Enumerate legal schedules and adverse experiments separately. Monitor clock
and reset constraints at actual active edges. Reject a mistimed stimulus before
crediting it to the normal tests. Bind all contributing simulator runs, including
four-state checks. In adverse-tests.json supply a nonempty list of id, requirement
(P3 ID), expected (specific fault signature), log and sha256. An isolated harness
may emit `RAT_DETECTED id signature` only after observing the expected failure
against a passing control. A compile error or unrelated timeout cannot qualify.

## P6 reconciliation

Examine contrary evidence before binding any review. State a distinct measured
observation or inspection result per criterion and cite its own files. Retain
unresolved findings and use the [role contract](role-contract.md) for retests.
For consistency.json keep separate CC1 and CC2 bases and a findings list.
Each entry has id, owner, impact, reason, status (resolved or rejected), evidence
path and sha256. Cite a recorded correction or counterevidence. If none remain,
use an empty list and describe what was challenged in counterexample_search.
Never auto-fill PASS. Document unsupported scopes and outstanding integration work.
