# P1 review

Verdict: PASS

The 12 clauses map to 11 functional requirements and one throughput
requirement. Neither write channel can wait for its counterpart to become
ready. Both response slots may stall independently. The collision clause
defines a simultaneous access even when the write halves arrived apart.
All byte masks, misalignment, unused address bits and reset during stalls
have defined outcomes. No unresolved product choices remain for this example.
