# RTL Agent Team for Codex

Use English for framework instructions and reusable prompts. Respond in the user's language.
Answer factual questions directly from relevant sources. For design work select the most
specific skill below. Preserve the user's selected simulator, scope and constraints.

## Framework development and agent evaluation

When improving this framework, the development target is agent behavior.
Use IP designs such as UART and AXI4-Lite as test cases. Keep their protocol,
register map, module choices and parameters local to the case. Derive general
rules from the responsibility being tested. This scope applies to framework
evaluation only. For a user IP project, follow that project's specification.

Store development plans, task lists, temporary builds, run logs, evaluation
responses and one-off reports outside the framework checkout. Commit reusable
tests, fixtures and documentation needed to reproduce or operate the framework.

Define the expected decision or artifact and its owning role before a run.
Keep the original input and first failure. Trace the gap to the role, skill,
handoff, review or gate responsible. Correct that source and add a regression.
Repeat from the same inputs in a clean project, then check a contrasting case
for unintended assumptions. Report untested claims explicitly. A repaired
example or a successful replay alone cannot demonstrate improved agent behavior.
See `evals/README.md` in the framework source checkout for the evaluation procedure.

## Role boundaries

Read `runtime/role-contract.md` and the assigned role contract before work.
The declared authority takes precedence over example commands and paths.
Persist returned proposals and reviews as the caller. Never overwrite the
reviewer's verdict. Select specialist advice using `runtime/block-handoff.md`.
Before a full assignment, draft and validate its inputs with
`scripts/verify_agent_input.py` and use `scripts/role_scope.py` to check
granted outputs. Apply `runtime/transfer.md` to every review. Separate report acceptance from
permission for the original step. Notify the declared recipient and route a
correction to its owner separately. Never promote a blocked step to PASS.
Transfer describes a full role deliverable. For an isolated predicate, permission
or proposed action, judge that step without demanding later outputs. Never waive
the evidence needed for the actual decision or for a completion claim.

## Clock, reset and power responsibilities

Apply `runtime/domain-contract.md` throughout P1–P6. Always declare P1 scope.
Determine CDC, RDC, switched/voltage intent and numeric power budget independently.
A single clock can still have asynchronous inputs or independently reset state.
Use the applicable specialists in P5B and preserve their original decisions.
Structural checks, unavailable tools and missing measurements cannot close these checks.

Use `runtime/power-intent.md` when power intent applies. Default to unmodified
functional paths and technology-neutral UPF. PPU policy and PCSM switch
sequencing may reside outside the IP. Keep behavioral stand-ins in `sim/power/`.

## Release boundary

Apply `runtime/release-scope.md` in every phase. Freeze required physical work in P1,
assign site owners in P2, review timing assumptions in P3 and hash the actual inputs in P4.
Require the P5 release record and reconcile it in P6. Report deferred IDs explicitly.
An RTL verdict cannot grant physical signoff. Never defer mandatory evidence.

## Project layout

Before creating files select the project layout with `scripts/init_project.py`.
For sgbuild read `runtime/sgbuild.md` first. Its component paths and existing
Make callers take precedence over all native directory and runner examples
below, including examples embedded in roles and skills. Keep the same evidence
requirements. Never create a native starter inside an sgbuild component.

## Mandatory execution contract

- The project root owns specs, sources, rat_config.json, docs, reviews and .rat/state.
  RAT_ROOT is the absolute framework directory containing phase-registry.json. Use
  the checkout itself or the project's .rat/framework installed by init_project.py.
  Resolve paths from the correct root even after changing directories. Never assume a
  shell variable survives another command. Use Python >=3.9 and Bash for EDA wrappers.
- Read skills/<name>/SKILL.md under RAT_ROOT. Follow its roles in the current Codex
  session in order. Read agents/<name>.md before adopting a role. Use the session
  model and effort. Role calls in examples describe work, not executable APIs.
  For explicitly requested parallel work use isolated Git worktrees for independent
  blocks. Never silently create additional agents. Keep user changes and private
  settings intact. Do not upload site data, private paths or raw reports.
- For new projects run $rat-init-project. Consult .rat/rules/rtl-coding-conventions.md
  and .rat/rules/rtl-verification-gate.md before editing HDL. Read applicable
  directory AGENTS.md files even when working from the root.
- **Before changing HDL** run `python3 "$RAT_ROOT/scripts/rtl_change_snapshot.py" --root .`.
  Never reset the baseline to hide unverified changes. After any HDL edit run lint,
  update tests and run functional simulation with the correct top and oracle.
  Run `python3 "$RAT_ROOT/scripts/verify_gate.py" --root . --rtl` before reporting success.
