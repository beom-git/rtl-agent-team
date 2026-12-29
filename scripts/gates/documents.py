"""Check evidence locations and coverage. Engineering sufficiency requires review."""
import json
from pathlib import Path
import re
from urllib.parse import unquote

from document_paths import LAYOUT, metadata, phase_folder
from gates.verdicts import evidence_lines
from run_synthesis import validate as validate_synthesis


def text(root, path):
    if path.resolve() != path or root not in path.parents or not path.is_file():
        raise ValueError(f'missing or unsafe document: {path}')
    return path.read_text(encoding='utf8')


def record(root, phase, filename):
    return json.loads(text(root, metadata(root, phase, filename)))


def active(root, phase):
    folder = phase_folder(root, phase)
    kind = LAYOUT[str(phase)]['directory'].split('_', 1)[1]
    config = root / 'rat_config.json'
    selection = (json.loads(text(root, config)).get('active_documents', {}).get(str(phase))
                 if config.is_file() else None)
    paths = [p for p in folder.glob('*.md')
             if re.fullmatch(r'.+_' + kind + r'_v\d+(?:\.\d+)*\.md', p.name)
             and (selection is None or p.name == selection)]
    if len(paths) != 1:
        raise ValueError(f'select one active {kind} document, found {len(paths)}')
    return paths[0]


def inspect_markdown(root, path):
    body = text(root, path)
    prose = re.sub(r'(?ms)<!--.*?-->|^#{1,6} .*?$', '', body)
    if not re.search(r'\w', prose) or re.fullmatch(
            r'(?i)(?:design|summary|todo|tbd|placeholder|n/a)[.! ]*', prose.strip()):
        raise ValueError(f'empty or placeholder document: {path.name}')
    for raw in re.findall(r'\]\(([^)\s]+)\)', body):
        if raw.startswith(('#', 'https://', 'http://')):
            continue
        relative = Path(unquote(raw.split('#')[0]))
        target = (path.parent / relative).resolve()
        if relative.is_absolute() or root not in target.parents or not target.is_file() or not target.stat().st_size:
            raise ValueError(f'{path.name}: missing or unsafe link {raw}')
    return body


def requirements(root, phase):
    rows = record(root, phase, 'iron-requirements.json')
    if isinstance(rows, dict):
        rows = rows.get('requirements', rows.get('iron_requirements'))
    if not isinstance(rows, list) or not rows or len({r['id'] for r in rows}) != len(rows):
        raise ValueError('expected nonempty requirements with unique IDs')
    return rows


def check_observations(body, ids, contracts=None):
    """Require a local condition and observable outcome for structured requirements."""
    prose = '\n'.join(line for line in evidence_lines(body) if not line.lstrip().startswith('#'))
    paragraphs = re.split(r'\n\s*\n|(?m:^[ \t]*(?=\|))', prose)
    pending = re.compile(r'(?i)\b(?:TODO|TBD|TBA|to be written|(?:details )?to follow|'
                         r'pending|placeholder|draft|n/a)\b|추후\s*작성(?:\s*예정)?|미작성')

    def content(text):
        text = re.sub(r'\b(?:REQ|AC)-[\w.-]+', '', text)
        return re.search(r'[^\W_]', pending.sub('', text))

    for key in sorted(ids):
        pattern = r'(?<![\w-])' + re.escape(key) + r'(?![\w-])'
        acs = [r for r in (contracts or {}).get(key, {}).get('acceptance_criteria', [])
               if isinstance(r, dict) and r.get('verifiable') is not False and r.get('ac_id')]
        for para in paragraphs:
            if not re.search(pattern, para):
                continue
            text = re.sub(pattern, '', para)
            if para.lstrip().startswith('|'):
                fields = text.strip()[1:].removesuffix('|').split('|')
                if not content(fields[0]):
                    fields = fields[1:]
            else:
                fields = re.split(r'(?:[,，;。]|->|→|=>|\bthen\b|[.]\s+)', text.strip(' .:*-'), maxsplit=1, flags=re.I)
            if not acs and any(content(field) for field in fields):
                break
            # A translated table may use different wording than the phase metadata.
            if len(fields) >= 2 and all(content(field) for field in fields[:2]):
                break
            if acs and content(para) and all(
                    re.search(r'(?<![\w-])' + re.escape(ac['ac_id']) + r'(?![\w-])', para) for ac in acs):
                break
        else:
            raise ValueError(f'{key}: missing observation or explanation of trigger and outcome')


