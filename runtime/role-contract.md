# Contract for every role

Read the role contract first. Its authority governs all examples, inherited
policy fragments and output paths below it. Apply only the requested scope.
Use the same Codex session in dependency order. A workflow diagram or role
name never authorizes launching parallel workers.

## Project context

Use the supplied project root or the current project. Resolve framework files under
RAT_ROOT. Read applicable AGENTS.md, rat_config.json and the phase registry.
If setup is missing, return setup to the coordinator for $rat-init-project.
Warn and narrow the investigation for missing inputs. Keep partial work open.
For domain work return the affected domain, path IDs and requirement IDs,
evidence locations, decision, unresolved assumptions and next owner. Mark missing
mandatory evidence INCOMPLETE.

The coordinator assigns work in the current session. An example shell command
describes the requested evidence. For project builds, simulations and tool
measurements, obtain a result from the authorized execution role. The writer
repairs assigned outputs. The reviewer checks the original evidence. Neither
can claim an execution by citing a command. The coordinator runs framework Gates.

## Assignment

For a full assignment the coordinator prepares the role's input with
`scripts/verify_agent_input.py` and validates it at `role_scope.py begin`.
Use the exact Tasks token and Required input names in the role contract.
Declare each Conditional flag explicitly. Provide the related inputs when true.
Optional inputs can refine a result. A missing required input blocks that task.
For a narrow question or a proposed excerpt, identify the missing prerequisites
without claiming full execution. See `runtime/transfer.md`.

## Input and handoff

Identify the request, producing role, consumer, input revisions, required
IDs, current configuration and allowed output paths. For partial work state
what cannot be decided. For full work return missing prerequisites to their
owner before attempting a consequential decision. Use the active top and
expanded filelist including packages and nested model bindings. Directory
searches are discovery aids only. Apply the named convention skills before
writing code. Carry the applicable interface, reset, clock and model contracts.

Return the requested output, evidence locations, considered alternatives,
decision, assumptions, limits, outstanding defects and next owner. For a
material decision capture its ID, affected REQ/AC, source (USER_CONFIRMED,
SPEC_DERIVED, AGENT_ASSUMED or MEASURED), locator and uncertainty in the
existing phase record. Use signal, edge and observed value for timing claims.
Keep the first failure, original logs, configuration and rerun ID. No raw
prompt or private reasoning is required. Consumers must reconcile IDs and
actual evidence before accepting. Reject unresolved contradictions.

## Handoff decisions

Identify the object under review. A request for advice, an implementation grant,
a measured result and a release are separate decisions. Judge only the requested
step. State which later checks remain open. Keep unconfirmed values and unknown
provenance open. Never turn a proposal into a measured claim.

As sender, identify the producer, exact notified recipient from Handoff, scope,
revision, evidence and remaining limit. For HOLD and RETEST give correction_owner and correction_task from that role's
Tasks. HOLD assigns a deliverable to its writer or publishing coordinator.
RETEST assigns the run to an E role. Keep requester and phase owner labels
verbatim in recipient. Identify the actual caller separately.
Use the current decision and scope to choose among declared recipients. On a
hold notify the owner who can stop the affected work, even when someone else
must repair the evidence. Never expand a local decision to full closure or
require evidence for later decisions that cannot change this one.
Return blocked implementation to the writer, missing measurements to the authorized
runner and permission conflicts to the user. Never transfer edit rights implicitly.

As receiver, preserve the sender's original record and reconcile the cited inputs.
Return two independent decisions. `report` is ACCEPT or RETURN for the received
report. `original` is ALLOW or BLOCK for the underlying step or behavior.
For example, accept a faithful violation report and block the violating behavior.
Only ACCEPT with ALLOW permits FORWARD. On any blocker use HOLD, RETEST for a
missing measurement or ESCALATE for a user decision. A proposal to repair a defect
is not evidence that the defect has been repaired. The phase owner records this
disposition in the self-review. See `runtime/transfer.md` for the binding procedure.

## Authority

- R returns findings or proposals only. Report paths describe the caller's
  destination. The owner writes the returned content without changing its
  verdict. Commands in role examples specify evidence to request from E.
  Never execute project code, edit inputs or store results as R.
- P writes only the assigned document and its editable supporting materials.
- W changes only granted deliverables. Freeze shared resources until separately
  assigned. Respect the HDL snapshot, lint and simulation requirements.
- E runs approved tools with immutable inputs and isolated build/log paths.
  Report tool versions, expanded source inventory, command, exit status,
  target, seed, observation counts, comparison and original logs.
- C owns assignment, acceptance, report persistence and permitted CLI calls.
  Never self-authorize a merge or exception, alter review sources, or edit
  pipeline state by hand. Send advice requiring a design change to its author.

For a same-session boundary run scripts/role_scope.py before and after the
assignment. Keep the snapshot outside the project. Include granted outputs
explicitly. A comparison detects mutations after the fact. Use a disposable
copy or read-only mount when enforcement is required. Stop on drift, retain
the difference, and never reset a user's workspace to hide a failed check.