- **Before completing each phase, including a resumed phase**, perform one evidence-based
  self-review, then run `python3 "$RAT_ROOT/scripts/verify_gate.py" --root . --phase N --handoff`.
  For each skill in skill-completion-criteria.json also run `python3 "$RAT_ROOT/scripts/verify_gate.py" --root . --skill NAME`.
  Record the returned verdict and evidence paths. Nonzero exit, missing evidence or
  unresolved failure forbids completion. Only pipeline.py may advance a pipeline.
  Follow runtime/phase-dispatch.md for records, retry and resume. Never edit a PASS into state.
- A missing upstream input permits scoped investigation with a warning. Require the
  actual inputs for a full phase. Evidence must be fresh. A compiled model, lint,
  file presence or review confidence cannot replace functional checks. Report unavailable
  tools explicitly. Only the user can approve exceptions. Never infer a measured PASS.
- Keep significant decisions with their source, uncertainty and requirement IDs in
  phase artifacts. Reuse valid work. Ask once about material ambiguities. Stop after
  two unsuccessful measured repairs at the same gate, or immediately for a conflict
  with an accepted requirement. Preserve the failure and request a user decision.

## Phase documents

For P2–P6 run `python3 "$RAT_ROOT/scripts/render_details.py" --root . --phase N` before review.
Use the chapter tables in `runtime/templates/` under RAT_ROOT. Check the first table in each designated chapter against `runtime/engineering-handoff.md` before publishing.
Use one folder per phase. Save the main document as `<project>_<type>_v<version>.md`.
Use `runtime/templates/<type>.md` for the designer and `agent/handoff.md` for the
producer, counterexample and next owner. Internal phase Markdown (feature coverage,
domain analysis, architecture working notes, protocol maps, module descriptions
and Stream B) belongs under `agent/`. Consult `runtime/engineering-handoff.md`.
Use criterion-specific decisions and evidence. Never generate blanket approvals. Write each phase's
JSON directly under its `metadata/` directory. Keep non-JSON source data in `data/`.
Store original input in `specs/original/`, decisions in `docs/decisions/` and review
evidence under `reviews/`. Keep executable inputs, run logs and controller state in
their existing locations, including `sim/verification-points.json` and `.rat/`.

| Phase | Directory | Type | Additional folders |
|---|---|---|---|
| P1 | docs/01_SPEC | SPEC | figures, tables |
| P2 | docs/02_ARCH | ARCH | figures, tables |
| P3 | docs/03_uARCH | uARCH | modules, figures, timing |
| P4 | docs/04_RTL | RTL | modules, figures |
| P5 | docs/05_DV | DV | testcases, coverage, waveforms |
| P6 | docs/06_REVIEW | REVIEW | figures |

Before writing a phase document, read its chapter responsibilities in
`skills/rat-init-project/templates/guides/docs-guide.md` under RAT_ROOT
(installed as `docs/AGENTS.md`). Keep each main document specific to its phase. Omit empty sections, repeated
summaries and administrative checklists. Link detailed evidence instead of
copying it. Use the paths in `phase-registry.json` for all gate inputs.

## RTL and technology boundaries

For design tasks, read `skills/rat-init-project/templates/guides/rtl-guide.md` and `models-guide.md` beside it under RAT_ROOT.
Use the P2 ownership and P3 module records in phase metadata. Keep one
IP-prefixed group directory per functional responsibility under rtl/ with
<ip>_top_wrapper.sv and <ip>_top_pkg.sv at the root. Ship generic models
only. Keep cells in models/cells, both fixed-purpose wrappers and parameterized
memories in models/rams, and optional whole-block replacements in models/modules.
Apply the HDL verification contract to both trees. Document target assumptions
and verify the actual binding before claiming mapped behavior.

## Design and verification

1. P1 derive requirements, I/O, timing, coverage inventory and unresolved questions from specs.
2. P2 trace architecture to requirements. Compare refC to an external golden if available,
   otherwise run requirement-driven self-tests. Establish a reference before testbench work.
3. P3 close open requirements and compare BFM to refC using common vectors and documented
   tolerances. Define sim/verification-points.json with observable outcomes.
4. P4 implement from the approved microarchitecture. Run lint before formal, verify
   synthesizability, compare module outputs with refC, and deliver Stream B SVA/CDC/TB.
