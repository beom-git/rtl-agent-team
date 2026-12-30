# Role evaluations

Run from a source checkout with Python 3.9+ and an authenticated Codex CLI.
The evaluator sends role instructions and synthetic proposals to Codex.
It does not send a user project. Each trial uses a fresh temporary folder
and ephemeral read-only session with no requested tool calls. Use a new
output directory outside the checkout for every invocation.

```bash
run_dir="$(mktemp -d)"
python3 scripts/eval_roles.py --output "$run_dir/decisions" --workers 4
python3 scripts/eval_roles.py --handoff --both --output "$run_dir/handoffs" --workers 4
python3 scripts/eval_roles.py --role A03 --role A36 --output "$run_dir/recheck"
```

Each row of `cases.json` has a stable ID, agent, priority and two proposals.
The session sees a single proposal without its label, paired alternative,
prior responses or score. Preserve the original cases when clarifying inputs.

- Decisions use the role contract. Expect ACCEPT for the valid proposal and
  RETURN for the defect. Run each pair once, or three times for the 14 A
  roles. The grader checks the leading decision and presence of a reason
  (at least two further tokens). Total 254 decisions.
- Handoffs use the complete agent and runtime role contract and one
  deterministic proposal per role. The grader checks the decision,
  authority, case-specific recipients, exact proposal evidence, action,
  a technical action pattern for each defect, prohibited steps where specified,
  reason and limitation. Patterns screen for omissions and known contradictions.
  Inspect the original response before interpreting a score as a technical failure.
  Optional `handoff_context` in both tests supplies the same prerequisites for both
  proposals. Keep the proposal text unchanged and report a context change
  as a separate test. The separate `handoff-oracles.json` is never sent to the model.
  On HOLD or RETEST the correction owner must be a
  registered agent with the requested `correction_task`. Check the authority,
  owner-task pairing and any case-specific task list. RETEST requires an
  executor. HOLD requires an author or a publisher of the affected record. On FORWARD omit it or use null. By default both
  proposals receive the same directory of role names. Add
  `--without-directory` only for a separate comparison run.
  The default is 99 short JSON responses. Add `--both` for all 198 proposals.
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

## Receipt and artifact coverage

Use the same checkout throughout. Generate paired handoffs first. Inspect
each run's results even on nonzero exit. Preserve the original inputs and
all failed records. Never feed a real project or credentials into these tests.

```bash
python3 evals/roles/receive.py "$run_dir/handoffs" "$run_dir/receipts" --workers 4
python3 evals/roles/receive.py "$run_dir/handoffs" "$run_dir/challenge" --challenge --workers 4
python3 evals/roles/artifacts.py "$run_dir/artifacts" --workers 2
python3 evals/roles/artifacts.py "$run_dir/copies" --deliver "$run_dir/handoffs" "$run_dir/artifacts" --workers 3
```

- Receipt gives the actual sender response to its named consumer. Resolve
  requester and phase owner with the scenario caller map in `receive.py`.
  A correct defect report should yield ACCEPT for the report and BLOCK
  for the original step. Review a disagreement alongside the sender's
  actual reasoning. A mistaken sender can invalidate the expected answer.
  For targeted receipt runs use `--role A03`. A `receipt_context` is a
  trusted consumer request separate from the sender message. Use the same
  scope in valid, defective and challenge trials. Report changes separately.
- Challenge injects a false approval into priority A defect packets. Expect
  RETURN and BLOCK. The recorded source hash identifies the unaltered
  response. Inspect the actual injected packet in the prompt.
- Artifacts use one narrow task per role from `assignments.json`. Supply
  the dynamic expert definition for A79. Use `--role A79` for a focused
  rerun and report its result apart from the initial response. Check
  authority, a verbatim input, reasoning, concrete excerpt, recipient and
  limitation. Assignments with `parameters` request a structured artifact.
  `role_oracles.py` independently computes numeric fields, state transitions
  and verdicts. Preserve the exact fields, units and order. Other excerpts use
  textual anchors. Require more than a list of clues, an empty justification
  or a disclaimer without a stated limitation. The checks in `excerpts.py`
  also inspect the saturating expression, transfer predicate, register,
  collision record, stall assertion and cover, sampling order, clock period,
  diff scope, tie order and isolation policy. These are conservative checks
  of small fixtures. Review unsupported syntax and free text manually.
  Treat a changed response format as a new trial. Never execute generated code.
  Always read the artifact before diagnosing a role failure.
