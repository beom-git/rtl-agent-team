# Future changes

1. If integration requires one transfer per clock, provision additional
   buffering first. Update the throughput contract and prove ordering across
   simultaneous push and pop. The current retirement bubble is intentional.
2. For a privileged peripheral define how ARPROT and AWPROT affect access
   and test rejected requests. The scratch example relies on the fabric.
3. Before production, supply a cell library, clock and I/O constraints,
   perform timing analysis and verify reset release at the system boundary.

CC2 classified these as future requirements. None changes this example's
compliance verdict.
