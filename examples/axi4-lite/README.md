# AXI4-Lite slave · P1–P6

This is a replay case for the framework. Its saved RTL, documents and reviews
let maintainers reproduce the pipeline. They do not set a documentation
standard or measure fresh agent generation. See the [agent evaluation
procedure](../../evals/README.md) for testing a change to a role.

The interface, timing and logic pages are versioned design examples. The replay regenerates them. Open the DV testcase index and review metrics under the output project after execution. Their evidence depends on newly selected simulator runs.

This example implements four 32-bit read/write scratch registers behind an
8-bit local byte address. AW and W arrive independently. The slave holds
stalled responses, preserves unstrobed bytes and permits an independent
read alongside a write. A same-edge collision returns the previous value.

## Documents

Start with the [P1 functional specification](docs/01_SPEC/AXI4_LITE_SPEC_v1.0.md)
and the [original input](specs/original/design.md). The numbered folders contain
the reader documents, internal handoffs under `agent/` and gate JSON under `metadata/`.
P5 generates its tracker and judgment in the replay project, bound to that run.

## 문서별 책임과 인계

단계별 오케스트레이터가 해당 단계의 문서를 취합한다. 아래는 작성과 검토의 역할 분담이며 실제 서명 기록은 별도 검토 자료에서 확인한다.

| 단계와 문서 | 총괄 | 장별 작성·검토 책임 |
|---|---|---|
| [P1 SPEC](docs/01_SPEC/AXI4_LITE_SPEC_v1.0.md) | `p1-research-orchestrator` | `spec-analyst`가 1~5장의 동작·포트·타이밍을 정의한다. `rtl-architect`가 원문 대비 누락과 모순을 검토한다. |
| [P2 ARCH](docs/02_ARCH/AXI4_LITE_ARCH_v1.0.md) | `p2-arch-orchestrator` | `arch-designer`가 1~3장의 블록과 대역폭을, `ref-model-dev`가 4장의 C 모델을 맡는다. `rtl-architect`가 구조 검토를 총괄한다. |
| [P3 uARCH](docs/03_uARCH/AXI4_LITE_uARCH_v1.0.md) | `p3-uarch-orchestrator` | `uarch-designer`가 1~3장의 모듈·상태·사이클 동작을, `bfm-dev`가 4장의 BFM 검증을 맡는다. `timing-advisor`와 `ref-model-dev`가 타이밍과 기준 모델을 대조한다. |
| [P4 RTL](docs/04_RTL/AXI4_LITE_RTL_v1.0.md) | `p4-implement-orchestrator` | `rtl-coder`가 1~2장의 구현을, `lint-checker`와 `p4s-unit-test-orchestrator`가 3장의 검사 결과를 맡는다. `rtl-critic`이 코드를 검토하고 총괄이 4장의 P5 인계 항목을 정리한다. |
| [P5 DV](docs/05_DV/AXI4_LITE_DV_v1.0.md) | `p5-verify-orchestrator` | `requirement-tracer`가 1장의 추적을, `p5s-func-verify-orchestrator`와 `p5s-integration-orchestrator`가 2장의 시험을 맡는다. `coverage-analyst`와 분야별 검증 담당자가 3장의 측정값을 제공하고 총괄이 4장에서 적합성을 판정한다. |
| [P6 REVIEW](docs/06_REVIEW/AXI4_LITE_REVIEW_v1.0.md) | `p6-review-orchestrator` | `code-quality-reviewer`와 `design-quality-reviewer`가 1~2장을, `design-note-writer`와 `improvement-analyst`가 3~4장을 맡는다. 총괄이 CC1·CC2를 거쳐 5장에서 검토 결론을 기록한다. |

## Reproduce

Run from the source checkout on Linux or WSL with Python 3.9+, Bash, Git,
Make, GCC, SystemC 3.0.2, Verilator 5.024 and Yosys 0.49+10. SYSTEMC_HOME
defaults to /usr/local. The tested image is built from the repository Dockerfile.

```bash
docker build -t rtl-eda-tools docker/
out=$(mktemp -d /tmp/rat-axi.XXXXXX)
docker run --rm --network none --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$PWD:/src:ro" -v "$out:/out" -w /src rtl-eda-tools \
  python3 -B examples/axi4-lite/run.py /out/project
cat "$out/project/results/status.json"
```

With local tools, run `python3 examples/axi4-lite/run.py /tmp/new-axi-project`.
The output directory must be new and outside this checkout. Use a path
without spaces. Keep the same absolute project path when checking recorded
evidence again. For the container example, mount it at /out/project again.

The replay installs the framework, builds models, runs lint, synthesis,
simulation and bounded checks and replays the reviewed decisions. It
recomputes every gate. It does not call a model to produce new reviews.
`reviewed-files.json` pins the reviewed files. An edited design needs a new
review and affected measurements before updating those hashes. Use Codex in
the installed project for changes. The scripts keep local logs in the output
project. The source tree includes the [measurement summary](measurements.json).

## Handoffs

| Phase | Artifact | Entry | Handoff | Result |
|---|---|---:|---:|---|
| P1 | [Requirements](docs/01_SPEC/agent/feature-coverage.md) | 1 | 37 | PASS |
| P2 | [Architecture](docs/02_ARCH/agent/architecture.md) and [C11 model](refc/regs.c) | 16 | 43 | PASS |
| P3 | [Microarchitecture](docs/03_uARCH/modules/axi_lite_regs.md) and [SystemC BFM](bfm/transactions.cpp) | 14 | 43 | PASS |
| P4 | [RTL](rtl/axi_lite_top_wrapper.sv) and [scoreboard](sim/tb_axi_lite_regs.cpp) | 14 | 30 | PASS |
| P5 | [Verification report](reviews/phase-5-verify/final-compliance.md) and [protocol assertions](formal/protocol.sv) | 21 | 41 | PASS |
| P6 | [Design note](reviews/phase-6-review/design-note.md) and [improvements](reviews/phase-6-review/improvements.md) | 24 | 58 | PASS |

The full gate evaluates 252 handoff checks, including repeated evidence
checks across phases. The separate skill gates check the same obligations.
The unit seed is 7. Regression seeds are 42, 123, 456, 789 and 1337.
The 12-step SAT bound covers the modeled control properties. No process-specific
timing, power, physical closure or exhaustive protocol certification is claimed.

The RTL verdict defers technology mapping, place and route, STA and physical PPA.
See the [site plan](docs/02_ARCH/metadata/physical-plan.json) and [release status](docs/05_DV/metadata/release-status.json).
