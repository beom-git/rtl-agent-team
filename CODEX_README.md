# RTL Agent Team · Codex Quick Start

Linux 또는 WSL에서 Codex로 SystemVerilog 설계와 검증을 진행한다. 이 패키지는 Python과
Bash로 실행한다. Codex는 설계와 판단을 담당하고 Python CLI는 단계 전환과 검증 결과를 관리한다.
실제 시뮬레이션, 합성, CDC와 Formal에는 해당 EDA 도구와 필요한 라이선스가 있어야 한다.

## RTL 승인과 물리 구현 인계

[인계 기준](runtime/release-scope.md)에 따라 P1에서 필수 물리 검증 항목을 정한다.
RTL 납품 범위라면 `domain-scope.json`에 `"required_physical": []`를 명시한다.
P2의 `physical-plan.json`에는 담당자, 도구, 필요한 입력, 합격 조건과 이관 이유를 기록한다.
P3에서 타이밍 가정을 검토한 뒤 P4에서 `render_details.py`로 `physical-inputs.json`을 생성한다.
P5의 `release-status.json`을 DV와 REVIEW에서 대조한다. ICC2가 없어도 범위 밖의
물리 구현은 `DEFERRED`로 인계할 수 있다. 필수 물리 검증이 있으면 현재 배포판은
승인을 차단한다. 수동으로 입력한 물리 `PASS`는 인정하지 않는다.

## CDC·RDC·전력 검증

모든 프로젝트는 P1에서 `docs/01_SPEC/metadata/domain-scope.json`을 작성한다.
단일 클록에서도 외부 비동기 입력과 독립 리셋을 따로 확인한다. 전력 의도와 전력 예산도
별도로 판정한다. 적용 대상이 있으면 [단계별 도메인 규칙과 입력 예제](runtime/domain-contract.md)에
따라 P2~P4에서 설계 근거를 연결하고, P5B에서 해당 검증 스킬을 실행한다.

`scripts/domain_evidence.py`는 현장 도구의 실행 기록을 가져온다. 상용 분석 도구와
보고서 변환 어댑터는 현장에서 준비한다. 필요한 실행 증거가 없으면 P5와 P6을 완료할 수 없다.

전력 제어 방식과 검증 수준은 [Power Intent 규칙](runtime/power-intent.md)에 따라 P1에서 정한다.
Arm PPU·PCSM 구조는 선택 사항이다. IP 외부 제어기와 연결할 때는 장치 측 Q/P-Channel과
PCSM 측 P-Channel을 구분한다. 합성용 RTL에 전력 셀을 자동 생성하지 않는다.

## 1. 환경 확인

저장소 또는 압축을 푼 배포본의 루트에서 실행한다. Python 3.9 이상, Bash, Git, GNU Make가
필요하다. 자동 smoke 검사에는 Verilator 5와 C++20 지원 컴파일러가 필요하다.
Icarus Verilog와 vvp만 있다면 Verilator 버전 확인과 smoke.py, result.json 확인을 건너뛴다.
Windows에서는 WSL 내부의 Linux 경로를 권장한다. Verilator lint 예제에는 공백 없는 경로를 사용한다.

```bash
export RAT_ROOT="$(pwd -P)"
python3 --version
git --version
make --version
verilator --version
python3 scripts/sync_codex.py --check
python3 scripts/template_catalog.py
```

GCC 14 환경에서 컴파일러가 coroutine 표준을 자동 선택하지 못하면
`export CXXFLAGS=-std=c++20`을 사용한다. 링크 오류 `cannot find -latomic`이 발생하면
`gcc -print-file-name=libatomic.so`로 라이브러리 위치를 확인한다. Rocky 8에서 시스템
GCC의 libatomic.so가 `/usr/lib/gcc/x86_64-redhat-linux/8`에 설치된 경우에만
`export LIBRARY_PATH=/usr/lib/gcc/x86_64-redhat-linux/8`을 적용한다.

## 2. 예제 실행과 프로젝트 설치

신규 프로젝트는 생성 전에 `--layout native` 또는 `--layout sgbuild`를 선택한다.
아래 세 명령은 각각 별개의 대상에 대한 미리보기다. 경로와 설계 이름을 확인한 뒤
실제 설치 시 `--dry-run`을 뺀다.

