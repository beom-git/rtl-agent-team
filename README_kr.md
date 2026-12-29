[English](README.md)

# OpenAI Codex용 RTL Agent Team

전문 역할 99개와 스킬 58개로 요구사항 분석부터 SystemVerilog 구현, 기능 검증, 설계 검토까지 진행한다. Codex가 설계하고 Python 제어기가 단계별 검증 증거를 확인한 뒤 P1~P6을 진행한다.

## Linux 또는 WSL에서 시작하기

Python 3.9 이상, Bash, Git, Make, 시뮬레이터를 준비한다. 저장소 루트에서 같은 셸로 다음 명령을 실행한다.

```bash
project=$(mktemp -d /tmp/rat-project.XXXXXX)
git -C "$project" init -q
python3 scripts/init_project.py --root "$project"
cd "$project"
make sim_example
codex
```

사양을 프로젝트의 `specs/design.md`에 준비하고 `$rat-auto-design specs/design.md`로 시작한다.
[실행 가이드](CODEX_README.md) · [EDA 설정](plugin_docs/eda-setup-guide.md) · [기여 방법](CONTRIBUTING_kr.md) · [테스트](tests/README_kr.md)

[AXI4-Lite 설계 예제와 P1~P6 Gate 검증 결과](examples/axi4-lite/README.md)
