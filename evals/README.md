# Codex evaluations

## What a result establishes

| Evaluation | Evidence | Scope of the result |
|---|---|---|
| Agent generation | Fresh outputs from the supplied specification and permitted upstream inputs | How the assigned roles interpreted requirements, made decisions and handed off work |
| Artifact replay | Rebuilt sources, logs and gate verdicts from a saved design | Whether that design and the execution path still work |
| Gate regression | A valid case and a deliberately defective variant | Whether the checker accepts valid evidence and catches that defect |

Keep the expected solution and prior review decisions outside the generation
workspace. For a single-role evaluation provide its approved upstream inputs.
For an end-to-end evaluation start with the original specification. Score
design quality, documentation, measured RTL behavior and gate detection separately.

## From a finding to an agent improvement

1. Record the framework revision, role, phase, inputs, expected behavior and
   observable acceptance criteria. Keep IP-specific requirements in the case.
2. Preserve the first output and identify the earliest divergence. Distinguish
   an agent omission, a lost handoff, a missed review, a gate gap and a faulty
   test or tool. A reviewer and a gate can both miss the same omission.
3. Fix the responsible instructions or implementation. When the test itself
   is wrong, correct its oracle with evidence and record the change. Keep
   manual edits to generated artifacts separate from agent results.
4. Add a regression for the observed failure. Rerun the role from unchanged
   inputs and inspect the downstream handoff. Exercise a different IP or
   configuration before claiming that the improvement generalizes.
5. Report the original finding, changed rule, before/after evidence, remaining
   limitations and any checks still pending.

For example, if a UART document omits when an RX read consumes data, check
whether P2 identified the state owner, P3 defined the exact update event and
P5 measured it. The reusable rule concerns state changes on accepted transfers.
A contrasting AXI4-Lite register bank can check that a stalled response
preserves data without imposing UART FIFO semantics on every IP.

## Available checks

Use Python 3.9+, Bash and the indicated EDA tools from the repository root.

```bash
python3 evals/runtime/check_host_verification.py
python3 evals/runtime/check_verilator_templates.py
python3 scripts/eval_prompts.py --suite routing --output /tmp/rat-routing
python3 scripts/eval_prompts.py --suite judgment --output /tmp/rat-judgment
```

Icarus must measure a wrong increment (6 vs 5) with the selected top and keep verification open.
Verilator runs PASS, mismatch, zero-check and timeout fixtures on unit and integration templates.
Prompt suites require authenticated Codex CLI access. They use ephemeral read-only sessions and
the default model unless --models is specified. Keep generated responses, logs and
reports in a separate directory outside the checkout. Record the tested revision
with each run so its results can be traced to the exact framework version.

## Role decisions and handoffs

Run the [role evaluations](roles/README.md) separately. These exercise all
99 contracts. The repeated matrix checks decisions, deliverables and both
proposals on each non-user route. Twelve linked scenarios test propagation
and the rejection of corrupted upstream values. Keep technical review, IP generation, replay and gate mutations
as separate results.
