# Spec traceability

| Requirement | Contract | Oracle |
|---|---|---|
| REQ-F-001 | [reset](../../specs/design.md#reset) | Discard partial writes, clear both VALID outputs and clear all four registers. |
| REQ-F-002 | [aw_first](../../specs/design.md#aw_first) | Hold off a second AW, accept the paired W and return exactly one response. |
| REQ-F-003 | [w_first](../../specs/design.md#w_first) | Hold off a second W, retain data and mask until AW is accepted. |
| REQ-F-004 | [paired](../../specs/design.md#paired) | Present BVALID on the following cycle with the model response. |
| REQ-F-005 | [masked](../../specs/design.md#masked) | Only strobed little-endian lanes change. Exercise all 16 masks including zero. |
| REQ-F-006 | [read](../../specs/design.md#read) | Present RVALID on the following cycle with the selected 32-bit value. |
| REQ-F-007 | [bad_write](../../specs/design.md#bad_write) | Return SLVERR and preserve the complete bank. |
| REQ-F-008 | [bad_read](../../specs/design.md#bad_read) | Return SLVERR with zero data. |
| REQ-F-009 | [b_stall](../../specs/design.md#b_stall) | Hold BVALID and BRESP stable and block further writes. |
| REQ-F-010 | [r_stall](../../specs/design.md#r_stall) | Hold RVALID, RDATA and RRESP stable and block further reads. |
| REQ-F-011 | [collision](../../specs/design.md#collision) | Return the pre-write value. Read back the new value on a later transfer. |
| REQ-P-012 | [cadence](../../specs/design.md#cadence) | Complete one read and one write every two clocks after fill. |