```bash
python3 "$RAT_ROOT/scripts/init_project.py" --layout native --root ./new_native --dry-run
python3 "$RAT_ROOT/scripts/init_project.py" --layout sgbuild --root ./new_ip --design-name example_top --dry-run
python3 "$RAT_ROOT/scripts/init_project.py" --root ./existing_ip --dry-run
```

- Native는 기존 RAT 템플릿을 설치한다. 기존 디렉터리에 대한 기본 동작은 유지한다.
- sgbuild는 플랫폼 환경을 로드한 셸에서 실행한다. 신규 경로는 설정된 `SG_PROJECT_HOME` 아래에 둔다.
  비어 있거나 아직 없는 대상에만
  `sgbuild create`를 실행한다. 기본 유형은 `block`이며 CPU는 `--kind riscv-cpu`를 쓴다.
- 기존 컴포넌트는 `.sgbuild/design.cfg`, `01.rtl/`, `20.sim/10.run/Makefile`과
  `test.cfg`를 확인한 뒤 RAT 파일만 설치한다. `--update`도 sgbuild를 재실행하지 않는다.
  [모델과 검증 경로](runtime/sgbuild.md)를 따른다.
- 선택값은 `rat_config.json`의 `project_layout`에 저장한다. 명시한 값, 저장값,
  컴포넌트 구조가 충돌하면 중단한다. 플랫폼 루트 대신 대상 IP 루트를 사용한다.

### Native 예제

다음 명령은 매번 새 경로를 만들어 실행한다. 첫 검사는 독립된 SRAM 예제를 설치하고
lint, self-checking simulation, 현재 소스와 로그 증거를 확인한다.

```bash
work="$(mktemp -d /tmp/rat-codex.XXXXXX)"
python3 "$RAT_ROOT/codex/.agents/skills/rat-codex/scripts/smoke.py" "$RAT_ROOT" "$work/smoke"
cat "$work/smoke/result.json"
mkdir "$work/project"
git -C "$work/project" init -q
python3 "$RAT_ROOT/scripts/init_project.py" --root "$work/project" --dry-run
python3 "$RAT_ROOT/scripts/init_project.py" --root "$work/project"
cd "$work/project"
export RAT_ROOT="$PWD/.rat/framework"
make sim_example PREF_SIM=verilator
python3 "$RAT_ROOT/scripts/verify_gate.py" --root . --rtl
```

Icarus를 쓰려면 위 `make` 명령에서 `PREF_SIM=iverilog`를 지정한다. 예제 성공은 SRAM 예제에만 적용된다.
기존 설계에는 `--root`에 실제 프로젝트 경로를 지정한다. 초기화는 기존 RTL, 사용자 지침과 설정을
보존하고 관리 영역을 추가한다. `--update`는 변경하지 않은 관리 사본을 갱신하며 충돌 파일의
후보는 `.rat/template-updates/`에 남긴다. 적용 전 비교한다. 프로젝트 밖의 새 프레임워크
버전을 사용해 업데이트한다. `.rat/`에는 실행 기록과 로컬 프레임워크가 있어 외부 배포에서 제외한다.

## 3. Codex로 설계 시작

프로젝트 루트에서 새 Codex 세션을 연다. CLI라면 `codex`를 실행한다. 프로젝트를 신뢰하는 경우에만
프로젝트 설정을 허용한다. 기존 `AGENTS.override.md`가 있으면 루트 지침이 가려질 수 있으므로 확인한다.
Codex가 `AGENTS.md`와 `.agents/skills/`를 읽는다. 세션에서 다음 요청을 한 줄씩 사용한다.
설치된 프레임워크의 경로는 `.rat/framework`다. 새 터미널마다 `RAT_ROOT`를 다시 지정한다.

```text
$rat-setup 로컬 환경에서 사용 가능한 시뮬레이터와 lint 도구를 확인해 줘.
$rat-doctor 프로젝트 설정과 누락된 도구를 진단해 줘.
$rat-auto-design specs/design.md를 기준으로 P1부터 P6까지 진행해 줘.
```

`specs/design.md`는 사용자가 제공하는 실제 설계 사양 경로다. 새 설계는 예제와 분리하고
파일리스트와 top을 실제 DUT에 맞춘다. P1~P3만 실행하려면 `$rat-p1p3-spec-uarch`,
승인된 μArch에서 P4~P5를 진행하려면 `$rat-p4p5-impl-verify`를 사용한다.
P4 병렬화가 필요한 경우 `$rtl-p4-block-parallel`로 독립 블록과 Git worktree 범위를 명시한다.
설계 자료와 동작 근거가 부족하면 해당 범위를 미완료로 남긴다.

