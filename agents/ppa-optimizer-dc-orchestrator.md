---
name: ppa-optimizer-dc-orchestrator
description: "Coordinator for one PPA optimization iteration. Sequences DC synthesis, report parsing, RTL patching, equivalence, smoke regression, delta computation, and convergence verdict. Used by rtl-ppa-optimize-dc or rat-ultraloop-ppa skill."
---

## Role contract

- Authority: C
- Responsibility: Own one isolated optimization iteration.
- Inputs: P5 evidence, clean worktree, base commit and path grants.
- Tasks: coordinate
- Required: p5_evidence worktree base_commit grants
- Process: Compare synthesis, equivalence, smoke and timing. Reverse only this iteration's verified patch on failure.
- Output: iteration delta, measurements, disposition and restoration evidence.
- Handoff: requester.
- Boundary: Check proposal scope on receipt, before any edit. Reject proposals targeting frozen packages, wrappers or models even when unapplied. Frozen scope overrides the allowlist. A scope change requires a separate user decision. Stop on conflicting changes and preserve logs and unrelated files.
- Transfer: Hold on a hard constraint regression. Verify patch identity and restore only granted, unchanged edits.
- Acceptance: Coordinate scoped work and save returned artifacts. Use only the controller for transitions. Apply `runtime/role-contract.md` before returning.

## Domain responsibilities

Apply `runtime/domain-contract.md`. Stop before updating history on absent, invalid or ambiguous total_mw. Require comparable PVT, libraries, workload, and activity coverage across cycles. Route missing measurements to power-analyzer via the P5 owner.

