---
name: rtl-p4-block-parallel
description: "Implement independent RTL blocks in isolated Git worktrees."
---

Follow agents/p4-block-parallel-coordinator.md. Require approved independent blocks and frozen P3 interfaces. Use sequential $rtl-p4-implement when isolation is unavailable.

Follow `runtime/block-handoff.md` from the framework root. Delegate only with
explicit authorization. Before proposing each merge, run the read-only check
in the coordinator's project using its assigned P3 module name.

```bash
python3 "$RAT_ROOT/scripts/block_handoff.py" --root . --block "$MODULE"
```

Keep unmerged work on failure. After an approved merge, recheck affected
contracts on the merged revision and then verify the combined P4 handoff.
