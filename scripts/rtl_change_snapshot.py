#!/usr/bin/env python3
"""Measure changes to project HDL between CLI checkpoints."""

import argparse
import hashlib
import json
import os
from pathlib import Path

from project_layout import ProjectLayout

from verify_evidence import atomic_json, source_digest


EXTENSIONS = {".sv", ".svh", ".v", ".vh"}
# formal/ holds properties checked by the formal flow; pnr/ holds generated netlists;
# experiment/ holds fetched or generated run results.
OUTPUT_ROOTS = {"syn", "lint", "reviews", "docs", "formal", "pnr", "experiment"}
IGNORED_DIRS = {".git", ".rat", ".rtl-agent-team", ".codex", ".agents", ".worktrees",
                ".venv", "node_modules", "obj_dir", "sim_build"}


def is_source(relative):
    return (relative.suffix in EXTENSIONS
            and relative.parts[0] not in OUTPUT_ROOTS
            and not IGNORED_DIRS.intersection(relative.parts)
            and relative.parts[:2] != ("sim", "build")
            and not any(char in str(relative) for char in "\r\n"))


def source_tree(root):
    layout = ProjectLayout.detect(root)
    for folder, dirs, files in os.walk(root):
        directory = Path(folder)
        relative = directory.relative_to(root)
        prune = IGNORED_DIRS | (OUTPUT_ROOTS if directory == root else set())
        if layout.sgbuild and directory == root:
            dirs[:] = [name for name in dirs if name in (layout.rtl.name, layout.sim.name)]
            continue
        if layout.sgbuild and relative == layout.sim:
            prune = prune | {"10.run"}
        if relative.parts == ("sim",):
            prune = prune | {"build"}
        dirs[:] = [name for name in dirs if name not in prune]
        for name in files:
            path = directory / name
            if is_source(path.relative_to(root)):
                yield path


def snapshot(root):
    return {str(p.relative_to(root)): source_digest(p)
            for p in source_tree(root) if p.is_file() and not p.is_symlink()}


def state_path(root):
    state = root / ".rat/state"
    if state.resolve() != state or (state / "hdl-baseline.json").is_symlink():
        raise ValueError("unsafe project state path")
    return state / "hdl-baseline.json"


def initialize(root):
    path = state_path(root)
    if not path.exists():
        atomic_json(path, snapshot(root))
    return json.loads(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    args = parser.parse_args()
    if not args.root.is_dir():
        parser.error("project root must exist")
    print(json.dumps({"baseline_files": len(initialize(args.root.resolve()))}))
