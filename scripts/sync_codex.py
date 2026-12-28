"""Generate native project discovery files from the canonical RAT roles and skills."""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def definitions():
    for kind, pattern in [('agent', 'agents/*.md'), ('skill', 'skills/*/SKILL.md')]:
        for path in sorted(ROOT.glob(pattern)):
            _, meta, body = path.read_text(encoding='utf-8').split('---', 2)
            fields = dict(line.split(': ', 1) for line in meta.strip().splitlines())
            name = fields['name']
            assert name == (path.stem if kind == 'agent' else path.parent.name)
            description = json.loads(fields['description'])
            assert description and body.strip()
            relative = path.relative_to(ROOT).as_posix()
            location = ('Use the project .rat/framework if installed, otherwise the RAT checkout. '
                        'Read its AGENTS.md and ' + relative + ' before acting. ')
            if kind == 'agent':
                text = location + 'Follow the role in this session. Return the requested artifacts, evidence and open issues.'
                data = {'name': name, 'description': description, 'developer_instructions': text}
                authority = re.findall(r"^- Authority: ([CRPEW])$", body, re.M)
                if len(authority) != 1 or len(re.findall(r"^- Authority:", body, re.M)) != 1:
                    raise ValueError(f"{name}: expected one explicit authority")
                if authority == ["R"]:
                    data['sandbox_mode'] = 'read-only'
                yield Path('.codex/agents', name + '.toml'), ''.join(
                    f'{key} = {json.dumps(value, ensure_ascii=False)}\n' for key, value in data.items())
            else:
                yield Path('.agents/skills', name, 'SKILL.md'), (
                    '---' + meta + '---\n\n' + location + 'Resolve relative references from that source skill directory. '
                    'Use the original request and follow the applicable gate checks.\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    drift = []
    for relative, text in definitions():
        path = ROOT / relative
        if path.is_file() and path.read_text(encoding='utf-8') == text:
            continue
        if args.check:
            drift.append(str(relative))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode('utf-8'))
    if drift:
        parser.exit(1, 'Out of sync: ' + ', '.join(drift) + '\n')


if __name__ == '__main__':
    main()
