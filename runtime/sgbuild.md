# Working in an sgbuild component

Use the component root for all project-relative paths. Confirm the design and
implementation in `.sgbuild/design.cfg`, then inspect the selected RTL and TB
filelists, active/passive agents, simulator and test ID before assigning work.
Use the existing Make caller. Do not install a second testbench or a native
starter. The following paths take precedence over native examples in skills
and role prompts. Preserve each role's authority and required evidence.

| Responsibility | Location and owner |
| --- | --- |
| Design RTL | RTL author, `01.rtl/`, including authored wrappers, IP sources and `filelist/` |
| C oracle | Reference developer, assigned C sources and headers in `20.sim/03.simModels/` |
| C vector generator | Reference developer, assigned C files under `20.sim/05.uvmTestVector/` |
| SystemC timing model | BFM developer, `20.sim/03.simModels/bfm/` when requested |
| SV device or bus behavior | Testbench developer, existing HDL model or driver in `20.sim/03.simModels/` or `20.sim/04.uvmComponent/agent/` |
| Predictions and observations | Verification owner, existing `20.sim/04.uvmComponent/scoreboard/`, agent monitors and test vectors |
| Plan | `20.sim/10.run/plan/verification-points.json` for RAT. Preserve the existing DV plan and its format. |
| Execution | Existing `20.sim/10.run/Makefile` and `test.cfg`. Keep compile, run and coverage outputs under the caller's control. |

Reuse shared libraries and VIP through the selected filelists. Keep the device
model, passive observer, expected transaction and actual DUT observation
distinct. Model sources are optional until the task calls for them. A UVM
driver belongs to the testbench role. It does not satisfy a timed model check.
A scoreboard's `*_block_model.svh` or `*_block_model.sv` can supply the P3
model only with an independent timing oracle, matching results, a detected
perturbation and current source hashes. A functional vector comparison alone
does not close timing. Keep missing evidence open.

For a requested simulation use the component's documented caller with an actual
test ID, simulator, mode, implementation and seed. Keep project-specific flags
local to that caller. Report command, seed, attempted comparisons, DUT
observations, mismatches and UVM errors. Use existing result files if enabled.
Do not infer a gate pass from a test catalog status or a process exit code.
Native generic hierarchy and release checks still require their declared inputs.
Do not create substitute files to bypass them.

For P4 port checks and logic pages, identify an ambiguous module with the
project-relative `source` field in its `module-plan.json` entry. Check the
selected filelist before choosing an implementation. A unique `01.rtl/**/<name>.sv`
can be found by name. Use `20.sim/10.run/run/**/*_unit_results.json` for RAT
unit reports if the caller produces them. Missing reports remain open.
