# AXI4-Lite Slave RTL 구현

## 1. 소스와 계층

최상위 모듈은 [axi_lite_top_wrapper](../../rtl/axi_lite_top_wrapper.sv)다. [최상위 파일 목록](../../rtl/filelist_top.f)이 [모듈 파일 목록](../../rtl/filelist_axi_lite_regs.f)을 포함한다. 내부 기능은 [단일 모듈](agent/module-descriptions.md)에 구현했다.

## 2. 설계와 RTL 대응

[레지스터와 조합 논리 경로](modules/axi_lite_regs.md)

| 모듈 | 포트 | 구현 | 셀 수 | 해석 |
|---|---|---|---:|---|
| axi_lite_regs | i_wstrb | 바이트별 쓰기 허용 및 미선택 레인 보존 | 535 | 네 워드를 플립플롭으로 구현해 별도 RAM 매크로가 필요 없다 |

[Yosys 최종 통계](../../results/synth.txt)는 범용 셀 기준이다. 레지스터 변환 경고는 작은 뱅크의 병렬 읽기와 부분 갱신 구조에 부합한다. 공정 면적과 클록 한계는 이 값으로 산출할 수 없다.

| [uARCH 동작](../03_uARCH/modules/axi_lite_regs.md) | RTL 구현 |
|---|---|
| 분리 쓰기 | `aw_full`과 `w_full`로 수락 여부를 기록하고 `commit`에서 주소와 데이터를 한 번씩 소비한다. |
| 주소와 마스크 | `wr_hit`와 `wr_mask[lane]`이 모두 참인 바이트만 `words`에 쓴다. |
| 동일 주소 충돌 | REQ-U-011에 따라 별도 `always_ff` 블록에서 `o_rdata`에 쓰기 전 값을 샘플링한다. 뱅크 갱신에는 비차단 할당을 쓴다. |
| 응답 정체 | `o_bvalid`와 `o_rvalid`가 각각 같은 방향의 READY를 차단한다. |

## 3. Lint와 단위 시험

Verilator `--lint-only -Wall`을 통과했다. [단위 테스트벤치](../../sim/tb_axi_lite_regs.cpp)는 시드 7로 23,408사이클을 실행했다. C 모델과의 불일치는 0건이다. 실행 결과는 `sim/axi_unit_results.json`에 기록한다.

## 4. 검증 인계

[응답 유지 속성](agent/stream-b-sva-skeletons.md), [CDC 사전 점검](agent/stream-b-cdc-preliminary.md), [테스트벤치 구성](agent/stream-b-tb-skeletons.md)을 P5에 전달한다. 후속 회귀 시험에서는 분리 쓰기와 리셋 중단을 포함한 12개 검증 지점을 확인한다.

[물리 구현 입력 목록](metadata/physical-inputs.json)은 현재 파일 목록과 RTL, 합성 결과의 해시를 고정한다.
