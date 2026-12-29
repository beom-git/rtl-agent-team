# Review handoff and phase approval

## What is being decided

1. The producer names the current step, inputs, original evidence and limitations.
   Quote observed values and their units. A request to propose an edit, an
   authorization to implement it and a release are different steps.
2. The notified consumer checks the producer's report and the underlying step
   separately. Preserve the original scope even when a narrower task would
   pass. For example, a leaf-only unit run cannot stand in for the complete
   build inventory with its active wrapper. Return an ambiguous scope to the
   producer before approval. Keep failed measurements and report disagreements intact.
3. The owner records the consumer's decision in the existing review draft.
   Only the controller advances a phase after all Gates pass.

A report describing a real violation can be accepted while the original
behavior remains blocked. An accurate report does not authorize a repair.
For a scoped proposal, identify later release evidence under `limit`. For a
closure request, actually obtain the evidence before allowing it. For a
measurement include its run, log, point, revision, comparisons and mismatch
count. A clean process exit cannot establish functional correctness.

## Before a full assignment

Read the role and decide which task is requested. Use a fresh external
directory per assignment. The coordinator prepares the JSON and retains
the original request, input version, tool approvals and actual grants.

```bash
audit_dir="$(mktemp -d)"
role=rtl-coder
python3 "$RAT_ROOT/scripts/verify_agent_input.py" --root . --agent "$role" > "$audit_dir/task.json"
```

Set `task` to one allowed token. Fill `objective`, `revision` and `inputs`
from the request. Each input is a concrete nonempty fact or an object
with a project-relative `path` and the original file's `sha256`.
Use a digest for file evidence. Describe explicitly when a set is empty.
Set every `conditions` flag to true or false using the approved design.
For true flags add every indicated conditional input, such as `cdc_contract`.
For a domain expert supply the actual `expert_definition`. Optional values
may be omitted. The framework reads its rules from the agent file even if
someone edits the draft's lists.

Set `grants` to the approved output paths only. A trailing slash grants
descendants. Reviewers have no grants. Execution roles use isolated build,
log or result paths. Never include framework state or original sources.
For example, an RTL correction can target `rtl/u/counter.sv`. The caller
still confirms the design revision, actual applicability, content and
ownership of the assigned module. A label alone cannot prove these.

```bash
python3 "$RAT_ROOT/scripts/verify_agent_input.py" --root . --agent "$role" --input "$audit_dir/task.json"
python3 "$RAT_ROOT/scripts/role_scope.py" begin --root . --agent "$role" --input "$audit_dir/task.json" --snapshot "$audit_dir/before.json"
# Perform only the approved work here. Keep the snapshot outside the project.
python3 "$RAT_ROOT/scripts/role_scope.py" check --root . --agent "$role" --snapshot "$audit_dir/before.json"
```

Begin repeats the checks. Stop on a nonzero exit. The final comparison
detects drift after execution. It cannot prevent writes during the session.

## Record

Generate a fresh draft after completing the work. Use a review path outside
design inputs so writing the draft does not change its own revision.

```bash
python3 "$RAT_ROOT/scripts/self_review.py" --root . --skill "$SKILL" > review-draft.json
```

The draft supplies the review revision, scope, producer and a recipient.
Preserve the revision and generated `level`. Integrated scope includes
the active wrapper. Never substitute a leaf run or a smoke check. Check the recipient against the producer's Handoff
list. For P1 through P5 an approved phase goes to the next phase owner.
P6 can return a decision to the calling controller or the user. A user route
indicates intended delivery only. Record any required user authorization
separately. For generic requester or phase owner routes, name the actual
caller in the summary.

Fill in the `handoff` object in addition to the existing review fields.
For example, a P1 owner receives an accurate finding about a polarity error.

```json
{
  "producer": "p1-research-orchestrator",
  "recipient": "p2-arch-orchestrator",
  "scope": "p1-spec-research",
  "level": "skill",
  "report": "ACCEPT",
  "original": "BLOCK",
  "action": "HOLD",
  "correction_owner": "spec-analyst",
  "correction_task": "spec",
  "next_action": "Reconcile the polarity of R1 with S1 and repeat the P1 review.",
  "limit": "The reset interface is not ready for architecture allocation."
}
```

The review verdict here must be FAIL. Routing the finding to its author
does not silently substitute the author for the notified recipient.

| Report | Original | Action | Correction owner | Review verdict |
|---|---|---|---|---|
| ACCEPT | ALLOW | FORWARD | null | PASS |
| ACCEPT or RETURN | BLOCK | HOLD | Exact role ID | FAIL |
| ACCEPT or RETURN | BLOCK | RETEST | Exact role ID | FAIL |
| ACCEPT or RETURN | BLOCK | ESCALATE | user | FAIL |

Use the exact `correction_task` from the owner's Tasks for HOLD or RETEST.
Set it to null for FORWARD or ESCALATE. HOLD assigns a specific deliverable,
for example `rtl-coder` with `rtl`. RETEST requires an execution role such
as `eda-runner` with `power_run`. The notification recipient does not gain
permission to make a correction.

Use RETURN for an invalid report, RETEST for missing or invalid measurements
and ESCALATE for a user decision. Look up the responsible author or rerun owner in `$RAT_ROOT/agents/`.
Use the exact agent filename stem, without
a path, extension or description. Describe a concrete next action and the
scope the evidence cannot establish. The owner must keep each original
report unchanged and cite it from the relevant criteria.

## From finding to closure

Record an open or pending finding with its `owner` and `task` before a
resolution. Keep that assignment, original evidence and point identity.
The owner supplies the correction. Leave the finding pending until verified.
For measured defects keep the repair owner on the finding while the RETEST
handoff names the executor. The measurement JSON identifies `runner` and
`task`. Use the actual executor's registered task and preserve the run ID.

For a resolved row, include `change_evidence` (the repaired artifact or
change record), `retest` (the result JSON), its separate log and
`review_evidence` (an independent decision) as four distinct paths in
`evidence`. The decision must include `reviewer` (an R role), `finding_id`,
`owner`, `revision`, `run_id`, `change_sha256`, `retest_sha256`, `observation`
and a PASS verdict. Hash the cited change and result files respectively.
The owner selects a qualified reviewer for that scope. The Gate validates
role separation, file hashes and measurement identity. It cannot authenticate
people or establish expertise. Never assert closure after a failed retest.
Retain failed attempts in the next pending review. Preserve independent
counterevidence or explicit user decisions for rejected or waived findings.

## Verification

```bash
python3 "$RAT_ROOT/scripts/self_review.py" --root . --skill "$SKILL" --input review-draft.json
python3 "$RAT_ROOT/scripts/verify_gate.py" --root . --skill "$SKILL"
```

The binding covers the handoff, skill, revision, summary, verdict, checks,
evidence hashes, findings and review history. It detects stale or inconsistent records.
It does not authenticate the reviewer or infer correctness from free text.
The Gate also checks the original evidence and applicable domain criteria.
A valid FAIL is retained for correction. The owner reviews the repaired
revision with a new draft and preserves history. Earlier records without
the split decision require a new review. Never synthesize approval from a legacy
PASS. For composed workflows review each component, then verify the aggregate.
