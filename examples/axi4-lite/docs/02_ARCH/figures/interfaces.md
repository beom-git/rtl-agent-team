# axi_lite · Interfaces

```mermaid
flowchart LR
    G0["axi_lite_regs"]
    X1(["master"])
    X1 -->|AWADDR AWPROT AWVALID| G0
    X1 -->|WDATA WSTRB WVALID| G0
    G0 -->|AWREADY WREADY ARREADY| X1
    G0 -->|BVALID BRESP| X1
    X1 -->|ARADDR ARPROT ARVALID| G0
    G0 -->|RDATA RRESP RVALID| X1
    X1 -->|BREADY RREADY| G0
```

| Source | Sink | Bundle | Domain | Transfer rule |
| --- | --- | --- | --- | --- |
| ext_master | axi_lite_regs | AWADDR AWPROT AWVALID | clk | AWREADY인 에지에서 주소를 보관한다. |
| ext_master | axi_lite_regs | WDATA WSTRB WVALID | clk | WREADY인 에지에서 데이터와 바이트 선택을 보관한다. |
| axi_lite_regs | ext_master | AWREADY WREADY ARREADY | clk | 응답 정체 시 같은 방향의 다음 수락을 막는다. |
| axi_lite_regs | ext_master | BVALID BRESP | clk | 쓰기 두 조각을 결합한 후 BREADY까지 유지한다. |
| ext_master | axi_lite_regs | ARADDR ARPROT ARVALID | clk | ARREADY와 동시에 수락한다. |
| axi_lite_regs | ext_master | RDATA RRESP RVALID | clk | 쓰기 전 값을 전달하고 RREADY까지 유지한다. |
| ext_master | axi_lite_regs | BREADY RREADY | clk | 읽기와 쓰기 응답은 독립적으로 수락한다. |

| Group | Responsibility | State |
| --- | --- | --- |
| axi_lite_regs | Assemble independent AXI transfers, update scratch registers and retain responses atomically. | aw_slot, w_slot, words, read_response, write_response |