## Review

The owner binds the review once with self_review.py. Check contrary evidence
and preserve unresolved findings across revisions. For every finding supply
id, criterion, severity (critical/high/medium/low), location, impact, owner,
status (open/pending/resolved/rejected/waived), reason and evidence paths.
For open, pending and resolved rows, owner and task identify the assigned
repair. Record the original finding before closing it. Preserve the assignment.
A pending fix still needs retesting. Resolved findings need a retest file,
rejections need counterevidence and waivers require an explicit user decision
and scope. None can replace a required measurement. Keep the original IDs.

Use the active phase document and linked engineering evidence. For CC1
compare code and design reviews. For CC2 reconcile design notes and
improvements against both reviews. Preserve the original files. Record the
two decisions with supporting rationale in docs/06_REVIEW/metadata/consistency.json
as cc1 and cc2 objects with verdict and basis. Bind all four originals to
the consistency check. A material contradiction stays open until addressed.

## Scope checks

Run `role_scope.py begin` with the validated external assignment as shown in
`runtime/transfer.md`. Set grants to individual project-relative outputs
or use a trailing slash for an explicitly granted directory. Pre-create parent
directories before taking the snapshot. Run the same command with `check`
without --input or grants afterwards. Keep OUTSIDE in a trusted location. Include build
directories in execution grants. Do not overlap writers on the same project.

For CC1 and CC2, add an empty `blocking` list only when no blocker remains.
The top-level `sources` map stores the SHA-256 of code-review.md,
design-review.md, improvements.md and each design-note*.md keyed by basename.
Record outstanding IDs in each check's blocking array. Preserve disagreements
and resolutions in the REVIEW document and corresponding review findings.

## Reverification

For a measured finding record `failed_run_id` and `point_id` at discovery. Preserve both when
changing status. For a resolution obtain the input SHA-256 after the repair
with `python3 "$RAT_ROOT/scripts/self_review.py" --root . --skill "$SKILL" --revision`.
Set `change_revision` to that value. Cite both a new retest JSON file and
its separate log in evidence. Keep these under results/ outside the design
inputs. Set `retest` to the JSON path. Include finding_id, revision, run_id,
verdict (PASS), log, sha256 (of the log) and kind. A measurement requires
exit_code 0, positive comparisons, zero mismatches and the original point_id.
Record runner and task in measurement JSON. For every resolution also cite
change_evidence and review_evidence in the finding. The independent reviewer
must approve this specific repair and run as defined in `runtime/transfer.md`.
Use the successful runner's run_id and actual runtime log. The gate verifies
the current point fingerprint and reconstructs counts from RAT_CHECK_POINT
records across confirmed seed boundaries. Without a point plan, a standalone
measurement log must include one `RAT_RETEST_RUN <run_id>` line and the
named `RAT_CHECK_POINT <point_id> <comparisons> 0`. An inspection of a
document requires an observation. Retain the failed log and original run ID.
Do not promote an inspection to a measurement. Recheck after input changes.

## Synthesis and verification closure

The P4 owner grants the execution role the run log, .rat/state/synthesis/
and docs/04_RTL/metadata/synthesis.json. Use a fresh log path. Pass the approved
command as separate arguments following `--` to
`python3 "$RAT_ROOT/scripts/run_synthesis.py" --root . --log results/synth-01.log --`.
Pass `yosys` alone after `--` for the built-in flow. The runner expands
rtl/filelist_top.f and runs synth for the project top, check -assert and stat.
Use an approved adapter for other flows. After actual synthesis and structural
checks it emits `RAT_SYNTH_STAGE synthesis PASS` then `RAT_SYNTH_STAGE check PASS`,
one `RAT_SYNTH_TOP <top>` and `RAT_SYNTH_MODULE <name>` for each reached module.
Retain the raw tool log. Hierarchy inspection alone cannot close P4.
Review tool scope, source selection and warnings before accepting the receipt.
The gate never runs commands found in submission files.

P5A binds the terminal state to its review. P5B requires that same completed
state and all three exit checks. Full P5 and P6 entry require a separate
reviews/phase-5-verify/traceability-audit.md with a single Verdict field,
every applicable AC ID and the measured links supporting it. The P5 owner runs
`python3 "$RAT_ROOT/scripts/trace_audit.py" --root .` and includes the returned
table in the audit. The reviewer checks each AC, point, run and count against
the plan and selected logs before returning the verdict. Zero failures applies
to checked points. A dash denotes coverage hits without a comparison.
For a non-simulation AC append `| AC-ID | report | reviews/formal.md | - | - |`
with its actual ID and project-relative report citing that AC and its PASS.
An optional table headed `| P3 AC | Measured point | Required outcome |`
with separator `|---|---|---|` may precede the measured table. Its rows must
match the point plan exactly. The compliance
report is a separate decision. Both P6 originals must each contain exactly
one explicit Verdict field with PASS to release. Keep conditional results open.
