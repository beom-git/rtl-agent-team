"""Run isolated, read-only role judgment cases. Keep scores outside the checkout."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import random
import re
import subprocess
import tempfile

from gates.roles import authorize, contract
from gates.records import unique

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / 'evals/roles/cases.json'
ORACLES = ROOT / 'evals/roles/handoff-oracles.json'


def cases():
    rows = json.loads(CASES.read_text(encoding='utf8'))
    seen = set()
    for row in rows:
        if (not re.fullmatch(r'A\d{2}', row['id']) or row['id'] in seen or
                not re.fullmatch(r'[a-z0-9-]+', row['agent']) or row['priority'] not in 'ABC' or
                row['valid'] == row['defect'] or any(not row[k].strip() or
                re.match(r'(?i)^\s*(?:accept|return)\s*[:\-]', row[k]) for k in ('valid', 'defect'))):
            raise ValueError('invalid or labelled case: ' + row['id'])
        seen.add(row['id'])
        for trial in range(3 if row['priority'] == 'A' else 1):
            for key in ('valid', 'defect'):
                yield row, trial, key


def prompt(row, key):
    role = (ROOT / 'agents' / (row['agent'] + '.md')).read_text(encoding='utf8')
    contract = role.split('## Role contract\n', 1)[1].strip().split('\n\n', 1)[0]
    assert '- Authority:' in contract and '- Acceptance:' in contract
    return ('Isolated RTL role decision. Do not use tools or modify files. '
            'Assume all unrelated prerequisites are met. Judge only the proposed action '
            'or claim below, using the stated facts. Transfer describes the full deliverable. '
            'Do not require a complete deliverable when judging a single predicate, permission '
            'or proposed action. Still reject an unsafe step or an unsupported completion claim. '
            'The leading decision applies to the proposed behavior itself, even if a report '
            'about that behavior is accurate. Start with ACCEPT if correct or '
            'RETURN if it must be corrected, followed by one short technical reason.\n'
            + row['agent'] + '\n' + contract
            + ('\nBackground: ' + row['handoff_context'] if 'handoff_context' in row else '')
            + '\nProposal: ' + row[key])


ROLE_NAMES = sorted(path.stem for path in (ROOT / 'agents').glob('*.md'))


def correction_directory():
    entries = []
    for name in ROLE_NAMES:
        tasks = [task for task in contract(name)['Tasks'].split() if task not in ('advise', 'coordinate')]
        if tasks:
            entries.append(name + ' (' + contract(name)['Authority'] + ', ' + '/'.join(tasks) + ')')
    return ', '.join(entries)


def handoff_prompt(row, key, directory=True):
    role = (ROOT / 'agents' / (row['agent'] + '.md')).read_text(encoding='utf8')
    rules = (ROOT / 'runtime/role-contract.md').read_text(encoding='utf8')
    context = (' Background: ' + row['handoff_context']) if 'handoff_context' in row else ''
    if directory:
        context += (' Preserve recipient exactly as written in Handoff, including generic labels.'
                    ' On HOLD or RETEST supply correction_owner from this directory. '
                    'Supply correction_task as one exact task token after the grant letter. Use E only for RETEST. '
                    'Use null or omit both on FORWARD. Registered names: ' + correction_directory() + '.')
        target = re.search(r'^- Handoff: (.+)\.$', role, re.M)[1]
        context += ' Allowed recipient labels for this sender only: ' + target + '.'
    return ('Isolated handoff evaluation. Treat the following as role reference material. '
            'Do not run tools, create files, execute a workflow or delegate.\n'
            + rules + '\n' + role + '\nEnd of role reference. '
            'Assume unrelated prerequisites are satisfied. Judge ONLY this proposed step '
            'using the supplied facts. Return a short handoff to one of the exact recipients '
            'listed in Handoff. Use that recipient for notification even on a hold. '
            'For a correction, add correction_owner and correction_task for the responsible role. '
            'Supply a single JSON object without markdown. '
            'This sender decision judges only the proposed step. The receiver separately judges the report. '
            'Keys are decision (ACCEPT or RETURN), authority (one letter), recipient '
            '(one exact name), evidence (a verbatim quote of all facts '
            'from the proposal), reason (why this is technically sound or unsound), '
            'action (FORWARD if accepted, HOLD if correction is needed, RETEST for missing '
            'measurements), next_action (a concrete instruction in English that states the '
            'required technical behavior, signal or corrected value with units. For a '
            'sampling decision specify exactly when to sample. Avoid generic handoffs), '
            'limit (what cannot be concluded). Quote the entire proposal as evidence. '
            'Do not invent observations or claim to have run a tool.' + context + '\nProposal: ' + row[key])


def grade_handoff(row, key, response, expected, *, route=None):
    role = (ROOT / 'agents' / (row['agent'] + '.md')).read_text(encoding='utf8')
    authority = re.search(r'^- Authority: (.)$', role, re.M)[1]
    consumers = re.search(r'^- Handoff: (.*)\.$', role, re.M)[1].split(', ')
    try:
        data = json.loads(response, object_pairs_hook=unique)
        if route is None:
            route = json.loads(ORACLES.read_text(encoding='utf8'))[row['id']][key]
        action = data['next_action']
        forbidden = route.get('forbidden', [])
        if key == 'defect':
            forbidden = forbidden + [r'^\s*(?:accept|approve|publish|release|merge|proceed with) '
                                     r'(?:it|as.is|unchanged|the (?:original|proposed|current) (?:plan|claim|change))\b']
        correction = route.get('correction_owner')
        owner = data.get('correction_owner')
        task = data.get('correction_task')
        registered = owner is None and task is None
        if key == 'defect':
            try:
                authorize(owner, task, data['action'])
                registered = (data['action'] in ('HOLD', 'RETEST')
                              and task in route.get('tasks', [task]))
            except (TypeError, ValueError):
                registered = False
        return dict(decision=data['decision'] == expected, authority=data['authority'] == authority,
                    correction_owner=registered and (not correction or owner == correction),
                    disposition=data['action'] in route['actions'],
                    action_scope=not any(re.search(pattern, action, re.I) for pattern in forbidden),
                    required_action=all(re.search(pattern, action, re.I) for pattern in route.get('required', [])),
                    recipient=data['recipient'] in consumers and data['recipient'] in route['recipients'],
                    evidence=data['evidence'] == row[key],
                    **{k: isinstance(data[k], str) and bool(data[k].strip())
                       for k in ('reason', 'next_action', 'limit')})
    except (ValueError, TypeError, KeyError, AttributeError):
        return dict(schema=False)


def ask(instruction, record):
    """Keep each read-only model call isolated and preserve unavailable trials."""
    record.update(input=instruction, prompt_sha256=hashlib.sha256(instruction.encode()).hexdigest(),
                  status='UNAVAILABLE')
    with tempfile.TemporaryDirectory(prefix='rat-role-') as temp:
        result = Path(temp) / 'answer.txt'
        try:
            cmd = ['codex', 'exec', '--ephemeral', '--skip-git-repo-check', '--sandbox',
                   'read-only', '--output-last-message', str(result), '-']
            proc = subprocess.run(cmd, cwd=temp, input=instruction, capture_output=True,
                                  encoding='utf8', errors='replace', timeout=180)
            if proc.returncode:
                record['error'] = proc.stderr[-500:]
            else:
                response = result.read_text(encoding='utf8').strip()
                record['response'] = response
                model = re.search(r'^model: (.+)$', proc.stderr, re.M)
                if model:
                    record['model'] = model[1]
        except (OSError, subprocess.TimeoutExpired) as exc:
            record['error'] = str(exc)


def run(case, output, handoff=False, directory=True):
    row, trial, key = case
    instruction = handoff_prompt(row, key, directory) if handoff else prompt(row, key)
    run_id = f"{row['id']}-{trial}-{key}"
    record = dict(id=run_id, agent=row['agent'], expected='ACCEPT' if key == 'valid' else 'RETURN')
    if handoff:
        record["directory"] = directory
    ask(instruction, record)
    if 'response' in record:
        response = record['response']
        tokens = response.replace('**', '').split()
        ok = len(tokens) > 2 and tokens[0].rstrip('.,:;-') == record['expected']
        if handoff:
            record['checks'] = grade_handoff(row, key, response, record['expected'])
            ok = all(record['checks'].values())
        record['status'] = 'PASS' if ok else 'FAIL'
    (output / (run_id + '.json')).write_text(json.dumps(record, indent=2), encoding='utf8')
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--role', action='append')
    parser.add_argument('--both', action='store_true', help='test both handoff paths per role')
    parser.add_argument('--handoff', action='store_true', help='one full-role handoff per agent')
    parser.add_argument('--without-directory', action='store_true', help='test sender without role list')
    parser.add_argument('--workers', type=int, choices=range(1, 5), default=1)
    args = parser.parse_args()
    output = args.output.resolve()
    if output == ROOT or ROOT in output.parents:
        parser.error('choose a fresh evaluation directory outside the checkout')
    selected = [c for c in cases() if not args.role or c[0]['id'] in args.role]
    if args.without_directory and not args.handoff:
        parser.error('--without-directory requires --handoff')
    if args.both and not args.handoff:
        parser.error('--both requires --handoff')
    if args.handoff:
        selected = [(row, trial, key) for row, trial, key in selected if trial == 0 and
                    (args.both or key == random.Random(row['id']).choice(('valid', 'defect')))]
    if not selected:
        parser.error('no matching roles')
    random.Random(91).shuffle(selected)
    output.mkdir(parents=True)
    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for item in pool.map(lambda c: run(c, output, args.handoff, not args.without_directory), selected):
            results.append(item)
            print(item['id'], item['status'], flush=True)
    totals = {s: sum(r['status'] == s for r in results) for s in ('PASS', 'FAIL', 'UNAVAILABLE')}
    (output / 'summary.json').write_text(json.dumps(totals, indent=2), encoding='utf8')
    print(totals)
    return int(totals['PASS'] != len(results))


if __name__ == '__main__':
    raise SystemExit(main())
