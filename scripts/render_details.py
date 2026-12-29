#!/usr/bin/env python3
"""Publish the generated detail pages before reviewing a phase."""
import argparse
from pathlib import Path
from document_paths import phase_folder
from gates.details import build

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--phase', type=int, choices=range(2, 7), required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        folder = phase_folder(root, args.phase)
        for key, content in build(root, args.phase).items():
            path = folder / key
            if path.resolve() != path or root not in path.parents:
                raise ValueError('unsafe detail path')
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(content.encode('utf8'))
            print(path.relative_to(root))
    except (OSError, KeyError, AttributeError, TypeError, ValueError, RuntimeError) as error:
        parser.exit(1, str(error) + '\n')
