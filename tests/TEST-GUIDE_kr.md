[English](TEST-GUIDE.md)

# Codex RTL 테스트

저장소 루트에서 Python 가상 환경을 사용한다. 단위 테스트는 합성 데이터를 사용하고 통합 테스트에는 실제 EDA 도구가 필요하다. 별도 Docker 이미지 빌드에는 10-30분 이상 걸릴 수 있다.

```bash
python3 -m venv .venv
source .venv/bin/activate
"$PWD/.venv/bin/python" -m pip install -r tests/requirements-test.txt
python3 -m pytest tests/unit -q
python3 -m pytest tests/integration -rs
python3 evals/runtime/check_host_verification.py
python3 evals/runtime/check_verilator_templates.py
```
