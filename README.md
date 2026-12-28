[한국어](README_kr.md)

# RTL Agent Team for OpenAI Codex

Use 91 specialized roles and 56 skills to take a SystemVerilog design from requirements to a reviewed design note. Codex owns the design work and a Python controller checks evidence before advancing P1–P6.

## Start in Linux or WSL

Use Python 3.9+, Bash, Git, Make and a simulator. From the checkout run the following in the same shell.

```bash
project=$(mktemp -d /tmp/rat-project.XXXXXX)
git -C "$project" init -q
python3 scripts/init_project.py --root "$project"
cd "$project"
make sim_example
codex
```

Supply the project specification in `specs/design.md` and invoke `$rat-auto-design specs/design.md`.
[Quick Start](CODEX_README.md) · [EDA setup](plugin_docs/eda-setup-guide.md) · [Contributing](CONTRIBUTING.md) · [Tests](tests/README.md)

[AXI4-Lite example and measured P1–P6 gates](examples/axi4-lite/README.md)
