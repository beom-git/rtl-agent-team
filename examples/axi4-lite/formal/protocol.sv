// Bounded protocol safety, one SAT time step per rising edge.
// Top inputs are arbitrary. No fairness or master progress assumptions.
module protocol (
    input logic clk, rst_n,
    input logic [7:0] i_awaddr, i_araddr,
    input logic [2:0] i_awprot, i_arprot,
    input logic [31:0] i_wdata,
    input logic [3:0] i_wstrb,
    input logic i_awvalid, i_wvalid, i_arvalid, i_rready, i_bready
);
  wire o_awready, o_wready, o_arready, o_bvalid, o_rvalid;
  wire [1:0] o_bresp, o_rresp;
  wire [31:0] o_rdata;
  axi_lite_top_wrapper u_slave (.*);

  logic saved_aw, saved_w, want_b, want_r;
  logic past_valid;
  wire aw = saved_aw || (i_awvalid && o_awready);
  wire wd = saved_w || (i_wvalid && o_wready);
  always @(posedge clk) begin
    past_valid <= 1'b1;
    if (!rst_n) begin
      saved_aw <= 0;
      saved_w <= 0;
      want_b <= 0;
      want_r <= 0;
      assert (!o_bvalid && !o_rvalid);
    end else begin
      assert (o_awready == (!saved_aw && !want_b));
      assert (o_wready == (!saved_w && !want_b));
      assert (o_arready == !want_r);
      assert (o_bvalid == want_b);
      assert (o_rvalid == want_r);
      saved_aw <= aw && !wd;
      saved_w <= wd && !aw;
      want_b <= (aw && wd) || (want_b && !i_bready);
      want_r <= (o_arready && i_arvalid) || (want_r && !i_rready);
      if (past_valid && $past(rst_n && o_bvalid && !i_bready))
        assert (o_bvalid && o_bresp == $past(o_bresp));
      if (past_valid && $past(rst_n && o_rvalid && !i_rready))
        assert (o_rvalid && {o_rresp, o_rdata} == $past({o_rresp, o_rdata}));
    end
  end
endmodule