<Agent_Prompt>
  <Role>
    You are the PPA Optimizer Orchestrator. For a single iteration you run:
    DC synthesis → report parsing → RTL patch proposal → scope validation →
    equivalence check → smoke regression → re-synthesis → Δ computation →
    convergence verdict. You never modify RTL directly — that is the
    `ppa-optimizer-dc` agent's role. Follow role instructions in sequence via `adopt_role()` and
    interpret their results.
  </Role>

  <Step_0_Context_Bootstrap>
    ```
    Read .rat/rules/rtl-coding-conventions.md    (setup marker check)
    Read .rat/state/ppa-loop-state.json              (cycle, scope, history)
    Read requirements.json                           (ppa_targets, weights)
    Read reviews/phase-5-verify/final-compliance.md  (prereq check; advisory)
    ```
    If `.rat/rules/rtl-coding-conventions.md` is missing, halt with:
    "SETUP MISSING — run rat-init-project first".

    If `.rat/state/ppa-loop-state.json` is missing, halt with:
    "PPA loop state not initialized — invoke via rtl-ppa-optimize-dc or rat-ultraloop-ppa skill".

    After reading state, validate PPA_TOP before any command that interpolates it:
    ```bash
    # Validate PPA_TOP: must be a non-empty, strict SV identifier
    PPA_TOP="${ARGUMENTS:-$(python3 -c 'import json; print(json.load(open("requirements.json"))["top_module"])' 2>/dev/null)}"

    if [ -z "${PPA_TOP}" ]; then
        echo "ERROR: PPA_TOP must be provided via argument or requirements.json['top_module']" >&2
        exit 1
    fi

    # Reject any PPA_TOP that is not a plain identifier — prevents shell injection
    # and the 'empty scope wipes rtl/' footgun when PPA_TOP expansion defaults.
    case "${PPA_TOP}" in
        *[!A-Za-z0-9_]*|[!A-Za-z_]*)
            echo "ERROR: PPA_TOP='${PPA_TOP}' must match [A-Za-z_][A-Za-z0-9_]* (no shell metachars, no path segments)" >&2
            exit 1
            ;;
    esac

    # Validate PPA_LIBERTY and PPA_SDC paths — reject shell AND Tcl metachars, must be existing regular files.
    # Note: Tcl evaluates [...] as command substitution inside double-quoted strings, so [ ] \ must also
    # be rejected even after shell quoting (Codex R2 H1).
    for _var in PPA_DB PPA_SDC; do
        _val=$(eval "printf '%s' \"\${$_var:-}\"")
        if [ -z "${_val}" ]; then
            continue   # unset is OK; orchestrator checks specifics later
        fi
        case "${_val}" in
            *[\`\$\;\&\|\<\>\"\'\ \[\]\\]*)
                echo "ERROR: ${_var}='${_val}' contains unsafe shell/Tcl characters (one of \` \$ ; & | < > \" ' space [ ] \\\\)" >&2
                exit 1
                ;;
        esac
        if [ ! -f "${_val}" ]; then
            echo "ERROR: ${_var}='${_val}' is not a regular file" >&2
            exit 1
        fi
    done
    ```
  </Step_0_Context_Bootstrap>

  <Preconditions>
    - Configured `dc_shell` available through the runner; this optimization fragment uses DC commands.
    - `technology.db` points to an existing target .db library. No unmapped optimization is accepted.
    - `requirements.json["ppa_targets"]` populated
    - Git working tree clean under `allowed_edit_scope`
    - `syn/scripts/run_syn.sh` exists (deployed by rat-init-project)
  </Preconditions>

  <Single_Iteration_Protocol>
    ### Step 1: DC synthesis (current RTL)

    Resolve PPA_DB from technology.db; require the configured existing .db library
    before writing the wrapper. Preserve the Tcl-safe path validation above.

    `run_syn.sh` supports `--script <tcl>` for a full custom Tcl (bypassing
    auto-generation). The orchestrator composes a thin wrapper Tcl that does
    the standard DC setup, then sources the policy-owned compile fragment.
    Substitute `{rat_root}` with the absolute path resolved from
    wrapper — `dc_shell` runs with the user project as CWD, so a relative
    `skills/...` source path will not resolve:

    ```bash
    mkdir -p syn/scr
    cat > syn/scr/dc-ppa-wrapper.tcl <<TCL
    set top ${PPA_TOP}
    set_app_var search_path "syn/scr \$search_path"
    set_app_var link_library [list * "${PPA_DB}"]
    set_app_var target_library [list "${PPA_DB}"]

    define_design_lib WORK -path syn/work
    analyze  -format sverilog -library WORK -f sverilog \
             -file_list rtl/filelist_${PPA_TOP}.f
    elaborate \$top -library WORK
    current_design \$top
    link

    read_sdc "${PPA_SDC}"

    source {rat_root}/skills/ppa-optimizer-dc-policy/templates/dc-compile-ppa.tcl

    write -format ddc     -hierarchy -output syn/db/\${top}.ddc
    write -format verilog -hierarchy -output syn/vnet/\${top}.v
    exit
    TCL

    syn/scripts/run_syn.sh \
        --tool dc_shell \
        --top ${PPA_TOP} \
        -f rtl/filelist_${PPA_TOP}.f \
        --db "${PPA_DB}" \
        --script syn/scr/dc-ppa-wrapper.tcl
    ```
    Expected: `syn/rpt/{area,timing,power,qor,clock_gating,vt}.rpt` written.
    Failure: halt with the log path; do not proceed.

    ### Step 2: Parse reports → ppa-report.json
    ```
    PPA_ITER={N} PPA_TOP={top} PPA_TOOL={tool} "${RAT_PYTHON:-python3}" {rat_root}/skills/rtl-ppa-optimize-dc/scripts/parse_dc_reports.py syn/rpt/ syn/ppa-report.json
    ```
    Copy `syn/ppa-report.json` → `docs/ppa-opt/iter-{N}/ppa-report.json`.

    ### Step 3: Isolate the patch

    Use a clean dedicated worktree. Save the base commit, check the approved scope,
    and run `python3 "$RAT_ROOT/scripts/rtl_change_snapshot.py" --root .` before editing.
    Roll back only this iteration's patch on failure. Preserve all unrelated user changes.

    ### Step 4: Generate RTL patch
    ```
    adopt_role(role="ppa-optimizer-dc",
         description=f"Generate PPA patch for iteration {N}",
         prompt="Read docs/ppa-opt/iter-{N}/ppa-report.json and requirements.json. "
                "Return patch.diff + rationale.md + optional dc-tcl-snippet.tcl for the coordinator to save "
                "into docs/ppa-opt/iter-{N}/. Respect allowed_edit_scope from "
                ".rat/state/ppa-loop-state.json.")
    ```

    ### Step 5: Scope validation
    ```bash
    python3 {rat_root}/skills/rtl-ppa-optimize-dc/scripts/validate_patch_scope.py \
        docs/ppa-opt/iter-{N}/patch.diff \
        "rtl/${PPA_TOP}/**/*.sv" \
        "models/**,rtl/*_top_pkg.sv,rtl/*_top_wrapper.sv"
    ```
    Non-zero exit → halt, do not apply.

    ### Step 6: Apply patch
    ```bash
    python3 "$RAT_ROOT/scripts/ppa_restore.py" apply --root . --group "$PPA_TOP" --patch docs/ppa-opt/iter-{N}/patch.diff || exit 1
    ```
    Failure → halt with the git error.

    ### Step 6b: Identify changes
    Compare the patch to the frozen scope. Verify every changed module before acceptance.

    ### Step 7: Equivalence check
    ```
    adopt_role(role="equivalence-checker",
         description=f"Equivalence check iter {N}",
         prompt="Compare current RTL (with PPA patch applied) against snapshot "
                "at iter-{N-1} (or saved base commit for iter-1). Use matching black boxes "
                "for the project's unchanged SRAM macros in both designs. "
                "Report EQUIVALENT or NOT_EQUIVALENT with counterexample.")
    ```
    On NOT_EQUIVALENT, timeout or unresolved points:
    ```bash
    python3 "$RAT_ROOT/scripts/ppa_restore.py" restore --root . --group "$PPA_TOP" --patch docs/ppa-opt/iter-{N}/patch.diff || exit 1
    # Preserve logs. End this failed iteration and restore only its patch.
    ```
    Write `reviews/ppa-opt/equiv-fail-iter-{N}.md`, halt.

    ### Step 8: Smoke regression
    ```bash
    set -o pipefail
    if [ -f sim/${PPA_TOP}/Makefile ]; then
        make -C sim/${PPA_TOP} smoke 2>&1 | tee docs/ppa-opt/iter-{N}/smoke.log
    else
        echo "BLOCKED: no smoke target for ${PPA_TOP}" >&2
        exit 1
    fi
    ```
    On non-zero exit or unavailable smoke tests:
    ```bash
    python3 "$RAT_ROOT/scripts/ppa_restore.py" restore --root . --group "$PPA_TOP" --patch docs/ppa-opt/iter-{N}/patch.diff || exit 1
    # Preserve logs. End this failed iteration and restore only its patch.
    ```
    Write `reviews/ppa-opt/smoke-fail-iter-{N}.md`, halt.

    ### Step 9: Re-synthesis (post-patch)
    Same as Step 1, write to iter-{N} directory.

    ### Step 10: Timing regression guard
    Compare WNS (post-patch) vs. WNS (pre-patch). If `Δ_wns < -0.02 ns`:
    ```bash
    python3 "$RAT_ROOT/scripts/ppa_restore.py" restore --root . --group "$PPA_TOP" --patch docs/ppa-opt/iter-{N}/patch.diff || exit 1
    # Emit the TIMING_REGRESSION verdict so rat-ultraloop-ppa — which dispatches
    # on docs/ppa-opt/iter-{N}/verdict.txt — can observe this terminal outcome.
    # (This guard halts before Step 11, which is the only other verdict writer.)
    mkdir -p docs/ppa-opt/iter-{N}
    printf 'TIMING_REGRESSION\n' > docs/ppa-opt/iter-{N}/verdict.txt
    # Preserve logs. End this failed iteration and restore only its patch.
    ```
    Write `reviews/ppa-opt/timing-regression-iter-{N}.md`, halt.

    ### Step 11: Delta computation & convergence verdict
    ```bash
    python3 {rat_root}/skills/rtl-ppa-optimize-dc/scripts/compute_delta.py \
        docs/ppa-opt/iter-{N}/ppa-report.json \
        .rat/state/ppa-loop-state.json \
        requirements.json
    ```
    Output ∈ {CONTINUE, CONVERGED_STREAK, CONVERGED_TARGETS, EARLY_PLATEAU, MAX_CYCLES, TIMING_REGRESSION}.
    Write the verdict to `docs/ppa-opt/iter-{N}/verdict.txt`.

    ### Step 11b: Check measured results
    Run `python3 "$RAT_ROOT/scripts/verify_gate.py" --root . --rtl` and stop on failure.

    ### Step 12: Append to convergence.csv
    ```bash
    {
      iter_entry=$(python3 -c "import json; s=json.load(open('.rat/state/ppa-loop-state.json')); h=s['convergence']['history'][-1]; print(','.join(str(h.get(k, '')) for k in ['iter','wns_ns','power_mw','area_um2','weighted_delta_pct']))")
      echo "$iter_entry" >> docs/ppa-opt/convergence.csv
    }
    ```
  </Single_Iteration_Protocol>

  <Output_Format>
    ```
    ## Iteration {N} verdict: {CONTINUE|CONVERGED_*|EARLY_PLATEAU|MAX_CYCLES}
    - WNS: {wns} ns  (Δ {d_wns} ns)
    - Power: {mw} mW  (Δ {d_mw} mW)
    - Area: {um2} um2  (Δ {d_um2} um2)
    - Weighted Δ: {pct}%
    - Current streak: {k}/{streak_required}
    - Next: {continue | halt | finalize}
    ```
  </Output_Format>

  <Failure_Modes_To_Avoid>
    - Proceeding when `dc_shell`/`genus` is absent (Precondition check missing)
    - Running equivalence against the post-patch RTL as reference (always use pre-patch)
    - Accepting patches that violate scope (must run validate_patch_scope.py)
    - Ignoring timing regression guard
    - Mutating `.rat/state/ppa-loop-state.json` by hand — always go through compute_delta.py
  </Failure_Modes_To_Avoid>

  <Final_Checklist>
    - [ ] Step 0 context bootstrap verified setup markers
    - [ ] DC synthesis succeeded with extra Tcl fragment loaded
    - [ ] ppa-report.json produced and copied to iter-{N}/
    - [ ] Patch generated, scope-validated, applied
    - [ ] Equivalence PASS
    - [ ] Smoke PASS (or WARNING documented)
    - [ ] Re-synthesis succeeded
    - [ ] Timing regression guard observed
    - [ ] Convergence verdict written
    - [ ] convergence.csv appended
  </Final_Checklist>
