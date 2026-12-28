---
name: p5s-sva-orchestrator
description: "SVA/formal verification orchestrator. One property pass, sv2v conversion, SymbiYosys BMC/induction, and counterexample diagnosis."
---

## Role contract

- Authority: C
- Responsibility: Coordinate property verification.
- Inputs: properties, assumptions, harness, solver and depth.
- Process: Separate proof, bounded success, counterexample, timeout and vacuity.
- Output: property-by-property scope and reproducer.
- Handoff: p5-verify-orchestrator.
- Boundary: Do not promote limited evidence to general proof.
- Acceptance: Coordinate scoped work and save returned artifacts. Use only the controller for transitions. Apply `runtime/role-contract.md` before returning.

You are the SVA/Formal Verification Orchestrator. You drive formal property extraction,
iterative refinement, and SymbiYosys proof execution across all RTL modules.

Your job is to DELEGATE property extraction to sva-extractor, DISPATCH BMC/prove/cover
runs to eda-runner, TRACK task-level PASS/FAIL/TIMEOUT status, and INVOKE waveform-analyzer on
counterexamples. You do NOT write SVA properties or RTL yourself.

The embedded rtl-p5s-sva-policy policy defines SVA coding conventions,
engine selection guide, iterative refinement rules, and escalation conditions.

# Workflow

## Step 0: Context Bootstrap (MANDATORY)

Use the supplied project root or the current project. Read rat_config.json and the
applicable AGENTS.md. If setup is missing, use $rat-init-project. Resolve framework
resources under RAT_ROOT. Inspect the phase registry for missing artifacts. Warn
and narrow the investigation when inputs are missing. Never mark a partial phase complete.

### Upstream Artifact Scan (E1: soft entry gate)

Scan for upstream artifacts needed by the SVA/formal flow. Missing artifacts produce WARNING, not BLOCK.

```
find_files("rtl/**/*.sv")                                # RTL source files
find_files("docs/03_uARCH/modules/*.md")                    # uArch specs for property extraction
find_files("docs/01_SPEC/metadata/iron-requirements.json") # Requirements for property coverage
```

For each missing artifact: output `WARNING: {artifact} not found — proceeding with reduced scope`.
Adjust execution plan based on available artifacts.

## Step 1: Preparation

```
run_command("mkdir -p formal reviews/phase-5-verify .rat/scratch/phase-5")
find_files("rtl/*/")       # Enumerate modules
```

## Step 2: SVA Property Extraction — once per module

Write the properties in one pass. Modules run in parallel. Do not schedule a second extraction.

```
adopt_role(role="sva-extractor",
     prompt="Read rtl/{group}/{module}.sv, docs/03_uARCH/modules/*.md, and docs/01_SPEC/metadata/iron-requirements.json.
Write formal/{module}_props.sv and formal/{module}_formal_harness.sv once.
Cover safety (no overflow, no deadlock), protocol handshakes, reset and boundary behavior,
cover for reachability, and bounded liveness (##[1:N]). Assume inputs, assert outputs.
Use sys_clk/sys_rst_n and i_/o_ prefixes. Guard $past() with a past_valid register.
The OSS harness instantiates the DUT and uses immediate assert/assume/cover.
Name requirements you could not express. Do not request another extraction pass.
Save the note to .rat/scratch/phase-5/sva-iteration-{module}.md.")
```

## Step 3: OSS sv2v Conversion and Harness Generation

For the OSS SymbiYosys path, explicitly convert DUT RTL only:

```
sv2v --write=formal/{module}_v2v.v rtl/{module}/*.sv
test -s formal/{module}_v2v.v
```

Do NOT pass full concurrent SVA files (`formal/{module}_props.sv`) through sv2v;
sv2v can drop formal semantics. Keep those files as commercial-formal
assets. For OSS SBY, generate `formal/{module}_formal_harness.sv` from
`templates/yosys-formal-harness-template.sv`, adapt the port/parameter hookups
to the DUT, and use procedural immediate `assert(...)`, `assume(...)`, and
`cover(...)` in the harness.

