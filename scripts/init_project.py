"""Initialize a project without overwriting project instructions or modified managed files."""
import argparse
from pathlib import Path
import os
import subprocess
import tempfile

from document_paths import LAYOUT, phase_folder
from package_portable_skills import ROOT, sources
from rtl_change_snapshot import initialize, state_path
from verify_evidence import atomic_json, digest
import json

START = '<!-- RAT-CODEX:BEGIN -->'
END = '<!-- RAT-CODEX:END -->'


def safe(path):
    if path.resolve() != path or path.is_symlink():
        raise ValueError('unsafe destination: ' + str(path))
    return path


def install_bytes(path, data):
    safe(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(data)
    tmp = Path(temp.name)
    try:
        tmp.chmod(path.stat().st_mode if path.exists() else (0o755 if path.suffix == '.sh' else 0o644))
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def guidance(root):
    path = safe(root / 'AGENTS.md')
    text = path.read_bytes().decode('utf-8') if path.exists() else ''
    block = START + '\n' + (ROOT / 'AGENTS.md').read_text(encoding='utf-8').strip() + '\n' + END
    if START not in text and END not in text:
        text = text + ('\n\n' if text else '') + block + '\n'
    elif text.count(START) == text.count(END) == 1 and text.index(START) < text.index(END):
        text = text.split(START)[0] + block + text.split(END)[1]
    else:
        raise ValueError('unbalanced RAT markers in AGENTS.md')
    return path, text.encode('utf-8')


def deploy(root, update):
    manifest = safe(root / '.rat/codex-files.json')
    known = json.loads(manifest.read_text()) if manifest.exists() else {}
    for source in sources():
        relative = source.relative_to(ROOT)
        targets = [Path('.rat/framework') / relative]
        if relative.parts[0] in ('.agents', '.codex'):
            targets.append(relative)
        for item in targets:
            path = safe(root / item)
            if path == source:
                continue
            key = item.as_posix()
            if path.exists():
                current = digest(path)
                if current == digest(source):
                    known[key] = current
                    continue
                if not update or known.get(key) != current:
                    pending = root / '.rat/template-updates' / item
                    install_bytes(pending, source.read_bytes())
                    print('Preserved local copy, proposed replacement:', pending)
                    continue
            install_bytes(path, source.read_bytes())
            known[key] = digest(path)
    atomic_json(manifest, known)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--update', action='store_true')
    p.add_argument('--dry-run', action='store_true')
    args = p.parse_args()
    root = args.root.resolve()
    if root == ROOT or not root.is_dir():
        p.error('supply an existing RTL project distinct from the framework')
    state_path(root)
    path, data = guidance(root)
    scripts = ROOT / 'skills/rat-init-project/scripts'
    flags = [flag for flag in ('--update', '--dry-run') if getattr(args, flag[2:].replace('-', '_'))]
    subprocess.run(['bash', scripts / 'install_project_templates.sh', *flags, root], cwd=root, check=True)
    if args.dry_run:
        print('Preview only: project instructions, Codex skills, roles, framework and configuration')
        return
    for name in ('specs', 'specs/original', 'refc', 'bfm', 'rtl', 'models/cells', 'models/rams', 'sim', 'formal', 'lint', 'syn',
                 'docs', 'docs/decisions', 'reviews',
                 '.rat/state', '.rat/scratch'):
        safe(root / name).mkdir(parents=True, exist_ok=True)
    for phase, row in LAYOUT.items():
        folder = safe(phase_folder(root, phase))
        for name in row['folders']:
            safe(folder / name).mkdir(parents=True, exist_ok=True)
    subprocess.run(['bash', scripts / 'generate_config.sh', root, root.name], cwd=root, check=True)
    deploy(root, args.update)
    install_bytes(path, data)
    initialize(root)
    print('Codex project ready:', root)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc))
