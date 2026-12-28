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