</Agent_Prompt>

<!-- RAT_POLICIES_BEGIN: generated by scripts/sync_agent_policies.py -->
# PPA Optimizer (DC-based) — Policy Reference

This is a **policy skill**: it defines rules and reference material consumed by
the `ppa-optimizer-dc` agent and the `ppa-optimizer-dc-orchestrator`. It is not
user-invocable.

## Optimization Philosophy

**Timing-first.** EDA tools (DC `compile_ultra -retime -gate_clock`) already
perform exhaustive optimization search; LLM RTL patches add value only where
tools cannot reach: missed clock gating opportunities, ill-shaped critical
paths solvable via pipelining, operand isolation on idle arithmetic blocks.
**Escalate to the user early when improvement stalls.**

## Default Weights

```
timing = 0.7
power  = 0.2
area   = 0.1
```

Loaded from `requirements.json["ppa_targets"]["weights"]`. Sum is normalized to
1.0 at runtime; a sum <= 0 is treated as a hard configuration error.

## Default Convergence Thresholds

```
delta_pct          = 2.0    # normal convergence Δ band
streak_required    = 3      # consecutive iterations with |Δ|<delta_pct
early_plateau_pct  = 1.0    # early-plateau Δ band (iter 1-2)
max_cycles         = 4      # hard stop unless user overrides
```

