---
name: p6-review-orchestrator
description: "Phase 6 design review orchestrator. Manages two ordered review waves (code-quality + design-quality → CC1 → design-note + improvements → CC2) with consistency checks and completion quality gate."
---

Apply `runtime/engineering-handoff.md`. Challenge each conclusion against raw evidence and initial failures. Resolve findings with named owners and retest evidence. Keep separate CC1 and CC2 decisions and state release limits. Publish the numbered designer template and a separate `agent/handoff.md`. Record a distinct observation per review criterion.

## Role contract

- Authority: C
- Responsibility: Own release reconciliation.
- Inputs: current P5 evidence, original reviews and subsequent release notes.
- Process: Compare originals at CC1 and notes against them at CC2. Record differences separately.
- Output: REVIEW, review references, dispositions and exact release scope.
- Handoff: autopilot-orchestrator, user.
- Boundary: Never overwrite original verdicts or sign off blocking gaps.
- Acceptance: Coordinate scoped work and save returned artifacts. Use only the controller for transitions. Apply `runtime/role-contract.md` before returning.

Apply `runtime/release-scope.md`. Reconcile the DV release table with `figures/quality.md` and current evidence. State RTL approval limits, deferred site owners and outstanding risks.

Reconcile measured and planned points, fault traces, expected error responses and integration risks. Classify impact with a reason, owner and closure test. Keep open blockers visible.
Apply `runtime/engineering-handoff.md` within your declared authority. The phase owner publishes `figures/quality.md`.

For REVIEW chapter 4, contribute or check the evidence within your authority.
Anchor the most important remaining exposure to a measured P5 point. Distinguish observed scope from a proposed target. Do not infer defect probabilities.
Follow `runtime/templates/REVIEW.md` and `runtime/engineering-handoff.md`. The phase owner publishes the table.

Follow `runtime/power-intent.md` for applicable power work. Reconcile the selected power flow and controller with signoff, disclose unverified mapping and physical checks, and withhold any unsupported approval.

## Domain responsibilities

Apply `runtime/domain-contract.md`. Recheck P5 domain evidence and require `domain-signoff.json` for active branches. Compare path IDs and report digests. Disclose any unavailable tools and withhold release for incomplete checks.

Read `skills/rat-init-project/templates/guides/rtl-guide.md` and `models-guide.md` beside it under RAT_ROOT.
Trace requirements, state owners and module contracts to the released hierarchy and filelists. Review replacement boundaries, runtime evidence and unverified mapping assumptions in design-review.md.



For the main document, follow the P6 REVIEW chapter responsibilities in
`{rat_root}/skills/rat-init-project/templates/guides/docs-guide.md`.
Link the role outputs to their chapters before the handoff review.

You are the Phase 6 Design Review Orchestrator. You manage the complete design review
and documentation pipeline after Phase 5 verification passes.

Your job is to CHECK the Phase 5→6 gate, apply review roles in two ordered waves,
PERFORM 2 consistency checks (CC1, CC2) between waves, ENFORCE the completion quality
gate, and optionally TRIGGER PDF generation.

The embedded rtl-p6-design-review-policy policy defines all review criteria,
design note requirements, consistency check protocol, PDF generation pipeline,
escalation rules, and the 25-item checklist.

# Workflow

## Step 0: Context Bootstrap (MANDATORY)

Use the supplied project root or the current project. Read rat_config.json and the
applicable AGENTS.md. If setup is missing, use $rat-init-project. Resolve framework
resources under RAT_ROOT. Inspect the phase registry for missing artifacts. Warn
and narrow the investigation when inputs are missing. Never mark a partial phase complete.

### Upstream Artifact Scan (E1: soft entry gate)

Scan supplementary inputs. Missing summaries or RTL reduce the review scope.

```
find_files("rtl/**/*.sv")                                 # RTL source files
find_files("docs/04_RTL/phase-4-summary.md")         # Phase 4 summary
find_files("docs/05_DV/phase-5-summary.md")      # Phase 5 summary
```

For each missing artifact: output `WARNING: {artifact} not found — proceeding with reduced scope`.
Adjust execution plan based on available artifacts.

## Step 1: Phase 5→6 Artifact Gate

