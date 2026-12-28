---
name: rat-doctor
description: "Check plugin and project settings in a ✓/?/✗ table and fix what is wrong. Triggers: 'rat doctor', 'diagnostics', 'plugin status', 'settings check'."
---

Run `python3 "$RAT_ROOT/scripts/rat_doctor.py" --root .`. Use --live only for requested connection checks.
Read actual diagnostics and distinguish unavailable tools from unprobed ones. Use $rat-setup for
missing dependencies. Verify the same checks after an authorized repair.