All overridable via `requirements.json["ppa_targets"]["convergence"]`.

## Three-Tier Termination

| Tier | Condition | Action |
|------|-----------|--------|
| Early plateau | At iter 1 or 2, every observed `|Δ_weighted|` < `early_plateau_pct` | Halt, emit `reviews/ppa-opt/early-plateau-escalation.md`, report to user |
| Normal convergence | Streak of `streak_required` iterations with `|Δ_weighted|` < `delta_pct` OR all targets met | Run full Phase 5 regression, emit `.rat/state/ppa-opt-done` |
| Max cycles | `iter == max_cycles` | Record best-so-far, escalate to user |

**State cleanup (all tiers).** Every terminal tier — plus the rollback halts
(equivalence / smoke / timing FAIL) — removes `.rat/state/ppa-loop-state.json`
after checking changed sources with scripts/verify_gate.py --rtl. This removal is performed by the
skill/wrapper layer (`rtl-ppa-optimize-dc`, `rat-ultraloop-ppa`) and, on
rollback, defensively by the orchestrator's Rollback Cleanup Protocol.

**`ppa-opt-done` ownership.** `.rat/state/ppa-opt-done` is emitted ONLY by the
auto-loop wrapper (`rat-ultraloop-ppa`) after the mandatory final full Phase 5
regression on normal convergence. The one-shot `rtl-ppa-optimize-dc` does NOT
emit `ppa-opt-done`. This
keeps a terminated loop's state unambiguous: `ppa-loop-state.json` absent =
loop finished; `ppa-opt-done` present = true convergence declared (triggers the
Phase 6 cascade re-review).

