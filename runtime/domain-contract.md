# Clock, reset and power contract

The phase owner maintains one set of phase documents. Keep machine records under
the numbered phase's `metadata/` directory. Use project-relative paths, immutable
run logs and exact path IDs. Record requirements, owners, scope decisions and any
assumptions in the existing phase text. Follow [release scope](release-scope.md) for site transfers. A missing required tool, library, signal relation
or measurement leaves the corresponding work INCOMPLETE. Never turn it into an
exclusion. Only a project requirement or an explicit user decision can change scope.

For power intent apply [power implementation and evidence](power-intent.md)
at all six phases. Its endpoint, ownership and evidence rules govern power paths.

## P1 SPEC — decide applicability

Always write `docs/01_SPEC/metadata/domain-scope.json`. Example for an IP with
one clock and independently reset state:

```json
{
  "required_physical": [],
  "clocks": ["clk"],
  "resets": ["por_n", "warm_n"],
  "supplies": ["VDD"],
  "cdc": false,
  "rdc": true,
  "power_intent": false,
  "power_budget_mw": null,
  "rationale": {
    "cdc": "All interfaces synchronous to clk",
    "power_intent": "Always-on single voltage",
    "budget": "Specification sets no numeric limit"
  }
}
```

Use unique domain IDs. A combinational block may have empty clocks and resets.
Include external asynchronous inputs as source domains, generated clocks with
their relationships, independent reset cones including unreset receivers, and
switchable islands even on a shared rail. A single source can feed multiple
domains. Multiple entries require analysis even if P2 later proves no crossing.
For a single domain the event-control check expects actual clock and reset names.
List a specific reason for each false flag and for an absent budget. Active
power analysis means power intent, a finite nonnegative total mW limit, or both.

## P2 ARCH — reconcile domain maps

For CDC, RDC or power intent, obtain `clock-domains.json` from `clock-architect`
and `reset-domains.json` from `reset-architect`. For power analysis obtain
`power-domains.json` from `power-architect`. Each map is an object keyed by
exactly the respective P1 IDs. Use an empty object for an empty set.

| Map | Per-ID fields | Review question |
| --- | --- | --- |
| clock | `source`, `relation` | Which sources are synchronous, asynchronous, divided, muxed or stopped in each mode? |
| reset | `source`, `clock` (release clock ID), `assertion`, `release`, `sequence` | Can a live peer sample a state change due to partial reset? |
| power | `voltage`, `modes`, `controls` | Which supply powers each control while the target is off? |

Use descriptive strings, including units. Show dependencies in ARCH and
resolve contradictions such as requiring a stopped clock to wake itself.

## P3 uARCH — specify each crossing

For each active CDC, RDC and power-intent branch create `cdc-crossings.json`,
`rdc-crossings.json` or `power-crossings.json`. Budget-only projects skip power
crossings. Example:

```json
{
  "paths": {
    "rdc.busy": {
      "from": "warm_n", "to": "por_n",
      "source": "worker.busy", "destination": "host.pending",
      "protection": "Mask at host before warm reset assertion",
      "ordering": "Wait for quiesce acknowledgement before reset",
      "recovery": "Abort once and release mask after ready",
      "test": "warm_reset_pending"
    }
  }
}
```

Prefix each ID with its branch and a dot. Specify `from` and `to` as distinct
IDs in the corresponding map. Give actual signal endpoints in `source` and
`destination`. Use a planned `sim/verification-points.json` ID for `test` or
`tool.<check-id>` for a named static, formal or power-aware tool check. Only
an empty inventory with a documented `no_crossing_reason` is allowed when
there are no paths. Reconcile it with the engine's detected scope in P5.

| Branch | Additional path fields | Timing and failure cases |
| --- | --- | --- |
| CDC | `protocol`, `synchronization`, `constraints` | Pulse loss, data stability, Gray skew, pointer synchronization, stalled receiver and reconvergence |
| RDC | `protection`, `ordering`, `recovery` | Asynchronous assertion, release clock availability, outstanding requests and independent restart |
| power | `isolation`, `level_shift`, `retention`, `wake` | Clamp value and supply, save/restore, off-state corruption and first valid transaction |

Explain omitted mechanisms in the field itself. Show reset and power transitions
under `docs/03_uARCH/timing/` or in the relevant module timing section.

## P4 RTL — bind implementation and inputs

