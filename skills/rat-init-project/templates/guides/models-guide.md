# Replaceable technology resources

Ship only portable generic SystemVerilog. Read rtl/AGENTS.md for the phase
records, filelists and IP namespace. Classify by the resource being replaced.

| P3 kind | Directory | Example | Boundary |
|---|---|---|---|
| cell | cells | uart_sync2, uart_icg | Synchronizer, gate or other cell |
| primitive | rams | uart_ram_1r1w | Parameterized WIDTH and DEPTH, ports 1rw, 1r1w, 1r1w_dc or 2rw |
| ram | rams | uart_tx_fifo_ram | Fixed-purpose SRAM replacement with stable pins |
| module | modules | cpu_multiplier | Complete replaceable operator, ECC or FIFO IP |

Use a unique, fixed-interface wrapper per independently replaceable memory.
Instantiate the generic primitive in that wrapper with literal named WIDTH
and DEPTH from P3. Equal sizes may still have different mapping needs. Reuse
one wrapper across identical channels if they share the mapping. Functional
RTL instantiates the unique wrapper, never a raw memory primitive. Keep FIFO
control in RTL when replacing only storage. Small local register banks can
stay in RTL. Only create models/modules when an entire block is swappable.

An integrator may replace one implementation behind its existing interface,
for example with a compiled SRAM or a DesignWare operator. Deliver no vendor
libraries, process branches or target folders. Keep vendor types out of RTL.
Preserve clocks, reset, latency, throughput, enables, collision policy,
signedness, rounding and error semantics as applicable. If the contract
changes, reopen P3. Repeat functional checks and relevant CDC, timing and
library checks on the mapped design. Generic results do not certify mapping.

Keep UPF-inferred isolation, level shifting, retention, always-on buffers and
physical switches out of generic model libraries. Use `power/` for intent and
`sim/power/` for behavioral experiments only. Admit a pre-instantiated cell
only with an explicit requirement, an owner and a duplicate-insertion check.
See `.rat/framework/runtime/power-intent.md`.

<!-- rat-version: 1.1.0 -->
