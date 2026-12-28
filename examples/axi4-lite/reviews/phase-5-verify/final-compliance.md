# AXI4-Lite example compliance

Verdict: PASS

## Functional closure

Each of the five configured seeds passed the complete directed sequence,
20,000 randomized cycles and a drain. The C scoreboard observed 37,124
accepted reads and 30,220 committed writes in 117,040 active test cycles.
The counts include the reset-interruption test and need not equal retired
responses. No data, response or channel-lifetime mismatch was observed.
All 12 contracted outcomes and 16 readback mask cases were reached per seed.
See sim/regression.json and docs/05_DV/metadata/verification-tracker.json.

## Structural checks

The baseline has 7/7 line points, 12/12 branch points and 432/436 toggle
points. BRESP[0] and RRESP[0] stay zero for both 00 and 10 at the wrapper
and group boundaries. Raw and adjusted
coverage are identical. No bins were waived. There is no encoded FSM.
No multi-clock paths exist. The initiator must synchronize reset release.

Yosys synthesized the single top and passed structural checks. A 12-step
SAT check with zero initial state and unconstrained bus inputs found no
violation of the modeled response lifetime, slot, reset or stall properties.
This bound is finite. The C scoreboard checks data, including same-word
collisions. No external interconnect, PDK, timing library or physical
constraints were supplied. Physical timing and silicon sign-off are outside
this example. Integration is exercised at the complete slave port.
