# Technology-independent power delivery

Use this contract for `power_intent: true`. Keep all JSON in the owning
phase's `metadata/` directory. Budget-only projects continue to use the
measurement branch of [the domain contract](domain-contract.md).

## P1 SPEC

Declare `controller` as `external`, `local` or `ppu_pcsm` in `domain-scope.json`.
Choose `power_flow` from the table below before implementation. A missing tool
does not justify changing the selected scope. State the control boundary, supply
availability, allowed modes, preservation needs and service after restart.
Record any mandatory physical acceptance criteria separately.

## P2 ARCH

Write `power-control.json` beside the domain maps. Common fields are `controller`,
`policy_owner`, `control_supply` (a declared live supply) and `sequence`.
Use an external controller when the IP owns only a device endpoint.
Document which mode combinations maintain the controls and retained data.

The optional `ppu_pcsm` profile uses the responsibilities described by
[Arm PPU Architecture v1.1, sections 2.2 and 4.1.6](https://documentation-service.arm.com/static/5f873177f86e16515cdb6d99).
The profile supports an observed OFF/ON round trip. It does not certify Arm
compliance or supply a PPU implementation. Example:

```json
{
  "controller": "ppu_pcsm",
  "policy_owner": "SoC PPU",
  "pcsm_owner": "SoC switch sequencer",
  "control_supply": "AON",
  "switched_supply": "SW",
  "device_channel": "Q",
  "pcsm_channel": "P",
  "quiescence": "Stop admission, finish or cancel all work, acknowledge idle",
  "switch_feedback": "Wait for the real supply status",
  "retention": "Reset all switched state on wake",
  "sequence": "Quiesce, isolate, reset, switch off. Power up before resuming service."
}
```

The PPU handles policy, the device Q- or P-Channel and functional controls such
as isolation, clock enable and reset. The technology-specific PCSM sequences
switches and retention under PPU direction. Its separate P-Channel uses
PCSMPSTATE[15:0], PCSMPREQ and PCSMPACCEPT without PDENY or PACTIVE.
Specify control clock/reset ownership, domain crossings and power-up defaults.
Both roles may be outside the reusable IP. Avoid introducing an internal PMU
or duplicating controller logic when only a device interface is required.

## P3 uARCH

In `power-crossings.json` keep the common path fields. Record one
`implementation` per path. Insertion ownership is independent of simulation.

- `UPF_INSERTED` is the normal strategy. Specify `strategy` and `strategy_type`
  (`isolation` by default or `level_shifter`). Isolation also needs `control`,
  `sense` (high or low) and a binary `clamp`. Set `location` on each inserted strategy and `supply` on isolation
  (declared domain supply handle such as `AON.primary`). Match literal `-location`
  and `-isolation_supply`. Declare a combined path using `level_shifter_strategy`
  and `level_shifter_location` on its isolation entry. Validate actual rail
  availability and any technology-specific options with the integration tools.
- `RTL_INSTANTIATED` requires a `rationale` for a hard or pre-bound interface.
  Confirm automatic insertion is disabled for this path.
- `NONE` requires a `rationale` explaining why no cell is needed in any legal mode.
  Neither exception may declare an automatic `strategy`.

For the Arm profile add a `transition` object describing `shutdown`, `restart`,
`denial` and `timeout`. Specify exact drain/abort priority, isolation boundaries,
stopped clocks, feedback, safe failure state, restore order and first valid transfer.
Device refusal must not initiate shutdown. Define additional retention/mode
tests for targets beyond this two-state observation profile.

## P4 RTL and power intent

Keep ordinary registers and direct functional connections. Put the entry UPF
in `power/`. Set `upf` and list any additional files in `upf_fragments` in
`domain-implementation.json`. Deliver technology-neutral strategies, domain
membership, supplies, mode definitions and control bindings for the selected scope.
The integrator owns library binding, voltage areas, switch arrays and power grid.
Do not generate a power model library. Never synthesize `sim/power/`.

For each power ID specify `file`, `source` and `destination`, for example
`{"file":"rtl/ip_top_wrapper.sv","source":"u_tx.o_valid","destination":"u_rx.i_valid"}`.
The endpoints must equal P3. Use explicit local named ports and simple named
nets in the same parent. For an explicit cell also supply `instance`, `input_pin`
and `output_pin`. The gate checks direct wiring or the declared intervening cell,
and literal UPF commands with `-domain` and `-applies_to inputs|outputs`.
The gate checks each endpoint's declared domain and any local literal `-elements`
or `-exclude_elements` list (instance or instance/port). It rejects automatic
strategies on exempt or pre-instantiated paths. Keep strategy scope explicit.
It checks the isolation signal, sense and value against P3. Keep one command
per logical line. Tcl expansion, arbitrary hierarchical expressions and physical
connectivity require external elaboration. Preserve original UPF and inspect
resolved strategy scope, exclusions and duplicate insertions with the site tools.

## P5 DV and implementation review

Add `power_flow` and `test_inputs` (project-relative input path to SHA-256)
to the measured power adapter record. Include the testbench, adapter and any
simulation-only models. Supply these exact PASS checks plus budget checks if needed.

| power_flow | Required checks | Evidence |
| --- | --- | --- |
| behavioral | intent_review, behavioral_transitions | Controlled corruption and recovery in a separate harness |
| native_upf | static_lp, upf_transitions | Native UPF static and power-aware simulation reports |
| mapped | static_lp, upf_transitions, cell_mapping, supply_connectivity | Native reports, actual inserted cells and supply connections |

For native and mapped flows provide `reports` keys `static_lp` and `native_sim`,
plus `mapping` and `pg` for mapped. Each distinct report is a .rpt or .log also hashed in
`test_inputs`. The configured adapter and reviewer must validate the actual
report semantics. Compare synthesis and ICC2 inventories, isolation/LS placement,
retained registers, live rails, supply pins and switch topology. Report gaps explicitly.

For `ppu_pcsm` require additional checks `device_quiescence`, `pcsm_handshake`
and `wake_service`. Preserve these sampled lines in the power adapter log:

```text
RAT_PCSM tick state_hex req accept device_idle isolated power_good
```

Emit actual samples, without a header. Tick increases strictly. OFF is 0000,
ON is 0008, flags are 0 or 1. Record every edge from request through return
to idle, including stalls. Require stable state, request/accept order
00 → 10 → 11 → 01 → 00 and an OFF then ON cycle. Require matching supply feedback from the first
assertion of accept through completion for this conservative profile.
Keep the device idle and isolated through
both handshakes. Also observe source corruption, destination clamp, late
acknowledgement and first service after wake. This monitor covers the specified
OFF/ON scenario only. Separately check device protocol, reset behavior and any
retention or additional state encodings required by the project.

## P6 REVIEW

Reconcile `power_flow` and `controller` along with result and review digests
in `domain-signoff.json` using `domain_evidence.py --signoff`. State implemented
and untested modes, supply assumptions and physical limits. Never promote a
behavioral result to native UPF, mapped implementation or silicon signoff.
