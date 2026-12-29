# Scope and decision

A CPU-visible scratch bank demonstrates independent AXI4-Lite channel
handshakes. Use one slot per direction to bound storage and simplify
ordering. Read-before-write resolves a same-edge access without bypass.
The upstream interconnect supplies synchronous reset release and address
window selection. No privilege or side-effect registers are implied.
