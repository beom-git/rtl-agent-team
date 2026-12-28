# Block-Parallel Interface Policy

Use the approved P3 module and model contracts. Freeze actual interfaces,
`rtl/<ip>_top_pkg.sv`, `rtl/<ip>_top_wrapper.sv`, shared source lists and
model bindings before splitting the approved work. Follow runtime/block-handoff.md.
Use interface files only where the selected design defines them.

## Timing Contract Format

Every interface file MUST contain a timing contract as a structured comment block
immediately after the interface declaration header:

```systemverilog
// TIMING CONTRACT (Phase 3 locked):
//   Handshake: valid/ready, 1-cycle latency
//   Throughput: N pixels/cycle (or N coefficients/cycle)
//   Backpressure: ready deasserts within M cycles max
//   Pipeline depth: K stages from valid to data stable
//   Clock domain: {domain}_clk (or clk if single-domain)
```

Timing contracts are authored during Phase 3 (uArch) and locked before Phase 4.
Any timing contract change during Phase 4 requires coordinator approval and
re-verification of both source and destination blocks.

## Freeze verification

Compare the grant and hashes before and after work and at every merge.
On any mismatch hold affected blocks, preserve the diff and request a change
decision. On approval regenerate the baseline and reverify both sides.

## Handshake Protocols

### Valid/Ready Protocol

Where the approved protocol uses valid/ready:

```
- Source asserts `valid` when data is available
- Destination asserts `ready` when it can accept data
- Transfer occurs on the cycle where BOTH valid AND ready are high
- Source MUST NOT deassert valid once asserted (until transfer completes)
- Source data MUST remain stable while valid is high and ready is low
```

### Backpressure Rules

- Destination MAY deassert `ready` at any time to apply backpressure
- Source MUST respect backpressure — no data loss on ready deassertion
- Maximum backpressure duration is specified per-interface in the timing contract
- If backpressure exceeds the specified maximum, report a contract violation and apply the specified response

### Multi-Beat Transfers

For interfaces carrying multi-beat data (e.g., coefficient blocks, pixel rows):

```
- `valid` asserts on first beat, stays high until last beat
- `last` signal indicates final beat of the transfer
- `ready` can deassert between beats (stall mid-transfer is allowed)
- Transfer length is fixed per interface (as defined by the P3 contract)
```
