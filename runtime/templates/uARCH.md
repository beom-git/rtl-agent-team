# {{project}} uARCH {{version}}

## 1. Module contracts

<!-- `uarch-designer` — Interfaces, widths, ownership and REQ-U mapping in `modules/*.md`. -->
{{decision_and_evidence}}

## 2. Datapath and control

<!-- Trace a frozen vector from launch to response. Check the binary WaveDrom lanes, delay and reachable behavior states against edge priority. Explain any stateless case. Link `timing/sequence.md` and embed `timing/sequence.svg` after rendering. -->

<!-- `uarch-designer` — Storage, state transitions, pipeline stages, backpressure and hazards. -->
{{decision_and_evidence}}

## 3. Cycle timing and domains

<!-- `uarch-designer` — Edge ordering, reset priority, clock domains and protocol assignments. -->
<!-- Trace one frozen case edge by edge. Show pre-edge values and post-edge effects, including coincident updates or the zero-stage path. -->
{{decision_and_evidence}}

| Vector | Delay | Unit | Launch | Sampling or output |
|---|---|---|---|---|
| {{key}} | {{value}} | {{detail}} | {{context}} | {{consequence}} |

## 4. BFM validation

<!-- `bfm-dev` — Build, reference comparison and observed latency or interface logs from `bfm/`. -->
<!-- Reconcile launch and capture edges, reset release and power sequencing with the P2 site plan. Identify the physical assumptions outside cycle-model evidence. -->
{{decision_and_evidence}}
