# Microarchitecture review

Verdict: PASS

A saved half keeps its own READY low while allowing the other half.
The old bank drives a same-edge read. No next-state input feeds READY.
The byte-array TLM target uses a separate decoder and all 16 enable masks.
All transaction comparisons and latency assertions must succeed before P4.
The TLM model does not replace pin-level stall and reset checks.
