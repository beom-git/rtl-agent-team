[English](CONTRIBUTING.md)

# RTL Agent Team 기여 방법

### 개발 환경 준비

가상 환경을 만들고 원본 역할, 스킬 및 공통 정책을 수정한다. Codex가 탐색하는 정의를 다시 생성하고 동기화 상태와 단위 테스트를 확인한다.

```bash
python3 -m venv .venv
source .venv/bin/activate
"$PWD/.venv/bin/python" -m pip install -r tests/requirements-test.txt
python3 scripts/sync_agent_policies.py
python3 scripts/sync_codex.py
python3 scripts/sync_codex.py --check
bash scripts/local-ci-check.sh
git diff --cached --check
git diff --cached
```

### 문제 보고

수정한 경로만 스테이징한다. 도구 버전, 최소 재현 절차와 예상 결과를 기록한다. 비공개 설정과 실제 보고서는 제외한다.

### 포터블 패키지와 변경 검토

변경한 파일만 스테이징한다. 다음 경로에서 중괄호로 표시한 부분은 실제 파일명으로 바꾼다.
`agents/{agent-name}.md`, `skills/{skill-name}/SKILL.md`, `tests/unit/{test-name}.py`.

**검토 명령**

```bash
git diff -- agents/{agent-name}.md skills/{skill-name}/SKILL.md tests/unit/{test-name}.py
python3 scripts/package_portable_skills.py ../rtl-agent-team-codex
```
