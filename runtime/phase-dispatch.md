# Sequential phase dispatch

Use the project as working directory. RAT_ROOT points to the framework. Use the
same Python 3.9+ interpreter throughout. The controller prints the next role and
skill. Codex reads and performs them. The controller never executes model output.

Record confidence and every interpretation affecting behavior, interfaces,
constraints or expected results. Leave material ambiguity open at any confidence.
After a repair rerun all affected checks. Never repeat review to raise confidence.
Only the required phase and skill Gates establish completion.

1. Start or resume with `python3 "$RAT_ROOT/scripts/pipeline.py" start --root .`.
   Check status and the phase entry checks. Populate missing prerequisites before
   full execution. For a scoped skill outside the full run, use its direct gate.
2. Load the named skill, owner and sequential workflow. Resolve `{rat_root}` to
   RAT_ROOT. Keep decisions and evidence in their normal artifact paths. Consult
   phase-registry.json for required inputs and handoff patterns. Before each
   full role assignment, follow the input and scope checks in
   `runtime/transfer.md`. Stop the affected task on missing evidence.
3. For N and SKILL returned by the controller, review once against upstream
   requirements. Produce a blank review with
   `python3 "$RAT_ROOT/scripts/self_review.py" --root . --skill "$SKILL" > review-draft.json`.
   Use a new draft path outside design inputs. Keep its revision. Complete
   the [handoff](transfer.md) after the recipient reviews the original evidence.
   Set summary, verdict and each criterion's verdict, basis
   and evidence (nonempty project-relative file list). Include lint command and
   measured exit_code. Attach real logs, traceability and comparison results.
   Explain any policy-permitted nonapplicability in the basis with supporting evidence.
   A PASS means the criterion is satisfied. Missing or failing measurements remain FAIL.
   Include findings per runtime/role-contract.md. Start with [] only if there
   are none. Carry forward every previous ID and its current disposition.
   Bind the decision with `python3 "$RAT_ROOT/scripts/self_review.py" --root . --skill "$SKILL" --input review-draft.json`.
   Evidence changes invalidate the binding. Do not repeat a successful unchanged review.
4. Run `python3 "$RAT_ROOT/scripts/verify_gate.py" --root . --phase "$N" --handoff`.
   On success run `python3 "$RAT_ROOT/scripts/pipeline.py" advance --root . --phase "$N"`.
   This rechecks the gate under a lock. Resume at the returned phase until completed.
   The checkpoint and decision history are in .rat/state/codex-pipeline.json.
   For standalone skills use --skill NAME instead of --phase N --handoff.
   Composed workflows use the component reviews. P5A and P5B each require their
   own records plus simulation points. Consolidate the P5 report before P6.
5. Repair failed measurements only. Record a failed measured retry with the same
   advance command plus --failed-repair "what changed and what failed". Two failed
   repairs pause the run. Use feedback --reason "..." for P5 to P4, at most twice.
   Use pause --reason "..." for an upstream conflict, then resolve --decision "..."
   only with the user's explicit response. Run these subcommands with --root .
   Preserve valid checkpoints. An interrupted or duplicate advance cannot skip a phase.

Skill and phase results are advisory at entry for partial analysis. The handoff
rechecks mandatory inputs. A rejected gate must be reported as incomplete.

Unit result files must report numeric `coverage.line_pct`, configured toggle,
branch and FSM percentages (`*_pct`), and integer `func_coverage.bins_hit` and
`bins_total`. If there is no FSM, omit `fsm_pct` and document the hardware
reason in `coverage.no_fsm_reason`. A measured value must meet its target even
if the report also contains a reason. Do not exclude low-coverage bins.
