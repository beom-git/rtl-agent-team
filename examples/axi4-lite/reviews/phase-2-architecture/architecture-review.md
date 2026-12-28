# Architecture review

Verdict: PASS

Separating the halves prevents loss of early W data. One response slot per
direction prevents overwrites under stalls. Checking all address bits avoids
aliasing 0x10 to 0x00. The reference test uses explicit expected values,
including 0x12bb56dd, and exercises the full byte address space. There is no
external golden implementation. Throughput is a cycle contract only.
