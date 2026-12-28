# Codex evaluations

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
the default model unless --models is specified. Store generated responses outside the checkout.
Historical results under results/ apply only to their recorded revisions.
