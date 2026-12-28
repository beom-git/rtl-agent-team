// Four 32-bit scratch words. One write and one read may independently stall.
module axi_lite_regs (
    input  logic        clk,
    input  logic        rst_n,
    input  logic [7:0]  i_awaddr,
    input  logic [2:0]  i_awprot,
    input  logic        i_awvalid,
    output logic        o_awready,
    input  logic [31:0] i_wdata,
    input  logic [3:0]  i_wstrb,
    input  logic        i_wvalid,
    output logic        o_wready,
    output logic [1:0]  o_bresp,
    output logic        o_bvalid,
    input  logic        i_bready,
    input  logic [7:0]  i_araddr,
    input  logic [2:0]  i_arprot,
    input  logic        i_arvalid,
    output logic        o_arready,
    output logic [31:0] o_rdata,
    output logic [1:0]  o_rresp,
    output logic        o_rvalid,
    input  logic        i_rready
);
  logic [31:0] words [0:3];
  logic        aw_full, w_full;
  logic [7:0]  aw_addr, wr_addr;
  logic [31:0] w_data, wr_data;
  logic [3:0]  w_mask, wr_mask;
  logic        take_aw, take_w, commit, wr_hit, rd_hit, unused_prot;

  assign unused_prot = ^{i_awprot, i_arprot};
  assign o_awready = !aw_full && !o_bvalid;
  assign o_wready = !w_full && !o_bvalid;
  assign o_arready = !o_rvalid;
  assign take_aw = o_awready && i_awvalid;
  assign take_w = o_wready && i_wvalid;
  assign commit = (aw_full || take_aw) && (w_full || take_w);
  assign wr_addr = aw_full ? aw_addr : i_awaddr;
  assign wr_data = w_full ? w_data : i_wdata;
  assign wr_mask = w_full ? w_mask : i_wstrb;
  assign wr_hit = {wr_addr[7:4], wr_addr[1:0]} == 6'd0;
  assign rd_hit = {i_araddr[7:4], i_araddr[1:0]} == 6'd0;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      aw_full <= 1'b0;
      w_full <= 1'b0;
      aw_addr <= '0;
      w_data <= '0;
      w_mask <= '0;
      o_bvalid <= 1'b0;
      o_bresp <= axi_lite_top_pkg::L_OKAY;
      for (int idx = 0; idx < 4; idx++) words[idx] <= '0;
    end else begin
      aw_full <= (aw_full || take_aw) && !commit;
      w_full <= (w_full || take_w) && !commit;
      if (take_aw) aw_addr <= i_awaddr;
      if (take_w) begin
        w_data <= i_wdata;
        w_mask <= i_wstrb;
      end
      if (commit) begin
        o_bvalid <= 1'b1;
        o_bresp <= wr_hit ? axi_lite_top_pkg::L_OKAY : axi_lite_top_pkg::L_SLVERR;
        for (int lane = 0; lane < 4; lane++) begin
          if (wr_hit && wr_mask[lane])
            words[wr_addr[3:2]][8*lane +: 8] <= wr_data[8*lane +: 8];
        end
      end else if (i_bready) begin
        o_bvalid <= 1'b0;
      end
    end
  end

  // Nonblocking updates give the read port pre-commit data on a collision.
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      o_rvalid <= 1'b0;
      o_rresp <= axi_lite_top_pkg::L_OKAY;
      o_rdata <= '0;
    end else if (o_arready && i_arvalid) begin
      o_rvalid <= 1'b1;
      o_rresp <= rd_hit ? axi_lite_top_pkg::L_OKAY : axi_lite_top_pkg::L_SLVERR;
      o_rdata <= rd_hit ? words[i_araddr[3:2]] : 32'b0;
    end else if (i_rready) begin
      o_rvalid <= 1'b0;
    end
  end
endmodule
