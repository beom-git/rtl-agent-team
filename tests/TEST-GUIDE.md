[한국어](TEST-GUIDE_kr.md)

# Codex RTL tests

Run from the repository root in a Python virtual environment. Unit tests use synthetic fixtures. Integration tests require installed EDA tools. The optional Docker build can take 10-30 minutes.

```bash
python3 -m venv .venv
source .venv/bin/activate
"$PWD/.venv/bin/python" -m pip install -r tests/requirements-test.txt
python3 -m pytest tests/unit -q
python3 -m pytest tests/integration -rs
python3 evals/runtime/check_host_verification.py
python3 evals/runtime/check_verilator_templates.py
```
