# [axi_lite_regs](../../../rtl/axi_lite_regs/axi_lite_regs.sv)

rst_n clears bank and both slots

Reset wins over transfers

| Function | Signal | Condition | Effect |
| --- | --- | --- | --- |
| State | aw_full | AW 수락 후 W 대기 | 주소 중복 수락 차단 |
| State | w_full | W만 수락 | 데이터 중복 수락 차단 |
| State | aw_addr | take_aw | 먼저 도착한 주소 8비트 저장 |
| State | w_data | take_w | 데이터 32비트 보관 |
| State | w_mask | take_w | 활성 바이트 4비트 보관 |
| State | words | commit 및 유효 주소 | 네 워드 중 선택된 바이트만 갱신 |
| State | o_bvalid | commit | 응답 수락까지 유지 |
| State | o_bresp | commit | 주소 판정 저장 |
| State | o_rvalid | AR 수락 | 읽기 응답 수락까지 유지 |
| State | o_rresp | AR 수락 | 읽기 주소 판정 저장 |
| State | o_rdata | AR 수락 | 쓰기 전 값 저장 |
| Combinational | commit | 두 조각 확보 | 쓰기 확정 |
| Combinational | wr_hit | 상위 및 하위 주소 검사 | 범위와 정렬을 모두 통과해야 갱신 |
| Combinational | rd_hit | 읽기 주소 검사 | 오류 시 데이터 0 선택 |

검토 대상은 주소 선택, 쓰기 디코드, 레인 허용을 거쳐 뱅크로 가는 경로다. 합성 결과만으로 임계 지연을 결정할 수 없다.
