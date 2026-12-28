"""Canonical phase documentation paths."""
import json
from pathlib import Path

REGISTRY = json.loads((Path(__file__).resolve().parents[1] / 'phase-registry.json').read_text(encoding='utf-8'))
LAYOUT = REGISTRY['documentation']


def phase_folder(root, phase):
    return root / 'docs' / LAYOUT[str(phase)]['directory']


def metadata(root, phase, filename):
    return phase_folder(root, phase) / 'metadata' / filename
