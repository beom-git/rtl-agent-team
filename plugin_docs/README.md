# Codex documentation and archive

Current instructions for the Codex port are maintained here.

- [Quick start](../CODEX_README.md)
- [Project policy and routing](../AGENTS.md)
- [Phase gates and self-review](../runtime/phase-dispatch.md)
- [Role execution](../runtime/model-selection.md)
- [EDA tool setup and private site profiles](eda-setup-guide.md)
- [Contributing and packaging](../CONTRIBUTING.md)
- [Running tests](../tests/README.md) and [model evaluations](../evals/README.md)

Other documents in this directory preserve design history for previous releases.
Treat their platform setup, hooks, and model commands as historical only.

A dated document's status header controls how it should be used:

- `Draft`: exploratory material that is not approved for implementation.
- `Approved`: accepted design with implementation still pending or in progress.
- `Implemented`: shipped design. Its historical body may retain original problem
  statements, commands, and unchecked steps when a historical boundary says so.
- `Historical`: execution record retained for context, not active work.
- `Superseded`: replaced by another named document or live contract.

For a dated plan with a companion `Implemented` specification, treat the plan as
historical unless its header explicitly reopens work (`plugin_docs/plans/` is
gitignored and kept local per checkout). Current runtime behavior is
defined by the repository code, tests, root documentation, and active skill or agent
contracts. Do not execute historical worker instructions without checking those live
sources first.
