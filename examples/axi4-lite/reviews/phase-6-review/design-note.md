# AXI4-Lite slave design note

The example exposes four scratch words over one 32-bit AXI4-Lite slave port.
It has one clock, one active-low asynchronous reset, no memory macro and no
interrupts. The bus manager must release reset synchronously. For all 21
port names and widths see [the interface](../../docs/01_SPEC/metadata/io_definition.json).

![Figure 1. Request and response slots and the byte lanes of each scratch word.](figures/axi-lite.png)

[Editable drawing](figures/axi-lite.drawio) · [Vector image](figures/axi-lite.svg)

## Software view

| Byte offset | Register | Bits | Access | Reset |
|---|---|---|---|---|
| 0x00 | scratch0 | [31:0] software data | RW | 0 |
| 0x04 | scratch1 | [31:0] software data | RW | 0 |
| 0x08 | scratch2 | [31:0] software data | RW | 0 |
| 0x0c | scratch3 | [31:0] software data | RW | 0 |

Byte lane i covers bits 8i+7 down to 8i. A clear WSTRB[i] preserves the lane.
For example, writing 0xaabbccdd with mask 0x5 over 0x12345678 yields 0x12bb56dd.
Aligned mapped transfers return OKAY, even with a zero mask. Other addresses
return SLVERR, discard writes and read as zero. AWPROT and ARPROT are ignored.

## Operation

The diagram groups each channel with its VALID/READY handshake. An early AW
or W occupies its own holding register. When the second half arrives the
write commits immediately and B becomes valid for the next cycle. A new AR
captures pre-write data into R even when it collides with that commit. Each
response holds while stalled, independently of the other direction. The
single-slot choice avoids combinational READY paths at the cost of an
idle request cycle. See [cycle contract](../../docs/03_uARCH/modules/axi_lite_regs.md).

## Qualification

The SystemC transaction model matched C on 20,736 transfers. The unit seed
and five regression seeds exercised reset interruption, channel skew, stalls,
all write masks, invalid accesses and concurrent read/write. The 12-step
bounded safety check covers control lifetime and stall persistence.
Generic synthesis estimates 535 cells, including 210 flip-flops, with the
reference Yosys build. These counts are tool dependent. No frequency target
or cell library was applied. See [scope and measurements](../phase-5-verify/final-compliance.md).

CC2 verified the map, overlap behavior, latency, throughput, coverage scope
and cited artifacts against the two reviews and the P5 measurements.