## 4. 단계별 판정과 재개

새 셸에서는 RTL 프로젝트 루트에서 `export RAT_ROOT="$PWD/.rat/framework"`를 다시 설정한다.
다음은 P1의 예다. 각 명령의 결과를 확인하면서 진행한다.

```bash
python3 "$RAT_ROOT/scripts/pipeline.py" start --root .
python3 "$RAT_ROOT/scripts/verify_gate.py" --root . --phase 1 --entry
python3 "$RAT_ROOT/scripts/self_review.py" --root . --skill p1-spec-research
```

마지막 명령은 검토 양식을 출력한다. Codex는 실제 산출물을 검토하고 별도 파일에 각 항목의
`verdict`, `basis`, `evidence`를 기록한다. `evidence`는 프로젝트 기준 상대 파일 경로 목록이다.
검토 파일 자체를 증거로 쓰지 않는다. 판정 기준은 [단계별 실행 규칙](runtime/phase-dispatch.md)과
[시뮬레이션 검증점](runtime/verification-points.md)에 있다.

검토 초안의 `revision`을 유지하고 [인계 판정 규칙](runtime/transfer.md)에 따라
`handoff`를 작성한다. 보고서가 위반 사실을 정확하게 기술했다면 `report=ACCEPT`,
`original=BLOCK`, `action=HOLD`이며 검토 결과는 `FAIL`이다. 수정 담당자는
`correction_owner`에 별도로 기록한다. `ACCEPT / ALLOW / FORWARD` 조합만
통과 후보가 되며 원래 Gate와 근거 검사도 모두 통과해야 한다.
검토 내용이 `review-p1.json`에 있으면 다음을 실행한다.

```bash
python3 "$RAT_ROOT/scripts/self_review.py" --root . --skill p1-spec-research --input review-p1.json
python3 "$RAT_ROOT/scripts/verify_gate.py" --root . --phase 1 --handoff
python3 "$RAT_ROOT/scripts/pipeline.py" advance --root . --phase 1
python3 "$RAT_ROOT/scripts/pipeline.py" status --root .
```

종료 코드 0은 통과, 1은 검증 실패, 2는 잘못된 입력이나 설정, 3은 증거 또는 사용자 결정 대기다.
실패 시 원인을 고치고 영향받은 검사만 다시 실행한다. `advance`는 잠금 상태에서 근거를 다시 확인한다.
이전 입력이나 로그가 바뀌면 `status`가 가장 이른 무효 단계부터 재개하도록 상태를 갱신한다.
단계 전환과 결정 이력은 `.rat/state/codex-pipeline.json`의 `history`에서 확인한다.
전체 검사는 `python3 "$RAT_ROOT/scripts/verify_gate.py" --root . --all`로 실행한다.
CLI는 Codex 세션 종료 자체를 제어하지 않는다. Gate를 통과한 단계만 완료로 기록한다.

## 5. 배포와 개인 설정

원본 저장소에서 `python3 scripts/package_portable_skills.py ../rtl-agent-team-codex`를 실행한다.
대상은 존재하지 않는 디렉터리여야 한다. 외부 도구는 대상 환경에 설치해야 한다.
개인 설정은 `RAT_DATA_DIR` 또는 기본 `~/.local/share/rtl-agent-team`에 둔다.
SSH 접속 정보, 라이선스, 사이트 설정, 실제 보고서는 저장소에 넣지 않는다.

## Phase documents

Use one folder per phase. Save the main document as `<project>_<type>_v<version>.md`.
Keep the existing handoff artifacts beside it and link to them. Write each phase's
JSON directly under its `metadata/` directory. Keep non-JSON source data in `data/`.
Store original input in `specs/original/`, decisions in `docs/decisions/` and review
evidence under `reviews/`. Keep executable inputs, run logs and controller state in
their existing locations, including `sim/verification-points.json` and `.rat/`.

| Phase | Directory | Type | Additional folders |
|---|---|---|---|
| P1 | docs/01_SPEC | SPEC | figures, tables |
| P2 | docs/02_ARCH | ARCH | figures, tables |
| P3 | docs/03_uARCH | uARCH | modules, figures, timing |
| P4 | docs/04_RTL | RTL | modules, figures |
| P5 | docs/05_DV | DV | testcases, coverage, waveforms |
| P6 | docs/06_REVIEW | REVIEW | figures |

