# Architecture

AW and W have independent one-entry holding registers. Their join commits
one word update and allocates a B response. An independent AR path captures
the old word into R. Neither direction accepts new work with an outstanding
response. Keeping one slot avoids tag storage and combinational feedback,
at the cost of a bubble on retirement. No SRAM or synchronous memory is needed.

The 128-bit bank is the only persistent software-visible state. Decode the
full byte address before selecting the word. Four enables control little-endian
byte lanes. Both protection fields are ignored by policy. No arithmetic,
rounding, saturation or lossy conversion is involved.

For each REQ-A, see upstream identifiers in metadata/iron-requirements.json. The C11
model defines transaction data and errors. Timing is defined by the hardware
contract. No process, SRAM macro, power budget or timing library is assumed.

See [functional ownership](../metadata/functional-groups.json) for the P1 allocation.

## Transaction boundaries

```mermaid
flowchart LR
    AW --> A[Address slot]
    W --> D[Data and strobe slot]
    A --> J[Join and decode]
    D --> J
    J -->|masked commit| MEM[Register bank]
    J --> B[Write response slot]
    AR --> R[Read response slot]
    MEM -->|pre-commit word| R
```
