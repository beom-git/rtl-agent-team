# Codex starter verification

See [Quick Start](../CODEX_README.md). From the framework root run:

```bash
work=$(mktemp -d /tmp/rat-smoke.XXXXXX)
python3 codex/.agents/skills/rat-codex/scripts/smoke.py . "$work/test"
cat "$work/test/result.json"
```

The runner checks installation, Verilator lint, a self-checking SRAM read/write simulation,
fresh source-bound evidence and the installed verification CLI.
