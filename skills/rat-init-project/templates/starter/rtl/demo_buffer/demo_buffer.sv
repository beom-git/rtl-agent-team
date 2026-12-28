// Writes fill successive words starting at address zero. Reads use i_raddr.
module demo_buffer (
  input  logic               clk,
  input  logic               rst_n,
  input  logic               i_ce,
  input  logic               i_we,
  input  demo_top_pkg::addr_t i_raddr,
  input  demo_top_pkg::data_t i_wdata,
  output demo_top_pkg::data_t o_rdata
);
  demo_top_pkg::addr_t write_index;

  demo_write_index u_write_index (
    .clk       (clk),
    .rst_n     (rst_n),
    .i_advance (i_ce && i_we),
    .o_index   (write_index)
  );

  demo_words_ram u_mem_words (
    .clk     (clk),
    .i_ce    (i_ce),
    .i_we    (i_we),
    .i_addr  (i_we ? write_index : i_raddr),
    .i_wdata (i_wdata),
    .o_rdata (o_rdata)
  );
endmodule