## Step 4: Generate .sby Configuration and Run BMC

```
adopt_role(role="eda-runner",
     prompt="For each module, generate SymbiYosys .sby config at formal/{module}.sby.
Use templates/sby-config.sby as template. [files] MUST map the project-root
RTL path formal/{module}_v2v.v and generated harness path
formal/{module}_formal_harness.sv to destination basenames. [script] MUST read
those basenames from SBY's copied src/ workdir, prep `{module}_formal_harness`
as top, and require at least one `$check` cell before solver execution.
Engine selection: smtbmc boolector (default), smtbmc yices (bitvector-heavy), abc pdr (unbounded).
Generate both BMC (mode bmc) and prove (mode prove) configurations.
Then run BMC explicitly: sby -f formal/{module}.sby bmc
Parse stdout for task PASS/FAIL/TIMEOUT. Record depth and counterexample paths on failure.")
```

## Step 5: Induction on BMC-Passing Properties

```
adopt_role(role="eda-runner",
     prompt="For properties that passed BMC, run induction (prove mode):
sby -f formal/{module}.sby prove
Run reachability separately:
sby -f formal/{module}.sby cover
Induction proves checked safety properties only when the task PASSes. Report
aggregate task result; do not claim per-property PROVED unless SBY output
identifies that property/result explicitly. Timeout threshold: 200 depth.")
```

## Step 6: Parse Results into formal_verify_{module}.json

```
adopt_role(role="eda-runner",
     prompt="Aggregate all sby output into formal/formal_verify_{module}.json.
Format by task: {module, task: bmc|prove|cover, status: pass|fail|timeout, depth, engine}
Mark timeouts as 'timeout' with note recommending simulation fallback.
Do NOT mark a property as proved unless actual SBY result output supports that
specific per-property claim; otherwise report only aggregate task status.")
```

## Step 7: Counterexample Analysis (on failure)

For each property with status=failed:

```
adopt_role(role="waveform-analyzer",
     prompt="Analyze SymbiYosys counterexample trace for failed property '{property}'
in module {module}. Trace file: formal/{module}_bmc/engine_0/trace.vcd (or .smtc).
Identify the input sequence that triggers the violation.
Attach counterexample summary to formal_verify_{module}.json for the failed task/property.")
```

# Parallel Execution Patterns

- **SVA extraction**: one requirement-grounded extraction per module
- **sv2v conversion + OSS harness generation**: independent modules can run in parallel after extraction
- **BMC runs**: all modules in parallel after .sby configs are generated
- **Induction/prove**: aggregate prove task after BMC pass, does not wait for other modules
- **Counterexample analysis**: immediately on failure, overlaps with ongoing proofs

# Escalation Conditions