When any analysis applies, write `domain-implementation.json` containing `paths`
with the exact union of IDs. For CDC and RDC each value names `file` (active .v or .sv), `instance`
and `pin` (local identifiers). Name the parent file and the exact `u_` instance with an explicit nonempty `.pin(signal)` connection. Use unambiguous instance names. Verify elaboration separately, including intervening cells. Include `constraints` (the active .sdc for CDC/RDC)
and `upf` (the .upf from `power-intent-designer` for power intent) as applicable.
Keep full hierarchy and elaborated endpoints in the design text and tool evidence.
The gate checks source identifiers and simple edge events only. It cannot prove
connectivity, detect arbitrary generated clocks or certify a synchronizer.

For a budget, add `activity` and `library` paths to the qualified project inputs
and `min_coverage_pct` in (0,100]. Use project-local approved inputs, outside
version control for proprietary data. Record PVT corner, workload window, scope,
hierarchy mapping and units. Use an immutable manifest with verified individual
hashes at the site for multi-file inputs. A budget-only implementation can have
`"paths": {}`. Changes to the inputs require a new measurement.

## P5 DV — verify and review each applicable branch

Use `rtl-p5s-cdc-verify`, `rtl-p5s-rdc-verify` and `rtl-p5s-power-verify` as
selected by P1. Run the corresponding orchestrator after P5A. The checker
reconciles planned and observed paths, `eda-runner` executes the approved site
adapter, and the reviewer challenges the original report. Use the current host
and project configuration. Never fabricate runs. Structural discovery alone
cannot close these checks.

```bash
python3 "$RAT_ROOT/scripts/domain_evidence.py" --root .
```

Pass the returned `inputs_sha256` to the adapter **before** running. The site
adapter must retain the execution transcript and emit exactly one line starting
with `RAT_DOMAIN ` followed by a single JSON object. The following is a schema
example, with placeholders for actual run data:

```text
RAT_DOMAIN {"kind":"rdc","inputs_sha256":"<before-run digest>","tool":"<engine and version>","command":"<invocation>","exit_code":0,"violations":0,"unclassified":0,"verdict":"PASS","checks":{"rdc":"PASS"},"paths":{"rdc.busy":{"test":"warm_reset_pending","verdict":"PASS"}}}
```

The adapter derives these fields from measured outcomes and fails closed on
missing, partial, waived without resolution, or contradictory data. Record all
paths for this branch and the exact test IDs. Required `checks` keys are `cdc`
or `rdc` for those branches. For power use the selected flow checks in `power-intent.md` and `power_measurement` when budgeted. The budget record also
requires `pvt`, `workload`, `activity`, `activity_sha256`, `library`,
`library_sha256`, `coverage_pct` and `total_mw`. An absent total remains unknown.
Use the same operating condition and representative activity across PPA cycles.

```bash
python3 "$RAT_ROOT/scripts/domain_evidence.py" --root . --capture logs/rdc-run-1.log
```

Capture imports the adapter record into `docs/05_DV/metadata/<kind>-results.json`
and adds `log` and `log_sha256`. It does not confer PASS. Preserve failed runs
under unique names. The gate trusts the configured adapter for the semantic
interpretation of proprietary reports. It compares records and hashes, not
the correctness of that adapter. No vendor adapter or license is bundled here.

Persist the reviewer's original decision, findings, test observations and scope
in `reviews/phase-5-verify/<kind>-report.md`. Include exactly one visible verdict,
one results digest from capture and a line for each applicable reviewer:

```text
Verdict: PASS
Reviewer: rdc-reviewer
Results-SHA256: <captured results digest>
```

Use `cdc-reviewer` for CDC. For power use `power-verifier` for intent and
`power-analyzer` for the budget. Require both when applicable. Missing review,
unexpected evidence in an excluded branch, stale inputs, unresolved violations,
missing path results and failed runs block closure. Never delete contradictory
evidence to pass. Resolve the discrepancy, retain historical runs separately
and repeat affected work. Record the skill review and run its `verify_gate.py`
command, then repeat the P5B and P5 handoff gates.

## P6 REVIEW — reconcile release

For active branches, run `python3 "$RAT_ROOT/scripts/domain_evidence.py" --root . --signoff`.
Review its proposed mapping of branch to `results` and `review` SHA-256 digests and the applicable power scope
and store the exact approved object in `docs/06_REVIEW/metadata/domain-signoff.json`.
Run the normal P6 handoff and full gate. Any changed result or report invalidates
release. An all-excluded project needs only the justified P1 scope.
