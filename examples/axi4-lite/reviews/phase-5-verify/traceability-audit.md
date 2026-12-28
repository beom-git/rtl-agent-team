# P5 traceability audit

Verdict: PASS

Check every row against the selected runs in docs/05_DV/metadata/judgment.json.
Each comparison must be observed with no mismatches. See sim/verification-points.json for trigger and oracle.

| P3 AC | Measured point | Required outcome |
|---|---|---|
| AC-3-reset | axi.reset | Discard partial writes, clear both VALID outputs and clear all four registers. |
| AC-3-aw_first | axi.aw_first | Hold off a second AW, accept the paired W and return exactly one response. |
| AC-3-w_first | axi.w_first | Hold off a second W, retain data and mask until AW is accepted. |
| AC-3-paired | axi.paired | Present BVALID on the following cycle with the model response. |
| AC-3-masked | axi.masked | Only strobed little-endian lanes change. Exercise all 16 masks including zero. |
| AC-3-read | axi.read | Present RVALID on the following cycle with the selected 32-bit value. |
| AC-3-bad_write | axi.bad_write | Return SLVERR and preserve the complete bank. |
| AC-3-bad_read | axi.bad_read | Return SLVERR with zero data. |
| AC-3-b_stall | axi.b_stall | Hold BVALID and BRESP stable and block further writes. |
| AC-3-r_stall | axi.r_stall | Hold RVALID, RDATA and RRESP stable and block further reads. |
| AC-3-collision | axi.collision | Return the pre-write value. Read back the new value on a later transfer. |
| AC-3-cadence | axi.cadence | Complete one read and one write every two clocks after fill. |