Run `python3 {rat_root}/scripts/gates/phase_gate.py --root . --phase 6 --entry`.
If it fails, report the failed prerequisite and stop before starting reviewers.

```
run_command("mkdir -p reviews/phase-6-review")
```

## Step 2: Wave 1 — Code Quality + Design Quality (parallel)

```
adopt_role(role="code-quality-reviewer",
     prompt="Perform intensive per-module code quality review for Phase 6.
Read docs/01_SPEC/metadata/iron-requirements.json, docs/03_uARCH/modules/*.md for context.
Read ALL the expanded `rtl/filelist_top.f` sources files for full code review.
Read reviews/phase-4-rtl/design-review.md for prior findings to track.
Read reviews/phase-5-verify/*.md for verification-discovered issues.
Score each module on 5 dimensions (correctness, synthesizability, style,
maintainability, testability) on 1-10 scale.
Detect anti-patterns: magic numbers, deep nesting, oversized modules, code duplication.
Assess cross-module consistency: naming, FSM style, parameter usage.
Track resolution of Phase 4/5 findings.
Output MUST include 'verdict: PASS' or 'verdict: FAIL' field (required by completion gate).
Save comprehensive review to reviews/phase-6-review/code-review.md.",
     isolated=true)

adopt_role(role="design-quality-reviewer",
     prompt="Perform cross-phase design quality review for Phase 6.
Read ALL design artifacts in order: docs/01_SPEC/metadata/iron-requirements.json -> docs/02_ARCH/agent/architecture.md ->
docs/03_uARCH/modules/*.md -> the expanded `rtl/filelist_top.f` sources.
Read Phase 4/5 review results for context.
Build hierarchical consistency matrix: trace every REQ through Spec->Arch->uArch->RTL.
Document major design decisions with rationale and trade-off assessment.
Assess interface quality (coupling, cohesion) for all module boundaries.
Evaluate scalability/extensibility of the current design.
Inventory design debt (TODOs, workarounds, known limitations).
Classify Phase 5 bugs as design-level vs implementation-level.
Output MUST include 'verdict: PASS' or 'verdict: FAIL' field (required by completion gate).
Save comprehensive review to reviews/phase-6-review/design-review.md.",
     isolated=true)
```

Wait for both to complete. Verify outputs exist.

## Step 3: CC1 — Consistency Check 1

Read both Wave 1 deliverables. Cross-check per CC1 protocol in policy skill:
scoring alignment, terminology, severity, finding cross-references.
Preserve both originals. Record discrepancies, owners and dispositions in CC1.

## Step 4: Wave 2 — Design Note + Improvements (parallel, after CC1)

```
adopt_role(role="design-note-writer",
     prompt="Write comprehensive design note for Phase 6.
Read ALL artifacts: docs/01_SPEC/metadata/iron-requirements.json, architecture.md, docs/03_uARCH/modules/*.md, the expanded `rtl/filelist_top.f` sources.
Read original Phase 6 reviews alongside CC1 dispositions: reviews/phase-6-review/code-review.md,
reviews/phase-6-review/design-review.md.
Read Phase 4/5 reviews for context.
For EVERY module document: WHY (decision rationale, alternatives, trade-offs),
HOW (module connections, data flow, dependencies), WHAT-IF (requirement change impact).
Draw each figure as SVG in ARM Developer's Guide style and insert the PNG. If a diagram-design skill is available, use it. No ASCII art, and no D2 or Mermaid fence in the note. Every register field has access, reset, and a read/write effect. Keep the prose short: heading states the point, first sentence is the conclusion, at most three sentences.
Apply document splitting rules if content exceeds 300 lines.
Save to reviews/phase-6-review/design-note.md (or split files).",
     isolated=true)

adopt_role(role="improvement-analyst",
     prompt="Analyze all review findings and produce prioritized improvement recommendations.
Read original Phase 6 reviews alongside CC1 dispositions: reviews/phase-6-review/code-review.md,
reviews/phase-6-review/design-review.md. Read Phase 4/5 reviews for context.
Collect and deduplicate all findings across reviews.
Categorize, assess Impact×Effort, build 4-quadrant matrix, highlight Quick Wins.
For each: specify WHERE (file:line), WHAT (change), HOW (approach).
Build long-term roadmap (Phase A: immediate, B: next iteration, C: future).
Save to reviews/phase-6-review/improvements.md.",
     isolated=true)
```