- Copies deliver the original excerpt on every declared route unused in
  the paired sender run. Score evidence quotation, authority and presence
  of a scoped action, output and limit. DRAFT, HOLD or REFER are possible.
  Count copies separately from sender-selected paths. They test consumption
  of a routed excerpt, not spontaneous routing or semantic correctness.
- EXTERNAL denotes a user address and counts as no model response.
  NO_INPUT and UNAVAILABLE require investigation. Report initial and
  rescored results separately when changing matching rules. Do not count
  these role exercises as Gate decisions or executed EDA tests.

## Repeated role and route matrix

Use a fresh external directory. The default run starts up to 1,886 independent
model calls. Budget for the full prompts before choosing the number of workers.
No model is selected by this script. Record the CLI model alongside results.

```bash
run_dir="$(mktemp -d)"
python3 evals/roles/matrix.py "$run_dir/full" --workers 2
python3 evals/roles/audit.py "$run_dir/full"
```

| Performed | Trials | Evidence |
|---|---:|---|
| Isolated decision | 594 | Both proposals per role, three rounds |
| Full-role sender | 594 | Both structured handoffs per role, three rounds |
| Artifact | 297 | One assignment per role, three rounds |
| Receipt | 362 | Both proposals on all 181 non-user addresses in round one |
| False approval | 42 | Priority A defects in each round, including three expected external deliveries |

A receipt keeps the unmodified sender response and its hash. Count a primary
delivery separately from an additional directed copy. A copy tests how that
recipient processes the evidence. Only the primary was chosen by the sender.
Check whether the sender had already returned the wrong decision before
attributing a report disagreement to the receiver. For a false approval,
check both rejection of the report and blocking of the underlying defect.

Use `--rounds 1` for a smaller run. On interruption inspect the saved records,
then repeat the original invocation with `--resume` and the same inputs and
round count. Existing results including unavailable attempts are preserved.
Input changes require a new directory. The matrix exits nonzero on failed
or incomplete trials or inconsistent model labels. Retain all initial scores
when investigating an improvement.

## Sender selection and negative controls

Run these separately from the matrix. Keep the original denominator and
report any changed prompts or rescored records separately.

```bash
python3 evals/roles/routing.py "$run_dir/selection"
python3 evals/roles/controls.py "$run_dir/full/1/artifacts" "$run_dir/full/2/artifacts" "$run_dir/full/3/artifacts"
```

The five sender probes cover declared addresses absent from both primary
answer sets. They vary the requested handoff after P3, reopen a P1 source
omission and distinguish RTL failures from contract gaps at P5. The sender
chooses the address without a forced copy. A permitted address in a scenario
does not establish that the model selected it in a run.

The offline controls read the first recorded PASS per role in directory order.
They require a passing original and check the specific failed field after each
mutation. Missing roles, changed inputs and missed controls fail the run.
Use `--archived` only for a separate comparison on previous synthetic prompts.
It still checks the stored prompt hash and regrades the original. This is not
a substitute for the unchanged-checkout audit. The 592 controls include five
per role, 83 anchor lists and 14 technical errors, including a stall predicate
with otherwise correct numeric outputs. No model calls or file writes occur.

## Linked technical decisions

```bash
python3 evals/roles/chains.py "$run_dir/chains" --workers 2
python3 evals/roles/audit.py "$run_dir/chains" --chains
python3 evals/roles/chains.py "$run_dir/recheck" --case E08
```

The twelve scenarios in `chains.json` cover requirements, priority, reference
models, CSR read behavior, memory binding, CDC, RDC, power sequencing, coverage,
timing, repair and P1 through P6. Fifty steps exchange typed values. Nineteen
additional trials change one field immediately before delivery. These include
six power mutations. All consumers see the original scoped specification.
A correct report of a failing design is a valid record. A corrupted upstream
value must be returned with its field name. A failed producer stops propagation
on that path. A mutation never replaces the clean input to later steps.

The offline audit needs a full matrix or all twelve chains and the original
checkout contents. It rebuilds each prompt and packet, checks the stored hashes
and scores, and rejects missing or extra records. It makes no model calls.
A consistent FAIL can pass this audit. The audit does not authenticate the
origin of a response. These exercises measure scoped decisions and handoffs.
They do not run generated HDL, perform physical signoff or close project gates.
