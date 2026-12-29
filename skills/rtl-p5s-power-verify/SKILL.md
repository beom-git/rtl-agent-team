---
name: rtl-p5s-power-verify
description: "P5B POWER verification. Coordinate power intent and measured budget closure and check current evidence."
---

For power work read `runtime/power-intent.md`. Run the selected power verification flow, check the observed control protocol, and retain actual evidence. Behavioral injection cannot satisfy native UPF or mapped checks.


Read `runtime/domain-contract.md` from the framework. Use the selected site and active top.
Adopt `p5s-power-orchestrator` in the current session under `runtime/role-contract.md`.

Check all applicable branches and reject missing total power

Persist the normalized result in `docs/05_DV/metadata/power-results.json` and the
review in `reviews/phase-5-verify/power-report.md`. Preserve the actual verdict.
Record self-review and run `python3 "$RAT_ROOT/scripts/verify_gate.py" --root . --skill rtl-p5s-power-verify`.
Only a current PASS may be forwarded. Return missing evidence to its owner.
