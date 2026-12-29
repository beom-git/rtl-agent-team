# response · 1 ns

![Model](sequence.svg)

[WaveDrom](../metadata/wavedrom.json) · [Oracle](reference.txt)

## Control

```mermaid
stateDiagram-v2
    [*] --> Empty : reset
    Empty --> Address : AW only
    Empty --> Data : W only
    Empty --> Response : AW and W
    Address --> Response : W arrives
    Data --> Response : AW arrives
    Response --> Response : B stalled
    Response --> Empty : B accepted
```