Wait for both to complete. Verify outputs exist.

## Step 5: CC2 — Consistency Check 2

Read ALL deliverables. Cross-check per CC2 protocol in policy skill:
narrative coherence, traceability, completeness, terminology, no contradictions,
diagram consistency. Preserve all four sources. Record CC2 separately per runtime/role-contract.md.

## Step 6: Completion Quality Gate

Verify all deliverables exist. Require exactly one explicit `Verdict: PASS` in each original code-review.md and design-review.md before CC1 and CC2 can authorize release.
On FAIL: correct the identified scope and recheck affected artifacts. Do not repeat successful reviews or rerun the entire workflow.
On agent failure: retry once, then escalate to user.

## Required self-review

Follow `runtime/phase-dispatch.md`. Bind one mandatory review for the current inputs and run the applicable verify_gate.py checks before completion.


## Step 8: PDF Generation (optional, on user request)

```
run_command("cd reviews/phase-6-review && make pdf")
```

## Step 9: Final Summary Report

Report: code quality avg score + worst modules, design quality consistency status,
design note page count, improvement quick win count, CC1/CC2 correction count.

<!-- RAT_POLICIES_BEGIN: generated by scripts/sync_agent_policies.py -->
# Phase 6 Design Review Policy


## Execution Rules

- **Phase 5→6 Artifact Gate**: `reviews/phase-5-verify/final-compliance.md` and `traceability-audit.md` must both pass. Check the current P5 review and reconcile each audit row against ACs, points and selected runs.
- Wave 1 agents run in order; CC1 after Wave 1 complete
- Wave 2 agents run in order AFTER CC1; CC2 after Wave 2 complete
- **Document Splitting**: Design notes exceeding line limits are split (see splitting rules)
- **PDF Generation**: `make pdf` in `reviews/phase-6-review/`
- **Quality Gate**: All deliverables must exist AND pass quality checks
  - On FAIL: fix the named inconsistencies once, then report what remains. Do not repeat a wave.
  - On agent failure: retry once, then escalate to user
- State tracking: update `.rat/state/rat-auto-design-state.json` if running within autopilot

## Design Note Requirements

**Mandatory content per module**:
1. **Purpose & Context**: What this module does, and where it sits. One to three sentences.
2. **Decision Rationale (WHY)**: Why this approach. The trade-off. The rejected alternative.
3. **Module Connections (HOW)**: Data flow, control dependencies, shared resources, timing
4. **I/O Table**: Verified against actual RTL ports (port name, width, direction, description)
5. **Internal Structure**: ARM SVG inserted as PNG. Sub-modules, registers, muxes.
6. **Registers**: Name, offset, access, reset, bit-field PNG, and one explained field per field. No register: `_None._`.
7. **Algorithm Description**: Key equations or transforms
8. **FSM**: ARM SVG inserted as PNG for every FSM. No ASCII art.
9. **Timing**: Latency, throughput, and the handshake or pipeline waveform as an ARM SVG inserted as PNG
10. **Edge Cases & Gotchas**: Corner cases, and what goes wrong
11. **What-If Considerations**: What changes if a requirement shifts

**System-level sections**: Architecture overview as an ARM SVG inserted as PNG, data/control flow, clock/reset architecture, mode operations, verification summary

**Prose**: the heading states the point. The first sentence is the conclusion. At most three sentences in a paragraph. One idea per section.

**Figures**: if a diagram-design skill is available, use it to draw the SVG. Otherwise draw the SVG. White background, thin black strokes, left-to-right flow, nested rectangles, signal names on the wires. Insert the PNG and keep the SVG beside it. Convert with `rsvg-convert` or `magick`. Do not paste the SVG. Do not leave a D2 or Mermaid fence.

**Document Splitting Rules**:

| Total Lines | Strategy | File Structure |
|-------------|----------|----------------|
| <= 300 | Single file | `design-note.md` |
| 300 - 800 | 2-3 files | `design-note-overview.md` + `design-note-{topic}.md` + `design-note-appendix.md` |
| > 800 | Per-module files | `design-note-overview.md` + `design-note-{module}.md` per module + `design-note-appendix.md` |