See [chapter responsibilities](skills/rat-init-project/templates/guides/docs-guide.md#chapter-ownership)
for the author, evidence and review scope of each chapter.
Keep each main document specific to its phase. Omit empty sections, repeated
summaries and administrative checklists. Link detailed evidence instead of
copying it. Use the paths in `phase-registry.json` for all gate inputs.

## Functional hierarchy and generic models

Follow the [phase records and source layout](skills/rat-init-project/templates/guides/rtl-guide.md)
and [technology replacement rules](skills/rat-init-project/templates/guides/models-guide.md).
An empty starter uses one demo_buffer, a 16 x 8 fixed RAM wrapper and a parameterized
1rw model. Run `make sim_example` from a freshly initialized project.
For a register-only IP see [AXI4-Lite](examples/axi4-lite/README.md).

## 역할별 실행과 인계

`specs/original/`에 원사양을 먼저 넣은 프로젝트는 데모 RTL과 RAM을 복사하지 않는다.
실제 설계에 맞게 P1부터 진행한다. [역할 계약](runtime/role-contract.md)에 따라
담당자와 허용 경로를 정한다. R은 검토·자문 결과를 반환하고 C가 이를 저장한다.
P는 문서, W는 지정 산출물, E는 도구 실행과 증거 수집을 맡는다.

각 역할 실행 전후에 프로젝트 바깥의 같은 스냅샷으로 허용 범위를 확인한다.
아래는 읽기 전용 검토 예다. 첫 명령으로 만든 양식에 검토 목적과 리비전,
실제 입력을 채운다. 파일 근거는 프로젝트 기준 `path`와 `sha256`으로 지정한다.
`conditions`에 해당하는 항목을 빠짐없이 선언한다. `begin`이 성공하면 검토를 시작한다.

```bash
audit_dir="$(mktemp -d)"
python3 "$RAT_ROOT/scripts/verify_agent_input.py" --root . --agent rtl-critic > "$audit_dir/task.json"
# Fill objective, revision and inputs before continuing. Leave grants empty.
python3 "$RAT_ROOT/scripts/role_scope.py" begin --root . --agent rtl-critic --input "$audit_dir/task.json" --snapshot "$audit_dir/before.json"
# Review the assigned RTL. The caller persists the review after the check.
python3 "$RAT_ROOT/scripts/role_scope.py" check --root . --agent rtl-critic --snapshot "$audit_dir/before.json"
```

인계 시 양식의 `level`을 유지한다. HOLD에는 수정 담당자와 업무를,
RETEST에는 실행 담당자와 재시험 업무를 `correction_owner`와 `correction_task`에 기록한다.
결함 종결에는 수정 근거, 재시험 결과, 별도 로그 및 독립 검토 기록이 필요하다.
[배정 및 결함 종결 절차](runtime/transfer.md)를 따른다.

스냅샷은 작업 이후의 차이를 검사한다. 쓰기 차단이 필요하면 읽기 전용 환경을 사용한다.
기본은 순차 실행이다. 승인된 병렬 실행에는 [블록 인계 절차](runtime/block-handoff.md)를 따른다.
검토 지적이 없을 때도 `findings`에 빈 배열을 기록한다. 원래 지적 ID와 근거를 유지하고
수정 후 재시험, 반증 또는 승인된 예외를 결속한다. P6 원본 리뷰와 두 일관성 판정은 분리한다.

## 설계 문서와 에이전트 인계 기록

각 단계의 설계자용 본문은 [단계별 템플릿](runtime/templates/)의 번호를 유지하고 제목과 설명을 프로젝트 언어로 작성한다. 각 장에서 판단과 동작을 설명하고 로컬 근거를 연결한다. 에이전트 내부 검토는 같은 폴더의 `agent/handoff.md`에 남긴다. 기존 작업 메모도 `agent/`로 모은다. JSON은 `metadata/`, 원본 검토 판정은 `reviews/`에 유지한다.

[단계별 인계 규칙](runtime/engineering-handoff.md)은 원문 추적, 단일 책임자, 독립 시간 기준, RTL 포트 대조, 결함 검출과 재검증을 정의한다. 기존 프로젝트는 경로와 근거를 갱신한 뒤 최초 영향 단계부터 다시 검토한다.