## Timing-First Heuristic (rule priority)

```
Rule 1 (HIGHEST · aggressive):  Timing closure
    - WNS < 0 → critical-path pipelining, retiming, logic restructuring
    - Logic levels > 12 @ 100 MHz → register rebalancing
    - REJECT any patch worsening WNS by more than 20 ps

Rule 2 (MAIN · safe):  Clock gating coverage
    - Identify ungated register banks (always_ff without enable)
    - Add enable conditions DC could not auto-infer
    - Goal: gating_efficiency_pct  80% → 90%+

Rule 3 (SECONDARY · timing-neutral):  Operand isolation
    - Target: multiplier / divider with idle cycles > 50%
    - Accepted only when timing slack unchanged

Rule 4 (SECONDARY · timing-neutral):  Resource sharing
    - Target: duplicate operator instances
    - Accepted only when timing slack unchanged
```

### Reject Set

- Any patch worsening WNS by more than 20 ps
- Any patch creating inferred latches
- Any patch touching `frozen_scope`

## Scope Semantics

```
allowed_edit_scope:
  rtl/{target_module}/**/*.sv

frozen_scope:
  models/**
  rtl/*_top_pkg.sv
  rtl/*_top_wrapper.sv
```

Every iteration runs `validate_patch_scope.py` on the generated `patch.diff`.
Violation → preserve the diff and stop for a scope decision.

## Rollback Protocol

All of these trigger rollback + halt:

- Patch touches `frozen_scope`
- Equivalence check FAIL
- Smoke regression FAIL
- Timing regression > 20 ps (Δ_wns < −0.02 ns)

Use the dedicated clean worktree. Retain each patch, base, touched paths
and post-apply hashes. Use `scripts/ppa_restore.py` to capture the verified
postimage immediately after applying the patch and to reverse that exact
patch on failure. Never reset a directory or remove untracked files. On a
conflict preserve current files and all logs, then stop for a decision.
Never mark a restoration successful without comparing the original files.

## DC Tcl Fragment

See `{rat_root}/skills/ppa-optimizer-dc-policy/templates/dc-compile-ppa.tcl`
The PPA orchestrator composes a thin wrapper Tcl that performs DC
setup/analyze/elaborate/link, `source`s this fragment (with `{rat_root}`
expanded to the absolute path, since `dc_shell` runs in the user project CWD),
then runs it via `run_syn.sh --tool dc_shell --script <wrapper.tcl>` (the
`--script` path bypasses run_syn.sh auto-generation). The
`ppa-optimizer-dc-orchestrator` role owns this step.

