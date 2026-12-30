---
name: rat-init-project
description: "Initialize or update an RTL project: directories, rules, guides, configuration, and runner templates. Use for project setup or template updates."
---

Select the layout before writing. For a new target use `--layout native`
or `--layout sgbuild` with its authorized `--root`. Preview with `--dry-run`.
For an existing sgbuild component use the component root. Read
`runtime/sgbuild.md` under RAT_ROOT. Install RAT metadata only, preserve
the existing caller and skip all native setup examples below. Only an
explicit new sgbuild target invokes `sgbuild create`. Never automatically
run `sgbuild update` or convert a project between layouts.

For native projects only:

Run `python3 "$RAT_ROOT/scripts/init_project.py" --root .` from the authorized RTL project.
Pass --dry-run for a preview or --update for managed template updates. Preserve local changes.
Report installed files, staged conflicts, and tool availability. For a new empty project try
`make sim_example`. Preserve real filelists and technology settings. Reload Codex after installing
local skills. See CODEX_README.md for the project layout and verification commands.

Non-destructive setup creates rtl/, models/cells/, models/rams/, refc/, sim/, docs/, reviews/, lint/ and syn/.
Use $rat-setup to check missing tools. Treat rat_config.json as trusted project input.
Refresh stale or unusable detections while preserving explicit tool and site choices.
Respect the project's <markdown_diagram_rule> or use the installed documentation guidance.
