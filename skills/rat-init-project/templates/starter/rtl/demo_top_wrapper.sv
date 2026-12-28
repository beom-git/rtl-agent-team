module demo_top_wrapper (
  input  logic               clk,
  input  logic               rst_n,
  input  logic               i_run_async,
  input  logic               i_ce,
  input  logic               i_we,
  input  demo_top_pkg::addr_t i_raddr,
  input  demo_top_pkg::data_t i_wdata,
  output demo_top_pkg::data_t o_rdata
);
  logic run_sync;
  logic gated_clk;

  demo_sync2 u_run_sync (
    .clk     (clk),
    .rst_n   (rst_n),
    .i_async (i_run_async),
    .o_sync  (run_sync)
  );

  demo_icg u_clk_gate (
    .clk       (clk),
    .i_enable  (run_sync),
    .gated_clk (gated_clk)
  );

  demo_buffer u_buffer (
    .clk     (gated_clk),
    .rst_n   (rst_n),
    .i_ce    (i_ce),
    .i_we    (i_we),
    .i_raddr (i_raddr),
    .i_wdata (i_wdata),
    .o_rdata (o_rdata)
  );
endmodule