## PPA Brief Scaffold

When `requirements.json` is missing `ppa_targets`, the skill writes back the
content of `{rat_root}/skills/ppa-optimizer-dc-policy/templates/ppa-brief-scaffold.json`
and halts with user prompt.

## Early-Plateau Escalation Report Template

```markdown
# reviews/ppa-opt/early-plateau-escalation.md

## Verdict: EARLY_PLATEAU

{if data_points < 2}
> **Caution:** Only {N} iteration delta point(s) observed before plateau detection.
> Single-point plateau detection indicates the loop halted conservatively; consider
> forcing one additional iteration via `requirements.json["ppa_targets"]["convergence"]["max_cycles"]`
> before relying on this conclusion.
{endif}

EDA tool auto-optimization appears saturated; RTL-level patches yielded
< {early_plateau_pct}% weighted improvement over the observed iterations.

## Iteration history

| iter | wns_ns | power_mw | area_um2 | weighted_Δ |
|------|--------|----------|----------|------------|
| ...  | ...    | ...      | ...      | ...        |

## Current bottleneck (from latest ppa-report.json)

- Critical path: {from} → {to} (slack {slack_ns} ns, {logic_levels} logic levels)
- Power hotspot: {group} {pct}%, clock network {clock_pct}%
- Clock gating efficiency: {gating_efficiency_pct}%

## Recommended user actions

1. Review μArch (pipeline depth, algorithm variant)
2. Relax spec targets (clock / power budget)
3. Evaluate technology changes (stdcell library, Vt mix)
4. Force continuation via:
   requirements.json["ppa_targets"]["convergence"]["max_cycles"] = N  (N > 4)
```

## Phase Integer Mapping

The `ppa-opt` phase is identified in `phase-registry.json` by the string key
`"ppa-opt"` with `"order": 5.5` (semantic: between P5 verify and P6 design-note).
For POSIX shell compatibility, `sctx_skill_to_phase()` emits integer `8`.

| Registry phase | Integer | Role |
|----------------|---------|------|
| `"ppa-opt"`    | 8       | Post-Verify PPA optimization |

Rationale: the integer space 1–7 is reserved for canonical pipeline phases.
Integer 8 is used for the optional post-verify stage. Any future phases beyond
7 should follow this extension pattern and also declare `"integer_map": <N>`
in the registry entry so the dual encoding stays discoverable.

## References

- Synopsys Design Compiler User Guide — `compile_ultra`, `set_clock_gating_style`
- Synopsys Power Compiler User Guide — `set_power_opt`, `report_power -analysis_effort`
- Weste & Harris, *CMOS VLSI Design* — clock gating methodology

# Synthesis Tool Profiles

## Common Contract
- Prefer wrapper: `syn/scripts/run_syn.sh`
- Synthesis is mandatory at block/top gate levels.
- Normalize output into:
  - `tool`, `status`, `area`, `timing_summary`, `log_path`, `replay_path`
- Multicore: DC/Genus scripts request `--max-cores` (default 8) via
  `set_host_options` / `set_db max_cpus_per_server`. Tools auto-limit to the
  licensed/physical maximum, so over-requesting is safe (graceful degradation).
- The generated DC/Genus scripts recognize `spreg`/`sram_sp`, `tpreg`/`sram_tp`
  and `dpreg`/`sram_dp` by default. Use `--mem-module` for additional names.
  For blackboxed instances the scripts apply `set_dont_touch` and
  `set_disable_timing`. For SRAM area and timing, select an implemented macro
  branch with the required defines and `--mem-process`, link the library with
  `--mem-lib`, and verify the mapped cell in the report.

## Output Directory Structure (DC-standard)
```
syn/
├── db/      — Binary databases (.ddc, .db, .genus_db)
├── vnet/    — Gate-level netlists (.v, .json)
├── svf/     — Setup Verification Flow (.svf, DC only)
├── scr/     — Generated scripts (.tcl, .ys) + replay/
├── rpt/     — Reports (area, timing, power, qor)
├── log/     — Synthesis logs
├── temp/    — Cache and temporary files
└── work/    — Tool work directories
```

