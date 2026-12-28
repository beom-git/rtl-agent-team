# AXI4-Lite register slave

Implement one AXI4-Lite slave port on clk with 32-bit data, 8-bit byte addresses
and four 32-bit RW scratch registers at 0x00, 0x04, 0x08 and 0x0c. Reset
asserts asynchronously, releases synchronously and takes priority over traffic.
AWPROT and ARPROT are accepted without access filtering. The local address
decoder rejects every other address, including offsets inside a word.
OKAY is 00 and SLVERR is 10. READY cannot depend on any channel input.
One read and one write may be in flight concurrently. A response handshake
frees its slot for the next cycle. VALID must persist until handshake or reset.

The channel model follows [Arm IHI 0022H, A3 and B1](https://developer.arm.com/documentation/ihi0022/h/).
The map, alignment policy, collision rule and issue rate are local design choices.
No interrupts, ID ports, bursts, CDC, software driver or process-specific clock target.

## reset

Reset during AW-only, W-only or pending responses. Discard partial writes, clear both VALID outputs and clear all four registers.

## aw_first

Address accepted before data. Hold off a second AW, accept the paired W and return exactly one response.

## w_first

Data accepted before address. Hold off a second W, retain data and mask until AW is accepted.

## paired

Both halves accepted on one edge. Present BVALID on the following cycle with the model response.

## masked

Aligned write followed by readback. Only strobed little-endian lanes change. Exercise all 16 masks including zero.

## read

Accepted read. Present RVALID on the following cycle with the selected 32-bit value.

## bad_write

Unmapped or misaligned write. Return SLVERR and preserve the complete bank.

## bad_read

Unmapped or misaligned read. Return SLVERR with zero data.

## b_stall

BVALID with BREADY low. Hold BVALID and BRESP stable and block further writes.

## r_stall

RVALID with RREADY low. Hold RVALID, RDATA and RRESP stable and block further reads.

## collision

Read accepted at the same edge as a write commits to the same word. Return the pre-write value. Read back the new value on a later transfer.

## cadence

Continuous simultaneous reads and writes with both response channels ready. Complete one read and one write every two clocks after fill.