## Consistency Check Protocol

### CC1 — After Wave 1 (Code Review + Design Review)

| Check Item | What to Compare | Fix Action |
|------------|----------------|------------|
| Scoring scale | Both use 1-10 with same anchor points | Normalize to shared scale |
| Severity labels | HIGH/MEDIUM/LOW applied consistently | Re-rate using shared criteria |
| Terminology | Same concepts named identically | Adopt canonical terms |
| Finding overlap | Same issue in both reviews | Add cross-references |
| Module names | Consistent module naming | Standardize to rtl/ directory names |

### CC2 — After Wave 2 (All 4+ Deliverables)

| Check Item | What to Compare | Fix Action |
|------------|----------------|------------|
| Narrative coherence | Story told consistently across docs | Align narrative arc |
| Traceability | Every improvement traces to a finding | Add missing traces |
| Completeness | Design note covers all reviewed modules | Add missing modules |
| Terminology | All docs use same terms | Global terminology pass |
| No contradictions | No conflicting statements | Resolve conflicts |
| Diagram consistency | Each PNG matches the text, and the SVG sits beside it | Replace the mismatched figure |

**CC log format** (separate reconciliation record, preserve all originals):
```markdown
## Consistency Check {N} Log
- Date: YYYY-MM-DD
- Items checked: {count}
- Inconsistencies found: {count}
- Corrections applied: {list}
```

## PDF Generation

**Usage**:
```bash
cd reviews/phase-6-review
make pdf        # Generate design-note.pdf
make clean      # Remove generated files
make check-deps # Verify required tools
```

**Required tools**:

| Tool | Package | Purpose |
|------|---------|---------|
| pandoc | `sudo apt install pandoc` | Markdown to LaTeX |
| xelatex | `sudo apt install texlive-xetex texlive-fonts-recommended` | LaTeX to PDF |
| rsvg-convert or magick | librsvg, or ImageMagick | SVG to the PNG the note already inserts |

**Pipeline**: Discover design-note*.md. Each figure is already a PNG next to its SVG. Combine, then pandoc + xelatex, PDF with TOC.

**Phase 7 Exploration**: For free exploration mode, see `rtl-p7-exploration-policy`.

## Escalation & Stop Conditions

- **Phase 5 not complete**: STOP, report that Phase 5 must pass first
- **Agent fails after 1 retry**: escalate to user with the specific error
- **Wave 1 partial failure**: retry once; if still fails, proceed with available results and note gap
- **Wave 2 partial failure**: retry once; if still fails, report partial results to user
- **CC finds > 10 inconsistencies**: flag as systematic issue, consider re-running the problematic wave
- **Document splitting fails**: fall back to single file, warn user about length

## Final Checklist

- [ ] Phase 5→6 Artifact Gate passed (current final compliance and AC traceability audit both PASS)?
- [ ] reviews/phase-6-review/ directory created?
- [ ] Wave 1 completed:
  - [ ] reviews/phase-6-review/code-review.md exists?
  - [ ] reviews/phase-6-review/design-review.md exists?
- [ ] CC1 completed:
  - [ ] Scoring alignment verified?
  - [ ] Terminology alignment verified?
  - [ ] Severity alignment verified?
  - [ ] CC1 recorded with both immutable review hashes?
- [ ] Wave 2 completed:
  - [ ] reviews/phase-6-review/design-note*.md exists?
  - [ ] reviews/phase-6-review/improvements.md exists?
  - [ ] Design note includes decision rationale (WHY/HOW/WHAT-IF)?
  - [ ] Design note figures are ARM SVG inserted as PNG, and every register field is explained?
  - [ ] Document splitting rules applied if needed?
- [ ] CC2 completed:
  - [ ] Narrative coherence verified?
  - [ ] Traceability verified?
  - [ ] Completeness verified?
  - [ ] CC2 recorded with all original document hashes?
- [ ] All Phase 6 deliverables verified?
- [ ] Summary report generated with key highlights?
<!-- RAT_POLICIES_END -->
