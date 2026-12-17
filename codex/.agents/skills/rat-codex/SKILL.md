---
name: rat-codex
description: Run the RTL Agent Team starter RTL in a fresh project, from lint through self-checking simulation and recorded evidence. Use for a Codex smoke test of RAT or its EDA setup.
---

# Run the RAT starter example

Use the RTL Agent Team checkout or the installed upstream plugin directory as the
source. It must contain `skills/rat-init-project/`. The smoke runner installs the
starter into a new project, so the Codex session can stay in its current project.

Run the bundled script relative to this skill's directory. Use Linux or WSL with
Python 3.9+, Bash, GNU Make, Verilator, and a C++ compiler compatible with the
installed Verilator's timing support.

```sh
python3 "<skill-directory>/scripts/smoke.py" "<rat-root>" "<new-output-directory>"
```

Pass an unused output path whose parent exists. Use a path such as
`/tmp/rat-smoke/run-1` under an existing `/tmp/rat-smoke` directory. The upstream
lint wrapper validates the absolute source paths and rejects spaces and other
characters outside its path allowlist.

Read `result.json` in the output directory for the overall verdict and the
per-step exit codes. Report the lint and simulation outcomes with the paths to
their logs. A successful run also points to the upstream simulation evidence
record for `tb_top_module`. If a step fails, use its log to diagnose it and choose
a new output directory for the next attempt.
