#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/template_catalog.py
python3 scripts/sync_agent_policies.py --check
python3 scripts/sync_codex.py --check
python3 -m pytest tests/unit/ -q
if command -v shellcheck >/dev/null 2>&1; then
  shellcheck -s sh scripts/lib/*.sh
  shellcheck -S warning scripts/*.sh skills/*/scripts/*.sh skills/rat-init-project/templates/*.sh skills/rat-init-project/templates/lib/*.sh
fi
