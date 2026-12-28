# Design review

Verdict: PASS

Read and write can progress independently. Saving AW or W individually
avoids coupling a manager's VALID schedule to the other channel. An empty
slot accepts in one cycle. Registered responses cost a retirement cycle.
Check the one-transfer-per-two-clocks constraint before system integration.

There are no privilege checks. The interconnect must filter unauthorized
traffic. The endpoint reports SLVERR within its window. Only the surrounding
fabric can report decode errors outside that window. Reset deassertion is
an integration responsibility. No silicon timing guarantee is inferred.

CC1 reconciled the four-word map and response-slot behavior with the code review.
CC2 checked that the notes and recommendations preserve the P1 issue rate
and distinguish bounded safety checks from unbounded protocol compliance.

The integration wrapper wires the five channels to axi_lite_regs. One group owns the slots, responses and resettable words. No SRAM, vendor cell or replaceable operator is required.
