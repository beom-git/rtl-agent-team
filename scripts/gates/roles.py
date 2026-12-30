"""Machine-readable assignments embedded in the role contracts."""
from functools import lru_cache
from pathlib import Path
import re

from project_layout import ProjectLayout

AGENTS = Path(__file__).resolve().parents[2] / 'agents'


@lru_cache(maxsize=128)
def contract(agent):
    if not isinstance(agent, str) or not re.fullmatch('[a-z0-9-]+', agent):
        raise ValueError('invalid agent ID')
    path = AGENTS / (agent + '.md')
    if not path.is_file():
        raise ValueError('unknown agent: ' + agent)
    section = path.read_text(encoding='utf8').partition('## Role contract\n')[2].strip().split('\n\n')[0]
    result = {}
    for field, value in re.findall(r'^- (\w+): (.+)$', section, re.M):
        if field in result:
            raise ValueError('duplicate role field: ' + field)
        result[field] = value
    if result.get('Authority') not in ('C', 'W', 'P', 'E', 'R'):
        raise ValueError('invalid authority')
    return result


def recipients(agent):
    return contract(agent)['Handoff'].removesuffix('.').split(', ')


def authorize(agent, task, action=None):
    role = contract(agent)
    authority = role['Authority']
    if task not in role['Tasks'].split():
        raise ValueError(f'{agent} cannot perform {task}')
    if action == 'RETEST' and authority != 'E':
        raise ValueError('RETEST requires execution authority')
    if action == 'HOLD' and (authority not in ('P', 'W', 'C') or task == 'coordinate'):
        raise ValueError('HOLD requires a deliverable owner')
    return authority


def requirements(agent):
    role = contract(agent)
    conditional = {}
    for pair in role.get('Conditional', '').split():
        condition, key = pair.split('=')
        conditional.setdefault(condition, []).append(key)
    return role['Required'].split(), conditional, role.get('Optional', '').split()


def check_grant(task, authority, name, root=None):
    """Restrict protected trees even when the caller supplies an excessive grant."""
    path = Path(name)
    if (not path.parts or path.is_absolute() or '..' in path.parts or '\\' in name
            or path.parts[0] in ('.git', '.rat') or authority == 'R'):
        raise ValueError('unsafe grant: ' + name)
    layout = ProjectLayout.detect(root) if root is not None else ProjectLayout('native')
    area = layout.grant_area(task, authority, path)
    protected = {'rtl': {'rtl'}, 'models': {'rtl'}, 'refc': {'refc'}, 'bfm': {'bfm'},
                 'specs': set()}
    if area in protected and task not in protected[area]:
        raise ValueError(f'{task} cannot modify {area}')
    areas = {'rtl': ('rtl', 'models'), 'refc': ('refc',), 'bfm': ('bfm',),
             'spec': ('docs', 'reviews'), 'testbench': ('sim',),
             'verification': ('sim', 'reviews', 'results'), 'sva': ('formal', 'sim'),
             'protocol_assertions': ('formal', 'sim')}
    if task in areas and area not in areas[task]:
        raise ValueError(f'{name} outside {task} deliverables')
    exclusive = {'.upf': 'power_intent', '.sdc': 'constraints', '.xdc': 'constraints'}
    if path.suffix.lower() in exclusive and task != exclusive[path.suffix.lower()]:
        raise ValueError('wrong owner for intent or constraints')
    if authority == 'P' and area not in ('docs', 'reviews', 'sim'):
        raise ValueError('document grant outside documentation, reviews or test plan')
    if authority == 'E':
        output = area in ('results', 'build', 'logs', 'reports', 'reviews') or any(
            part in ('build', 'logs', 'results', 'reports') for part in path.parts[1:])
        if (not output or area == 'docs'
                or path.suffix.lower() in ('.sv', '.svh', '.v', '.f', '.sdc', '.upf', '.py')):
            raise ValueError('execution grant must be isolated from sources')
    if path.suffix.lower() in ('.sv', '.svh', '.v', '.vh') and task not in (
            'rtl', 'testbench', 'verification', 'sva', 'protocol_assertions'):
        raise ValueError('HDL modification requires an assigned implementation task')
