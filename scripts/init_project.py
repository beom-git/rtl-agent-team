"""Initialize a project without overwriting project instructions or modified managed files."""
import argparse
import json
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

from project_layout import LAYOUTS, ProjectLayout
from document_paths import LAYOUT, phase_folder
from package_portable_skills import ROOT, sources
from rtl_change_snapshot import initialize, state_path
from verify_evidence import atomic_json, digest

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


def deploy(root, update, layout):
    manifest = safe(root / '.rat/codex-files.json')
    known = json.loads(manifest.read_text()) if manifest.exists() else {}
    for source in sources():
        relative = source.relative_to(ROOT)
        targets = [Path('.rat/framework') / relative]
        if relative.parts[0] in ('.agents', '.codex'):
            targets.append(relative)
        if layout.sgbuild and relative.parent == Path('skills/rat-init-project/templates/rules'):
            targets.append(Path('.rat/rules') / relative.name)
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


def prepare_sgbuild(root, args, action):
    # Existing components retain ownership of every generated and authored file.
    if action == 'attach':
        if args.kind or args.design_name or args.design_keyword:
            raise ValueError('creation options cannot change an existing sgbuild component')
        return
    if args.update:
        raise ValueError('--update requires an existing sgbuild component')
    home = os.environ.get('SG_PROJECT_HOME')
    if home and Path(home).resolve() not in root.parents:
        raise ValueError(f'new sgbuild component must be below SG_PROJECT_HOME ({home}): {root}')
    command = ['sgbuild', 'create', str(root), '--kind', args.kind or 'block']
    if args.design_name:
        command.extend(['--design-name', args.design_name])
    if args.design_keyword:
        command.extend(['--design-keyword', args.design_keyword])
    print(shlex.join(command), flush=True)
    if not args.dry_run:
        subprocess.run(command, check=True)
        ProjectLayout.detect(root, 'sgbuild')


def prepare_native(root, args):
    if args.kind or args.design_name or args.design_keyword:
        raise ValueError('sgbuild options require --layout sgbuild')
    if not root.exists():
        if args.update or args.layout != 'native':
            raise ValueError('use --layout native to create a new native directory')
        if args.dry_run:
            return
        root.mkdir()
    scripts = ROOT / 'skills/rat-init-project/scripts'
    flags = [flag for flag in ('--update', '--dry-run') if getattr(args, flag[2:].replace('-', '_'))]
    subprocess.run(['bash', scripts / 'install_project_templates.sh', *flags, root], cwd=root, check=True)
    if not args.dry_run:
        for name in ('refc', 'bfm', 'rtl', 'models/cells', 'models/rams', 'sim', 'formal', 'lint', 'syn'):
            safe(root / name).mkdir(parents=True, exist_ok=True)
        subprocess.run(['bash', scripts / 'generate_config.sh', root, root.name], cwd=root, check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--layout', choices=LAYOUTS, help='default: detect existing layout, otherwise native')
    p.add_argument('--kind', choices=('block', 'riscv-cpu'), help='new sgbuild target only')
    p.add_argument('--design-name', help='new sgbuild DUT name')
    p.add_argument('--design-keyword', help='new sgbuild source namespace')
    p.add_argument('--update', action='store_true', help='refresh RAT files only')
    p.add_argument('--dry-run', action='store_true')
    args = p.parse_args()
    root = args.root.resolve()
    if root == ROOT or args.root.is_symlink() or (root.exists() and not root.is_dir()):
        p.error('supply an RTL project directory distinct from the framework')
    layout = ProjectLayout.detect(root, args.layout, creating=True)
    state_path(root)
    if layout.sgbuild:
        action = 'attach' if (root / '.sgbuild').is_dir() else 'create'
        print(f'layout=sgbuild action={action} root={root}', flush=True)
        prepare_sgbuild(root, args, action)
        # sgbuild may supply its own instructions during creation.
        path, data = guidance(root)
    else:
        action = 'install' if root.is_dir() else 'create'
        print(f'layout=native action={action} root={root}', flush=True)
        path, data = guidance(root)
        prepare_native(root, args)
    if args.dry_run:
        print('Preview only: project instructions, Codex skills, roles, framework and configuration')
        return

    config = safe(root / 'rat_config.json')
    settings = json.loads(config.read_text()) if config.exists() else {}
    if 'project_layout' not in settings:
        settings['project_layout'] = layout.name
        atomic_json(config, settings)
    for name in ('specs', 'specs/original', 'docs', 'docs/decisions', 'reviews',
                 '.rat/state', '.rat/scratch'):
        safe(root / name).mkdir(parents=True, exist_ok=True)
    for phase, row in LAYOUT.items():
        folder = safe(phase_folder(root, phase))
        for name in row['folders']:
            safe(folder / name).mkdir(parents=True, exist_ok=True)
    deploy(root, args.update, layout)
    install_bytes(path, data)
    initialize(root)
    print('Codex project ready:', root)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(2)
