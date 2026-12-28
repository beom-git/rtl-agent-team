# RTL verification

Snapshot before editing. Run lint and the configured self-checking simulation
using the correct top and filelist. Run `python3 "$RAT_ROOT/scripts/verify_gate.py" --root . --rtl`.
A fresh PASS requires intact runtime logs, matching inputs and no unresolved failing seeds.
Report missing tools and actual failures. A waiver does not count as measured evidence.

<!-- rat-version: 1.0.2 -->
