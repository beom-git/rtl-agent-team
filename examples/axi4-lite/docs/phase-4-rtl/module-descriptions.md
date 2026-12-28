axi_lite_regs implements the complete slave port. AW and W buffers each
track one saved payload. The read response register has its own valid bit.
All state is local and resettable. Protection inputs are deliberately unused.
See rtl/filelist_top.f for the synthesis entry point.
