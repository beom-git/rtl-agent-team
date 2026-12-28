sim/tb_axi_lite_regs.cpp drives split, coincident and backpressured transfers.
Before and after each rising edge check every response and READY signal.
A C11 bank scoreboard runs reads before writes. Finish by draining pending
requests and reading all four words. Seed 7 is the unit run. P5 reuses the
compiled model with the configured regression seeds.