def diagram(body):
    body = re.sub(r'<!--.*?-->', '', body, flags=re.S)
    if re.search(r'!\[[^]]*\]\((?!https?://|#)[^)\s]+\.(?:png|svg|jpe?g|webp)\)', body, re.I):
        return True
    for graph in re.findall(r'(?ms)^```(?:mermaid|d2)[ \t]*\n(.*?)^```[ \t]*$', body):
        lines = [line for line in graph.splitlines() if not line.lstrip().startswith(('%%', '#'))]
        if any(re.search(r'\S.*(?:->|=>|---|--o|--x|~{3}|<-).*\S', line) for line in lines):
            return True
    return False


def check_modules(root, phase):
    modules = record(root, 3, 'module-plan.json')['modules']
    if phase == 3:
        contracts = {r['id']: r for r in requirements(root, 3)}
        expected = set(contracts)
        covered = set()
        for row in modules:
            filename = row['name'] + '.md'
            if Path(filename).name != filename:
                raise ValueError('invalid module filename')
            body = inspect_markdown(root, phase_folder(root, 3) / 'modules' / filename)
            ids = set(row['requirements'])
            if not ids or not ids <= expected:
                raise ValueError(f'{filename}: missing or unknown requirement reference')
            check_observations(body, ids, contracts)
            covered.update(ids)
        if covered != expected:
            raise ValueError('unassigned module requirements: ' + str(sorted(expected - covered)))
    else:
        validate_synthesis(root, record(root, 4, 'synthesis.json'))


def check_tracker(root):
    reqs = requirements(root, 3)
    expected = {}
    for req in reqs:
        for ac in req['acceptance_criteria']:
            if not isinstance(ac, dict) or ac.get('verifiable') is False:
                continue
            key = ac['ac_id']
            if not key.strip() or key in expected:
                raise ValueError('blank or duplicate AC ID')
            expected[key] = req['id']
    if not expected:
        return set()
    tracker = record(root, 5, 'verification-tracker.json')
    if not isinstance(tracker, list):
        raise ValueError('expected a list of verification features')
    covered = set()
    for row in tracker:
        if not isinstance(row['ac_ids'], list) or not isinstance(row['req_ids'], list):
            raise ValueError('expected lists of AC and requirement IDs')
        for key in row['ac_ids']:
            if key in expected:
                if row['status'] != 'PASS' or expected[key] not in row['req_ids']:
                    raise ValueError(f'{key}: unresolved or wrong requirement')
                covered.add(key)
    if covered != set(expected):
        raise ValueError('untracked criteria: ' + str(sorted(set(expected) - covered)))
    return covered


def document_check(root, phase):
    check = {'check': 'active document and evidence', 'passed': False}
    try:
        main = inspect_markdown(root, active(root, phase))
        if phase == 1:
            contracts = {r['id']: r for r in requirements(root, 1)}
            check_observations(main, contracts, contracts)
        if phase == 2:
            arch = inspect_markdown(root, phase_folder(root, 2) / 'agent/architecture.md')
            if not (diagram(main) or diagram(arch)):
                raise ValueError('include an architecture diagram or linked image')
        if phase in (3, 4):
            check_modules(root, phase)
        check['passed'] = True
    except (OSError, ValueError, TypeError, AttributeError, KeyError, RuntimeError) as exc:
        check['reason'] = str(exc)
    return check
