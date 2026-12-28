// Generic synchronous RAM. DEPTH >= 2. No reset. Read old data on collision.
module demo_ram_1rw #(
  parameter int DEPTH = 256,
  parameter int WIDTH = 32
) (
  input  logic                    clk,
  input  logic                    i_ce,
  input  logic                    i_we,
  input  logic [$clog2(DEPTH)-1:0] i_addr,
  input  logic [WIDTH-1:0]        i_wdata,
  output logic [WIDTH-1:0]        o_rdata
);
  logic [WIDTH-1:0] mem [0:DEPTH-1];
  always_ff @(posedge clk) begin
    if (i_ce) begin
      if (i_we) mem[i_addr] <= i_wdata;
      o_rdata <= mem[i_addr];  // 1-cycle read latency
    end
  end
endmodule
