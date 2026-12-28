[한국어](CONTRIBUTING_kr.md)

# Contributing to RTL Agent Team

### Development environment setup

Create a virtual environment. Edit the canonical roles, skills and policy fragments. Generate and check the Codex discovery files before testing.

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

### Filing an issue

Stage only named files. Include tool versions, reproduction steps and expected behavior. Omit private paths and site data.

### Portable package and review

Stage only named files. Replace the placeholders with the changed files in
`agents/{agent-name}.md`, `skills/{skill-name}/SKILL.md`, `tests/unit/{test-name}.py`.

**Review commands**

```bash
git diff -- agents/{agent-name}.md skills/{skill-name}/SKILL.md tests/unit/{test-name}.py
python3 scripts/package_portable_skills.py ../rtl-agent-team-codex
```