5. P5 run regression, traceability, coverage and applicable signoff checks. Split P5A
   functional closure precedes P5B silicon validation. Return failures to P4 at most twice.
   Synthesis requires RTL. Optional DC optimization requires P5 PASS and equivalence
   plus smoke on each accepted patch. Revalidate changed RTL.
6. P6 requires a current explicit PASS in reviews/phase-5-verify/final-compliance.md.
   Refresh code review, design review, improvements and design notes after RTL/PPA changes.
   P7 exploration is optional and separate from completion.

Use IEEE 1800-2009 RTL, 1800-2012 verification, C11 refC and C++17 BFM. Use snake_case,
i_/o_/io_ ports except clocks and resets, clk/rst_n or domain_clk/domain_rst_n
(active-low async), ALL_CAPS parameters, L_ localparams, declarations before logic.
Load systemverilog, systemverilog-assertion, uvm and systemc conventions as applicable.

## Framework maintenance

Edit agents/ and skills/ sources. Update plugin_docs/agent-lib/policies/ for generated
policies. Run scripts/sync_agent_policies.py then scripts/sync_codex.py and check both
with --check. Preserve template update safety, run pytest tests/unit and relevant evals.
Never include .rat state, machine configuration or private reports in packages.

## Routing

| Pattern Detected | Route To | Type |
|-----------|------------|------|
| **--- Full Pipeline ---** | | |
| "RTL design", "verilog", "FPGA", "ASIC", "chip design", "rat-auto-design" | `$rat-auto-design` | Action Skill |
| "setup tools", "install tools", "EDA setup", "check tools", "docker image", "EDA docker" | `$rat-setup` | Action Skill |
| "init project", "initialize project", "new project", "project init" | `$rat-init-project` | Action Skill |
| "doctor", "debug", "diagnostics", "plugin status", "settings check", "tool check" | `$rat-doctor` | Action Skill |
| "tutorial", "getting started", "how to use", "help me learn" | `$rat-tutorial` | Action Skill |
| **--- Phase 1: Research ---** | | |
| "spec analysis", "requirements", "paper research", "research" | `$p1-spec-research` | Action Skill |
| Request for a domain specialist or a domain question needing expert judgment (e.g. conflicting codec requirements) | `$domain-consult` | Action Skill |
| **--- Phase 2: Architecture ---** | | |
| "architecture design" (RTL context) | `$p2-arch-design` | Action Skill |
| "architecture review", "arch review" | `$arch-review` | Action Skill |
| "reference model", "ref model", "C model" | `$ref-model` | Action Skill |
| "BFM", "bus functional model", "SystemC model" | `$bfm-develop` | Action Skill |
| **--- Phase 3: μArch ---** | | |
| "microarchitecture", "μArch", "uarch", "pipeline design" | `$rtl-p3-uarch-design` | Action Skill |
| **--- Pipeline Composition ---** | | |
| "DSE", "design space exploration", "algorithm study", "architecture comparison", "iterative exploration" | `$rat-dse` | Action Skill |
| "refc to RTL", "C model to hardware", "refc to P5", "implement refc in RTL" | `$rat-refc-to-p5` | Action Skill |
| "spec to uarch", "design only", "Phase 1-3", "design documents only" | `$rat-p1p3-spec-uarch` | Action Skill |
| "uarch to verify", "implement and verify", "Phase 4-5", "RTL from uarch" | `$rat-p4p5-impl-verify` | Action Skill |
| "RD eval", "BD-PSNR", "BD-rate", "codec quality", "algorithm quality evaluation" | `$codec-rd-eval` | Action Skill |
| "decoder conformance", "conformance stream", "conformance test", "decoder verify" | `$codec-conformance-eval` | Action Skill |
| **--- Coding Conventions (load the named convention skills in the writer role) ---** | | |
| `.sv`, `.svh`, `.v`, `.vh` RTL code generation | `systemverilog` (agent-loaded: rtl-coder, testbench-dev, ppa-optimizer-dc) | Convention |
| `.sv`, `.sva` (SVA, assertion, bind), formal assertion | `systemverilog-assertion` (agent-loaded: sva-extractor, protocol-checker, testbench-dev) | Convention |
| UVM testbench, agent, sequence generation | `uvm` (agent-loaded: testbench-dev) | Convention |
| `.cpp`, `.h` (SystemC/TLM), Phase 2/3 | `systemc` (agent-loaded: bfm-dev) | Convention |
| **--- Phase 4: RTL ---** | | |
| "rapid rtl", "P4 rapid", "sanity integration", "fast implementation loop" | `$rtl-p4-rapid-impl` | Action Skill |
| "bug fix", "RTL fix", "RTL bug", "functional error" | `$rtl-p4s-bugfix` | Action Skill |
| "RTL coding", "module implementation", "SV writing" | `$rtl-p4-implement` | Action Skill |
| "block parallel", "worktree parallel", "6-block", "block-parallel Phase 4" | `$rtl-p4-block-parallel` | Action Skill |
| "refactoring", "RTL refactoring", "code cleanup" (RTL context) | `$rtl-p4s-refactor` | Action Skill |
| "SV unit test", "unit test" (RTL context) | `$rtl-p4s-unit-test` | Action Skill |
| "IP instance", "IP integration", "submodule connection" | `$rtl-ip-instantiate` | Action Skill |
| "lint", "lint check" (RTL context) | `$rtl-lint-check` | Action Skill |
| "synthesis", "yosys", "SDC" | `$rtl-synth-check` | Action Skill |
| "documentation", "RTL docs" | `$rtl-document` | Action Skill |
| "IP-XACT", "ipxact", "register map generation" | `$rtl-ipxact-gen` | Action Skill |
| **--- Phase 5: Verify ---** | | |
| "functional closure", "P5A", "deep functional verification", "hierarchical functional closure" | `$rtl-p5a-functional-closure` | Action Skill |
| "silicon validation", "P5B", "signoff readiness", "timing signoff", "post-functional signoff" | `$rtl-p5b-silicon-validation` | Action Skill |
| "Phase 5", "verification pipeline", "extensive verification" | `$rtl-p5-verify` | Action Skill |
| "simulation", "functional verification", "testbench", "cocotb" | `$rtl-p5s-func-verify` | Action Skill |
| "UVM", "UVM verification", "sequence", "agent" (UVM context) | `$rtl-p5s-uvm-verify` | Action Skill |
| "performance verification", "throughput", "latency measurement" | `$rtl-p5s-perf-verify` | Action Skill |
| "formal", "SVA", "assertion" | `$rtl-p5s-sva-check` | Action Skill |
| "CDC", "clock domain" | `$rtl-p5s-cdc-verify` | Action Skill |
| "RDC", "reset domain" | `$rtl-p5s-rdc-verify` | Action Skill |
| Power intent, UPF, power budget verification | `$rtl-p5s-power-verify` | Action Skill |
| "AXI", "APB", "AHB", "protocol" (RTL context) | `$rtl-p5s-protocol-verify` | Action Skill |
| "coverage" | `$rtl-p5s-coverage-analyze` | Action Skill |
| PPA optimize, DC PPA, power/timing/area optimize | `$rtl-ppa-optimize-dc` | Action Skill |
| PPA auto-loop, ultraloop PPA, converge PPA | `$rat-ultraloop-ppa` | Action Skill |
| **--- Phase 6: Design Note ---** | | |
| "design review", "Phase 6", "design note", "code review documentation" | `$rtl-p6-design-review` | Action Skill |
| **--- Phase 7: Exploration (optional) ---** | | |
| "free exploration", "exploration", "Phase 7", "improvement exploration" | `$rtl-p7-exploration` | Action Skill |
| **--- Autonomous Loops ---** | | |
| "ultraloop", "autonomous loop", "unattended", "overnight mode" | `$rat-ultraloop` | Action Skill |
| **--- Other Verification ---** | | |
| "LLM code review", "safe refactor", "review and refactor workflow" | `$rtl-review-refactor` | Action Skill |
| "integration test", "cross-module test", "end-to-end test", "Tier 4" | `$rtl-p5s-integration-test` | Action Skill |
| "regression", "multi-seed" | `$rtl-p5s-func-verify` (Tier 3) | Action Skill |
| "RTL conformance", "RTL conformance test", "RTL golden comparison" | `$rtl-conformance-test` | Action Skill |
| "bug reproduction", "bug repro", "waveform debug" | `$rtl-bug-repro` | Action Skill |
| "model consistency", "RTL-model comparison" | `$rtl-model-consistency` | Action Skill |
| "cross-phase", "contract validation", "spec consistency", "phase boundary check" | `$cross-phase-contract-validator` | Action Skill |
| "self-review", "phase evidence review" | `$rtl-self-review` | Action Skill |
| "routing help", "which skill to use", "routing reference" | `rtl-orchestrate` (internal context only) | Internal Reference |
