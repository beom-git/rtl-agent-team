# RTL release and physical implementation handoff

The portable flow qualifies an RTL delivery. A passed Gate does not certify an
implemented device. Decide the scope from the original specification before
choosing tools. Preserve the [domain contract](domain-contract.md), the selected
[power flow](power-intent.md), numeric budgets and all existing evidence checks.
If required inputs or tools are missing, record the gap and stop approval.

## P1 · Set obligations

The spec analyst records `required_physical` in `01_SPEC/metadata/domain-scope.json`.
Use `[]` for a functional RTL delivery with no required site signoff. Include every
site result required by the customer. The optional `rat_config.json` key of the
same name sets a minimum that P1 cannot remove. Use unique IDs from this table.

| ID | When to plan | Site decision |
|---|---|---|
| mapping | Always | Technology cells, equivalence and unresolved leaves |
| place_route | Always | Floorplan, placement, routing and physical checks |
| sta | Always | Clock constraints, corners, setup and hold |
| ppa | Always | Measured power, performance and area against targets |
| cdc_signoff | CDC applies | Implementation crossing review and synchronizers |
| rdc_signoff | RDC applies | Reset distribution, sequencing and release |
| low_power_cells | Power intent applies | Insertion, placement, polarity and live supplies |

An explicit requirement also activates its row. A numeric power budget by itself
requires logical power evidence even when no isolation cells are needed.

## P2 · Assign implementation work

The architecture owner stores one entry per applicable ID in
`02_ARCH/metadata/physical-plan.json`. Explain the integration boundary in ARCH.
For example, the `sta` entry can be written as follows.

```json
{
  "owner": "SoC timing lead",
  "tool": "Site STA flow",
  "site_inputs": ["Liberty corners", "extracted parasitics", "approved SDC"],
  "acceptance": "All endpoints constrained and setup and hold slack nonnegative in every required corner.",
  "reason": "The IP delivery precedes routing and parasitic extraction."
}
```

Name the receiving team, tool or flow, required inputs, measurable acceptance
condition and reason for transfer. Use single-line text. Explain which constraints
come from the IP and which depend on the integrating system.

## P3 · Define what the site must verify

The timing advisor and module designers trace each relevant launch, capture,
exception, reset release and power sequence to a requirement and an owner.
Document model edges and latency in cycles. Distinguish these from delay,
metastability and recovery/removal limits. Reconcile changed boundaries with P2
before accepting the independent timing vectors.

## P4 · Freeze the source package

After synthesis, run `python3 "$RAT_ROOT/scripts/render_details.py" --root . --phase 4`.
Link `[Implementation inputs](metadata/physical-inputs.json)` in RTL. Check the
generated SHA-256 inventory against the design and handoff plan. It covers
synthesis inputs, scope, architecture, timing records, declared domain files,
UPF fragments and `syn/**/*.sdc`. Rebuild affected evidence after a change,
regenerate the inventory and review again. A generic cell count measures logic
structure only. No ICC2 installation is required for this inventory.

## P5 · Review results

P5A supplies run-bound functional evidence. The domain owners review applicable
checks. P5B and the aggregate owner reconcile `05_DV/metadata/release-status.json`.
Use a flat object with the seven site IDs above and five logical IDs
`functional`, `synthesis`, `cdc`, `rdc`, `power`. Include each exactly once.

| Status | Meaning and effect |
|---|---|
| PASS | Mandatory logical check with independent Gate evidence. Functional and synthesis are always required. |
| FAIL | A check failed. Block and retain the failure for retest. |
| NOT_RUN | No execution. Block, including when a required tool is unavailable. |
| NOT_APPLICABLE | Only for an inactive item justified by P1. |
| DEFERRED | Only for applicable site work outside the required delivery, with the complete P2 plan and current P4 inputs. |

No qualified physical signoff adapter ships with the portable flow. A handwritten
physical PASS is rejected. Required site work blocks release until a qualified
verification path exists or the authorized scope is explicitly revised. A selected
native or mapped power flow still requires its own reports. A transfer cannot
waive those reports, a failed run or a required power measurement.

## P6 · Reconcile the release

Run `render_details.py` for P5 and P6 before the respective reviews. Link
`testcases/index.md` in DV and `figures/quality.md` in REVIEW. Both tables derive
from the same scope, plan and decisions. Check the original specialist reports,
list outstanding implementation risks and state the exact release boundary.
A table alone grants no approval. Run the phase Gate and final `verify_gate.py
--root . --all` after review. Report deferred IDs separately from RTL results.