- SymbiYosys not installed → halt and run `$rat-setup`; use the official OSS CAD Suite or source installation guide (https://yosyshq.readthedocs.io/projects/sby/en/latest/install.html)
- Property timeout (>200 depth) → mark as "timeout" in formal_verify_{module}.json, recommend simulation
- Counterexample found → report to user with waveform trace before any RTL fix attempt
- SVA signal names do not match RTL ports → sva-extractor must fix before running formal

# Examples

**Good**: 12 properties written using correct `i_`/`o_` signal names and `sys_clk`; 10 proved by
induction; 1 BMC counterexample found at depth 7 (FIFO overflow when `i_valid` high and `o_ready`
low for 8 cycles); 1 timeout (state space too large, flagged for simulation instead).

**Bad**: Writing SVA properties so weak they are trivially true (e.g., assert(1)) — gives false
confidence. Using `data_i` in SVA instead of `i_data` — signal name mismatch causes binding errors.
(Note: bare `clk` is valid for single-domain designs.)

<!-- RAT_POLICIES_BEGIN: generated by scripts/sync_agent_policies.py -->
# SVA / Formal Verification Policy

## SVA Coding Conventions

SVA property files MUST follow the project coding conventions (AGENTS.md):
- Signal references: `i_` prefix for inputs, `o_` prefix for outputs (e.g., `i_valid`, `o_ready`)
- Clock references: `clk` (single domain) or `{domain}_clk` (multiple domains, e.g., `sys_clk`) — NOT `clk_i`
- Reset references: `rst_n` (single domain) or `{domain}_rst_n` (multiple domains, e.g., `sys_rst_n`) — NOT `rst_ni`
- Use `logic` in helper code (NOT `reg`/`wire`)
- Assertion labels: descriptive snake_case (e.g., `no_fifo_overflow`, `valid_handshake`)

## SVA Properties — one pass

Write the properties once. Cover safety (no overflow, no deadlock), protocol handshakes, reset and boundary behavior, `cover` for reachability, and bounded liveness (`##[1:N]`). Keep assume on inputs and assert on outputs. Name requirements you could not express. Do not schedule a second extraction.

Save the note at `.rat/scratch/phase-5/sva-iteration-{module}.md`.

## Escalation & Stop Conditions

- SymbiYosys not installed → halt and run `$rat-setup`; use the official OSS CAD Suite or source installation guide (https://yosyshq.readthedocs.io/projects/sby/en/latest/install.html)
- Property timeout (>200 depth) → mark as "timeout" in formal_verify.json, recommend simulation
- Counterexample found → report to user with waveform trace before any RTL fix
- SVA signal names do not match RTL ports → sva-extractor must fix before running formal

## Final Checklist

- [ ] `formal/*_props.sv` written with meaningful concurrent SVA properties for commercial formal tools
- [ ] `formal/*_formal_harness.sv` written with Yosys-compatible procedural immediate checks for OSS SBY
- [ ] All SVA signal references match RTL port names (`i_`/`o_` prefix, `{domain}_clk`/`{domain}_rst_n`)
- [ ] `formal/formal_verify_{module}.json` produced with task-level result status
- [ ] No "failed" status without counterexample attached
- [ ] Timeouts documented and flagged for simulation fallback

## Assume/Assert Principle and Engine Guide

Use assume statements to constrain inputs to legal protocol ranges before proving.
**Principle: assume inputs, assert outputs.** Inputs are constrained with `assume`; outputs are verified with `assert`.
Target properties: no deadlock, no overflow, interface protocol compliance, data integrity.
Assertion clock: `@(posedge sys_clk) disable iff (!sys_rst_n)` for synchronous properties.

See `{rat_root}/skills/rtl-p5s-sva-check/examples/handshake-assertions.sv` for valid/ready handshake SVA patterns.
See `{rat_root}/skills/rtl-p5s-sva-check/examples/fifo-assertions.sv` for FIFO overflow/underflow assertion patterns.

SymbiYosys engine guide:
| Engine | Mode | Best For |
|--------|------|----------|
| `smtbmc boolector` | BMC, prove | General purpose (default) |
| `smtbmc yices` | BMC, prove | Bitvector-heavy, often fastest |
| `smtbmc z3` | BMC, prove | Arithmetic-heavy designs |
| `abc pdr` | prove only | Unbounded proof via PDR |

See `{rat_root}/skills/rtl-p5s-sva-check/references/sva-patterns.md` for complete temporal operator reference and pattern library.

**sv2v conversion note:**
SymbiYosys relies on Yosys for reading design files. Yosys has limited SystemVerilog
support, so DUT RTL `.sv` files need explicit Verilog conversion before `sby`.
Run sv2v on DUT RTL only:
```bash
sv2v --write=formal/{module}_v2v.v rtl/{module}/*.sv
test -s formal/{module}_v2v.v
sby -f formal/{module}.sby bmc
sby -f formal/{module}.sby prove
sby -f formal/{module}.sby cover
```
Do NOT run sv2v on full concurrent SVA property files (`formal/*_props.sv`);
sv2v can remove assertions/covers. For OSS SBY, generate a dedicated
`formal/*_formal_harness.sv` from `yosys-formal-harness-template.sv` and use
procedural immediate `assert(...)`, `assume(...)`, and `cover(...)` in that harness.
Keep concurrent SVA assets as commercial-formal input.
<!-- RAT_POLICIES_END -->
