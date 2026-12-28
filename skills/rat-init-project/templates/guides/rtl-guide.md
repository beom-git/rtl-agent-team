# RTL hierarchy and integration contract

Use one IP-scoped namespace in lower snake_case. Substitute the actual IP name
for `<ip>`, including on generic resources, so independently delivered IPs can
compile together. One declaration per matching .sv file. Use u_ instances,
gen_ generate labels, i_/o_/io_ ports, clk and rst_n (domain_clk,
domain_rst_n for multiple domains), ALL_CAPS parameters and L_ localparams.

## P1 to P2. Functional responsibility

Record implementation_constraints in docs/01_SPEC/metadata/judgment.json.
State the known target, portability and clock/reset or memory constraints.
Say when no target is specified. Trace each P1 ID to at least one group.
Choose groups by cohesive observable behavior, state and side effects. Check
whether the interface stays stable when the implementation changes. Each
state has one writer group. Other groups consume transactions or status.
Avoid leaking FSM encodings and internal pointers across boundaries.
Define clocks, reset, backpressure, latency and error semantics. Record CDC
boundaries without automatically creating a group per clock. Revisit P2
if grouping needs to change.

Write docs/02_ARCH/metadata/functional-groups.json. Use global state names,
an empty states array for a combinational group and actual P1 IDs.

```json
{"ip":"uart","groups":[
  {"name":"uart_buffer","responsibility":"Queue received bytes",
   "requirements":["REQ-F-001"],"states":["rx_head","rx_tail","rx_level"],
   "interface":"Accept completed frames, pop once per accepted CSR read"}
]}
```

Example for a larger UART. CSR owns settings, software side effects and IRQ
pending. Core owns baud timing and frame processing. Buffer owns both queues,
pointers and watermark comparisons. Frame errors travel with data. Add safety
only for specified diagnostic behavior. Derive names and count for each IP.

## P3. Module boundaries

Give each group a same-named entry module. A single leaf can be the entry.
Separate concurrent FSMs, independently testable datapaths, pipelines, CDC,
reusable hardware and resource adapters when they have a clear timing and
I/O contract. TX and RX can run concurrently inside uart_core. Keep a TX
bit counter, shift register and parity XOR local when they share the same
control. Use functions or generate for repetition. Avoid fixed line counts
and forwarding layers without a contract.

Write docs/03_uARCH/metadata/module-plan.json. Link detailed behavior in
modules/*.md. This fragment covers the buffer above.

```json
{"modules":[
  {"name":"uart_buffer","group":"uart_buffer",
   "rationale":"One writer and reader share occupancy and flush priority",
   "interface":"Push, pop, level and data","timing":"One cycle read, reset empties"}
],"models":[
  {"kind":"primitive","name":"uart_ram_1r1w","interface":"Independent read and write",
   "timing":"Registered read, old word on collision","reset":"No array reset"},
  {"kind":"ram","name":"uart_rx_fifo_ram","ports":"1r1w","depth":16,"width":10,
   "latency":1,"clocks":"clk","mask":"none","collision":"Controller prevents alias",
   "interface":"8 data and 2 error bits","timing":"One cycle, hold when disabled",
   "reset":"Ignore data until valid","point":"rx.queue"}
]}
```

Use models: [] when there is no replaceable hardware. Each cell, unique ram
and optional module needs a point ID for a P3 assertion or scoreboard in
sim/verification-points.json. Include docs/03_uARCH/metadata/module-plan.json
in the point inputs to bind the measured outcome to the resource contract.
Only a run compiling every model linked to that point can satisfy it.
Specify throughput and stall behavior in timing.
The primitive inherits verification through its use in the unique RAM.

## P4. Release layout and compile order

```text
rtl/
  <ip>_top_pkg.sv
  <ip>_top_wrapper.sv
  <ip>_<group>/<ip>_<group>.sv
  <ip>_<group>/<ip>_<function>.sv
  filelist_<ip>_<group>.f
  filelist_top.f
models/
  cells/<ip>_<cell>.sv
  rams/<ip>_ram_<ports>.sv
  rams/<ip>_<purpose>_ram.sv
  modules/<ip>_<function>.sv    (optional)
  filelist_models.f             (when used)
```

The wrapper connects external ports, group entries, clocks, resets, optional
features and tie-offs. Keep algorithms and state inside groups. Put shared
types and constants in the package and private declarations in their owner.
Compile from project root. List the package first, then -f models/filelist_models.f
if needed, one -f rtl/filelist_<ip>_<group>.f per group, then the wrapper.
Each nested list contains only its own sources, dependencies first. Compile
each source once. Supply shared dependencies first for standalone group tests.
Use rtl/filelist_top.f for lint, simulation and synthesis. Replace the entire
demo example including its lists and TB when implementing a real project.

## P5 and P6. Evidence

Snapshot before changing HDL. Lint and simulate the actual top and lists.
Check owner-side effects, stalls, reset, clock crossings and every model
contract using measured P5 points. Include alias, mask and read latency cases
where applicable. Rerun on changes to either tree. Review P2 to P3 to source
consistency, integration assumptions and the limits of generic evidence.
See models/AGENTS.md and .rat/rules/rtl-verification-gate.md.

<!-- rat-version: 1.2.1 -->
