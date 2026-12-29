---
name: rtl-p5s-rdc-verify
description: "P5B RDC verification. Coordinate independent RDC closure and check current evidence."
---

Read `runtime/domain-contract.md` from the framework. Use the selected site and active top.
Adopt `p5s-rdc-orchestrator` in the current session under `runtime/role-contract.md`.

Hold unclassified paths, skipped runs or missing reviews

Persist the normalized result in `docs/05_DV/metadata/rdc-results.json` and the
review in `reviews/phase-5-verify/rdc-report.md`. Preserve the actual verdict.
Record self-review and run `python3 "$RAT_ROOT/scripts/verify_gate.py" --root . --skill rtl-p5s-rdc-verify`.
Only a current PASS may be forwarded. Return missing evidence to its owner.
