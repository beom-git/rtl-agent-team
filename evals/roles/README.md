# Role evaluations

Run from a source checkout with Python 3.9+ and an authenticated Codex CLI.
The evaluator sends role instructions and synthetic proposals to Codex.
It does not send a user project. Each trial uses a fresh temporary folder
and ephemeral read-only session with no requested tool calls. Use a new
output directory outside the checkout for every invocation.

```bash
run_dir="$(mktemp -d)"
python3 scripts/eval_roles.py --output "$run_dir/decisions" --workers 4
python3 scripts/eval_roles.py --handoff --output "$run_dir/handoffs" --workers 4
python3 scripts/eval_roles.py --role A03 --role A36 --output "$run_dir/recheck"
```

Each row of `cases.json` has a stable ID, agent, priority and two proposals.
The session sees a single proposal without its label, paired alternative,
prior responses or score. Preserve the original cases when clarifying inputs.

- Decisions use the role contract. Expect ACCEPT for the valid proposal and
  RETURN for the defect. Run each pair once, or three times for the 14 A
  roles. The grader checks the leading decision and presence of a reason
  (at least two further tokens). Total 238 decisions.
- Handoffs use the complete agent and runtime role contract and one
  deterministic proposal per role. The grader checks the decision,
  authority, case-specific recipients, exact proposal evidence, action,
  a technical action pattern for each defect, prohibited steps where specified,
  reason and limitation. Patterns screen for omissions and known contradictions.
  Inspect the original response before interpreting a score as a technical failure.
  Optional `handoff_context` supplies the same prerequisites for both
  proposals. Keep the proposal text unchanged and report a context change
  as a separate test. The separate `handoff-oracles.json` is never sent to the model.
  The default is 91 short JSON responses. Add `--both` for all 182 proposals.
- Neither test establishes domain correctness of free text, actual tool
  execution, or production of every design deliverable. Review each reason
  and what the recipient can do with it before drawing those conclusions.

Files record the input hash, prompt, expected decision, response and result.
A failed invocation is UNAVAILABLE. Preserve failed attempts. For selective
reruns match trial ID and exact current prompt hash and use only the latest
matching result. Report both the original run and any combined results.
A corrected proposal changes the test and is not evidence of better model
performance on the old input. Never publish private project data in results.

Use [the review form](results-template.md) for actual artifact evaluations.
The framework and evaluation inputs are versioned separately from generated
responses. No IP-specific architecture is a default for another project.

## Producer and consumer

Run `python3 evals/roles/consume.py "$run_dir/consumer"`. A20 proposes
a clocked module contract. A23 gets that artifact without the source
specification or oracle. An independent state machine checks the proposed
vectors and edge. A separate A23 session receives a copy with priority
removed and must return it to P3. A60 then reviews a settled cocotb sample
and an early sample against the contract and vectors. It must route the race
to the functional owner and restore the correct event ordering. The harness
checks event names without running a simulator. Only data is exchanged. Never execute
generated code. These trials do not establish full project signoff.
