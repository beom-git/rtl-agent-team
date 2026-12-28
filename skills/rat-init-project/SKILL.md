---
name: rat-init-project
description: "Initialize or update an RTL project: directories, rules, guides, configuration, and runner templates. Use for project setup or template updates."
---

Run `python3 "$RAT_ROOT/scripts/init_project.py" --root .` from the authorized RTL project.
Pass --dry-run for a preview or --update for managed template updates. Preserve local changes.
Report installed files, staged conflicts, and tool availability. For a new empty project try
`make sim_example`. Preserve real filelists and technology settings. Reload Codex after installing
local skills. See CODEX_README.md for the project layout and verification commands.

Non-destructive setup creates rtl/, models/cells/, models/rams/, refc/, sim/, docs/, reviews/, lint/ and syn/.
Use $rat-setup to check missing tools. Treat rat_config.json as trusted project input.
Refresh stale or unusable detections while preserving explicit tool and site choices.
Respect the project's <markdown_diagram_rule> or use the installed documentation guidance.