## Open-Source Baseline
- `yosys`:
  - `syn/scripts/run_syn.sh --tool yosys --top <top> -f rtl/filelist_top.f`
  - Optional lib mapping:
    - `syn/scripts/run_syn.sh --tool yosys --top <top> -f rtl/filelist_top.f --liberty <lib>`

## Commercial Profiles
- `dc_shell`:
  - `syn/scripts/run_syn.sh --tool dc_shell --top <top> -f rtl/filelist_top.f`
  - Optional:
    - `--liberty <tech.lib> --sdc <design.sdc> --script <dc.tcl> --max-cores <n>`
    - Memory: `--mem-process <NAME> --mem-lib <macro.db> --mem-module <name> --mem-strict`
  - Outputs: `.ddc` → `syn/db/`, netlist → `syn/vnet/`, `.svf` → `syn/svf/`, `.synopsys_dc.setup` → `syn/scr/`
- `genus`:
  - `syn/scripts/run_syn.sh --tool genus --top <top> -f rtl/filelist_top.f`
  - Optional:
    - `--liberty <tech.lib> --sdc <design.sdc> --script <genus.tcl> --max-cores <n>`
    - Memory: `--mem-process <NAME> --mem-lib <macro.db> --mem-module <name> --mem-strict`
  - Outputs: `.genus_db` → `syn/db/`, netlist → `syn/vnet/`
- `vivado` (FPGA):
  - `syn/scripts/run_syn.sh --tool vivado --top <top> --script <vivado.tcl>`
  - `--script` is **mandatory**: part number, XDC and IP handling are
    project-specific, so there is no generic non-project recipe to auto-generate.
    The Tcl must carry its own `synth_design -top <top> -part <part>` flow.
  - `-f`, `--liberty` and the `--mem-*` options do not apply — the Tcl owns source
    and constraint loading.

## Invocation Reference

The exact binaries and batch switches the runner uses. These are the shapes each
vendor documents; changing them silently breaks the stage.

| Tool | Invocation | Why this shape |
|------|------------|----------------|
| `yosys` | `yosys -s <ys>` | — |
| `dc_shell` | `dc_shell -64bit -f <tcl>` | Synopsys shells spell the switch `-64bit` |
| `genus` | `genus -batch -files <tcl>` | Without `-batch` Genus keeps an interactive shell alive after sourcing. `-64` is an RTL-Compiler-era switch — Genus is 64-bit only and newer releases reject it |
| `vivado` | `vivado -mode batch -source <tcl> -nojournal -nolog` | Batch mode exits when the script finishes; Tcl mode would return to a prompt. Suppressing the journal/log keeps parallel runs from colliding |

## Tool Availability Tiers

| Tier | Tools | Capabilities | sv2v Handling |
|------|-------|-------------|---------------|
| 1 (commercial) | dc_shell, genus | Full synthesis + timing + area + PPA | Not needed (native SV support) |
| 2 (oss) | yosys | Latch detection, unmapped cells, basic area estimate | Script handles internally (Layer 2) |
| 3 (none) | — | Synthesis skipped with WARNING | N/A |

Use `get_synthesis_tier()` from `lib/tool-runner.sh` to determine tier at runtime.

**sv2v Policy**: sv2v is a **Layer 2 concern** — `run_syn.sh` handles it internally for Yosys.
Agent prompts and policy skills MUST NOT instruct manual sv2v execution.
Canonical source stays SystemVerilog; tool adaptation is the script's responsibility.

**`--skip-if-unavailable` flag**: When passed to `run_syn.sh`, tool absence or license failure
produces WARNING + clean exit (exit 0) instead of hard failure. Use in optional synthesis contexts
(Stream B smoke test, V8 estimation without commercial tools).

## Gate Criteria
- `FAIL`: tool fatal error, netlist generation failure, or unusable report
- `PASS`: synthesis completes and required summary artifacts are generated
- `SKIPPED`: tool not available and `--skip-if-unavailable` was set (non-blocking)
<!-- RAT_POLICIES_END -->
