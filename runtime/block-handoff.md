# Isolated block handoff

Default to sequential P4. Require explicit parallel authorization, disjoint
write grants and a tested base. Initialize .rat/state/block-parallel-state.json
in the coordinator project from P3 contracts. The coordinator alone updates
the record. Preserve prior attempts with evidence and retain dirty worktrees.
Use scripts/block_handoff.py --root . --block NAME before proposing a merge.
This is a preflight check. It never merges, changes state or authorizes a merge.

Each blocks entry is keyed by the assigned P3 module. Grant individual
files under `rtl/<P3 group>/` and `sim/<module>/`. Multiple modules
can share a functional group but may never share a writable file. Record owner, depends_on,
state, base, branch, absolute worktree, paths (project-relative files),
frozen (path to SHA-256), advice, attempts, commit, ac_ids, missing_ac_ids,
tests (contract, unit, lint and rtl records, each with verdict, commit, log and sha256).
Hash the P3 plan, applicable interfaces, package, wrapper, active filelists
and model bindings before starting. Compare the frozen inputs in both projects.
Grant shared writes separately before the freeze. Recheck the clean tested
commit, original base, branch and grants on resume and just before merging.

Move waiting → ready → implementing → tested → integrated. Failed predecessors
block their descendants, not unrelated work. Record failure, affected IDs,
worker, commit, run and next action before retry or reassignment. Pause after
two unsuccessful measured repairs. Start dependent work from the integrated predecessor revision. If its merge is missing from the tested commit, incorporate it, update the base and rerun the contract tests. Merge in dependency order only on explicit
authorization. Run affected contract tests after each merge, recording merge
commit and logs. Recheck the combined P4 handoff. Preserve AC gaps as P4
warnings and require applicable AC closure for P5. Do not remove worktrees.

## Advice selection

Choose by the actual decision in P3, never by matching a folder name. Set
advice.mode to required, optional or none. Record question, selected role
and evidence (project path) or the reason for omission. Required but missing
advice holds this block. Escalate conflicts before changing a frozen interface.
Apply role instructions in the current session unless delegation is authorized.

| Applicable question | Role |
|---|---|
| Project-specific documented knowledge | domain-expert |
| Normative cross-block conflict | vcodec-chief-standard-expert |
| Codec resource architecture | vcodec-architecture-expert |
| Intra prediction | vcodec-intra-pred-expert |
| Motion search | vcodec-me-expert |
| Motion compensation | vcodec-mc-expert |
| Transform or quantization | vcodec-transform-quant-expert |
| Filter and reconstruction | vcodec-filter-recon-expert |
| Syntax or entropy | vcodec-syntax-entropy-expert |
| Video throughput and storage | video-processing-expert |
| Color and sample layout | vproc-color-format-expert |
| Noise filtering | vproc-denoise-expert |
| Image precision and ordering | vproc-image-processing-expert |

For other domains select applicable clock, timing, protocol, CDC or local
expertise. A generic design has no implicit codec consultation.
