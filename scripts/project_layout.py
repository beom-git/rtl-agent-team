"""Select the project layout once, before installing anything in a workspace."""
import json
from pathlib import Path

LAYOUTS = ('native', 'sgbuild')
SG_FILES = ('.sgbuild/design.cfg', '20.sim/10.run/Makefile', '20.sim/10.run/test.cfg')
SG_MODELS = Path('20.sim/03.simModels')
SG_UVM = Path('20.sim/04.uvmComponent')
SG_VECTORS = Path('20.sim/05.uvmTestVector')
SG_RUN = Path('20.sim/10.run')


class ProjectLayout:
    def __init__(self, name):
        if name not in LAYOUTS:
            raise ValueError(f'unknown project_layout: {name!r}')
        self.name = name
        self.sgbuild = name == 'sgbuild'
        self.rtl = Path('01.rtl' if self.sgbuild else 'rtl')
        self.sim = Path('20.sim' if self.sgbuild else 'sim')
        self.refc = SG_MODELS if self.sgbuild else Path('refc')
        self.bfm = SG_MODELS / 'bfm' if self.sgbuild else Path('bfm')
        self.plan = (SG_RUN / 'plan' if self.sgbuild else self.sim) / 'verification-points.json'

    @classmethod
    def detect(cls, root, requested=None, *, creating=False):
        """Reject mismatches instead of falling through to the native installer."""
        if creating:
            for parent in root.parents:
                if (parent / '.sgbuild/design.cfg').is_file():
                    raise ValueError(f'use the sgbuild component root: {parent}')
        config = root / 'rat_config.json'
        if config.is_symlink():
            raise ValueError('unsafe rat_config.json')
        data = json.loads(config.read_text(encoding='utf-8')) if config.exists() else {}
        if not isinstance(data, dict):
            raise ValueError('expected a JSON object in rat_config.json')
        saved = data.get('project_layout')
        if 'project_layout' in data and saved not in LAYOUTS:
            raise ValueError(f'unknown project_layout: {saved!r}')
        if requested and saved and saved != requested:
            raise ValueError(f'layout conflict: requested {requested}, configured {saved}')
        marker = root / '.sgbuild'
        marked = marker.exists() or marker.is_symlink()
        layout = cls(requested or saved or ('sgbuild' if marked else 'native'))
        if marked:
            if not layout.sgbuild:
                raise ValueError('layout conflict: .sgbuild component cannot use native templates')
            for name in (*SG_FILES, '01.rtl'):
                path = root / name
                if path.resolve() != path or not (path.is_dir() if name == '01.rtl' else path.is_file()):
                    raise ValueError(f'incomplete or unsafe sgbuild component: {path}')
        elif layout.sgbuild:
            if not (creating and requested == 'sgbuild' and
                    (not root.exists() or (root.is_dir() and not any(root.iterdir())))):
                raise ValueError('sgbuild requires an existing component or an empty creation target')
        elif (root / '01.rtl').exists() and (root / '20.sim').exists():
            raise ValueError('ambiguous numbered layout: check .sgbuild/design.cfg before setup')
        return layout

    def module_source(self, root, row):
        """Use the selected implementation for a component with multiple RTL variants."""
        name = row['name']
        if not self.sgbuild:
            return self.rtl / row['group'] / (name + '.sv')
        if 'source' in row:
            path = Path(row['source'])
        else:
            matches = list((root / self.rtl).rglob(name + '.sv'))
            if len(matches) != 1:
                raise ValueError(f'{name}: specify the selected 01.rtl source in module-plan.json')
            path = matches[0].relative_to(root)
        if (not path.is_relative_to(self.rtl) or '..' in path.parts
                or path.suffix not in ('.sv', '.v') or (root / path).resolve() != root / path
                or not (root / path).is_file()):
            raise ValueError(f'{name}: invalid component RTL source: {path}')
        return path

    def is_timing_source(self, path):
        if path.is_absolute() or '..' in path.parts:
            return False
        if not self.sgbuild:
            return path.is_relative_to(self.bfm)
        if path.is_relative_to(self.bfm):
            return 'build' not in path.parts and path.suffix in ('.cpp', '.cc', '.hpp', '.h')
        return (path.parent == SG_UVM / 'scoreboard'
                and path.name.endswith(('_block_model.svh', '_block_model.sv')))

    def matches(self, root, pattern):
        """Translate registry entries without accepting unrelated models or generated files."""
        if not self.sgbuild:
            yield from root.glob(pattern)
            return
        if pattern in ('refc', 'refc/*', 'refc/**/*.c', 'refc/**/*'):
            suffixes = ('.c', '.h') if pattern == 'refc/**/*' else ('.c',)
            for path in (root / self.refc).rglob('*'):
                relative = path.relative_to(root)
                if (path.suffix in suffixes
                        and not relative.is_relative_to(self.bfm) and 'build' not in relative.parts
                        and path.resolve() == path and path.is_file()):
                    yield path
            return
        if pattern in ('bfm', 'bfm/*', 'bfm/**/*'):
            for base in (self.bfm, SG_UVM / 'scoreboard'):
                for path in (root / base).rglob('*'):
                    relative = path.relative_to(root)
                    if ('build' not in relative.parts and self.is_timing_source(relative)
                            and path.resolve() == path and path.is_file()):
                        yield path
            return
        if pattern == 'rtl':
            yield from (root / self.rtl).rglob('*.sv')
            yield from (root / self.rtl).rglob('*.v')
            return
        elif pattern.startswith('rtl/'):
            pattern = '01.rtl/' + pattern[4:]
        elif pattern == 'sim/**/*_unit_results.json':
            for path in (root / SG_RUN / 'run').rglob('*_unit_results.json'):
                if path.is_file() and path.resolve() == path:
                    yield path
            return
        yield from root.glob(pattern)

    def grant_area(self, task, authority, path):
        """Map individual component files to their role, never grant all of 20.sim."""
        area = path.parts[0]
        if not self.sgbuild:
            return area
        if area in ('rtl', 'models', 'refc', 'bfm', 'sim', '.sgbuild'):
            raise ValueError(f'not an sgbuild deliverable: {path}')
        if area == '01.rtl':
            return 'rtl'
        if area != '20.sim':
            return area
        if path.is_relative_to(self.bfm):
            if not self.is_timing_source(path):
                raise ValueError(f'assign BFM source files individually: {path}')
            return 'bfm'
        if path.is_relative_to(self.refc) or path.is_relative_to(SG_VECTORS):
            if path.suffix in ('.c', '.h'):
                return 'refc'
            if not path.suffix:
                raise ValueError(f'assign model and vector files individually: {path}')
        if path.is_relative_to(SG_RUN):
            if path == self.plan and task in ('testbench', 'verification'):
                return 'sim'
            if authority == 'E' and path.parts[2:3] in (('compile',), ('run',), ('coverage',)):
                return 'results'
            raise ValueError(f'protected simulation caller or output: {path}')
        if authority != 'W' or task not in ('testbench', 'verification', 'sva', 'protocol_assertions'):
            raise ValueError(f'{task} cannot modify {path}')
        if path.parts[1:2] == ('07.assertion',):
            if task in ('sva', 'protocol_assertions'):
                return 'sim'
        elif (task in ('testbench', 'verification') and len(path.parts) >= 2
              and path.parts[1] in ('01.filelist', '02.tb', '03.simModels', '04.uvmComponent', '05.uvmTestVector')):
            return 'sim'
        raise ValueError(f'outside {task} deliverables: {path}')
