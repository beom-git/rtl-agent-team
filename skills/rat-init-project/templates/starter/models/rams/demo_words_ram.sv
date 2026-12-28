// Replace this fixed 16 x 8 resource as a unit. Read old data on writes.
module demo_words_ram (
  input  logic       clk,
  input  logic       i_ce,
  input  logic       i_we,
  input  logic [3:0] i_addr,
  input  logic [7:0] i_wdata,
  output logic [7:0] o_rdata
);
  demo_ram_1rw #(
    .DEPTH (16),
    .WIDTH (8)
  ) u_mem_words (
    .clk     (clk),
    .i_ce    (i_ce),
    .i_we    (i_we),
    .i_addr  (i_addr),
    .i_wdata (i_wdata),
    .o_rdata (o_rdata)
  );
endmodule
