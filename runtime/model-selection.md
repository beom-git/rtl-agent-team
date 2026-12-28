# Codex role execution

Use the current Codex model and session effort for all roles, including self-review.
In sequential mode load agents/<role>.md from RAT_ROOT and perform that task.
The role diagrams and pseudocode use adopt_role, use_skill, read_file, find_files and
run_command to mean following role instructions, reading a skill, reading files,
searching paths and running a terminal command. They require no Python import.
Pass the actual project root and RAT_ROOT to explicitly authorized workers.
Keep their worktrees and RAT_EXPERIMENT_ID values separate. The owning session
collects reports, reruns integration checks and advances the pipeline.
