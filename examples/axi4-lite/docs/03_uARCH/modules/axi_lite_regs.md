# axi_lite_regs

Single rising-edge domain. Reset assertion clears all slots and the four
32-bit words asynchronously. Release is synchronous at the system boundary.
On each edge accept a channel iff VALID and READY. AWREADY is true with no
saved address and no BVALID. WREADY uses the corresponding data flag.
ARREADY is true with no RVALID. READY during reset is immaterial to a transfer.

A write joins (saved AW or new AW) with (saved W or new W) when B is empty.
Select saved payloads first. Clear both occupancy bits on commit. Use
addr[3:2] only when upper nibble and bits [1:0] are zero. Each asserted
WSTRB bit writes one lane. Invalid writes have no effect. Capture BRESP
and hold it to retirement. R captures the addressed old value or zero
on error. No response retires at the same edge it is created.

There are no encoded FSMs, pipelines across domains or external RAMs.
REQ-U traceability is in ../metadata/iron-requirements.json. SystemC TLM models one
serialized request stream with 1 ns per logical cycle. It tests response
and issue timing under no stalls. Pin-level overlap is checked against RTL.

See [module plan](../metadata/module-plan.json) for the group boundary and register-only implementation.

## Module boundary and observations

Keep the join, masked register bank and read capture together. They share
the pre-update value at the same edge. A second pipeline stage would change
the required response timing. Reset dominates all acceptance and commit events.
The top wrapper carries the selected port names without owning state.

| ID | Scenario | Observable result |
|---|---|---|
| REQ-U-001 | Reset during AW-only, W-only or pending responses | Discard partial writes, clear both VALID outputs and clear all four registers. |
| REQ-U-002 | Address accepted before data | Hold off a second AW, accept the paired W and return exactly one response. |
| REQ-U-003 | Data accepted before address | Hold off a second W, retain data and mask until AW is accepted. |
| REQ-U-004 | Both halves accepted on one edge | Present BVALID on the following cycle with the model response. |
| REQ-U-005 | Aligned write followed by readback | Only strobed little-endian lanes change. Exercise all 16 masks including zero. |
| REQ-U-006 | Accepted read | Present RVALID on the following cycle with the selected 32-bit value. |
| REQ-U-007 | Unmapped or misaligned write | Return SLVERR and preserve the complete bank. |
| REQ-U-008 | Unmapped or misaligned read | Return SLVERR with zero data. |
| REQ-U-009 | BVALID with BREADY low | Hold BVALID and BRESP stable and block further writes. |
| REQ-U-010 | RVALID with RREADY low | Hold RVALID, RDATA and RRESP stable and block further reads. |
| REQ-U-011 | Read accepted at the same edge as a write commits to the same word | Return the pre-write value. Read back the new value on a later transfer. |
| REQ-U-012 | Continuous simultaneous reads and writes with both response channels ready | Complete one read and one write every two clocks after fill. |

## Port declarations

- `input logic clk`
- `input logic rst_n`
- `input logic [7:0] i_awaddr`
- `input logic [2:0] i_awprot`
- `input logic i_awvalid`
- `output logic o_awready`
- `input logic [31:0] i_wdata`
- `input logic [3:0] i_wstrb`
- `input logic i_wvalid`
- `output logic o_wready`
- `output logic [1:0] o_bresp`
- `output logic o_bvalid`
- `input logic i_bready`
- `input logic [7:0] i_araddr`
- `input logic [2:0] i_arprot`
- `input logic i_arvalid`
- `output logic o_arready`
- `output logic [31:0] o_rdata`
- `output logic [1:0] o_rresp`
- `output logic o_rvalid`
- `input logic i_rready`
