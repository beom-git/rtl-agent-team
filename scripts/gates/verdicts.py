"""One unambiguous release verdict outside example code."""
import re

VERDICT_FIELD = re.compile(r'(?i) {0,3}(?:[-*]\s+)?\**verdict\**\s*[:=]\s*\**(.*?)\**\s*')
FENCE = re.compile(r'^ {0,3}(`{3,}|~{3,})(.*)$')


def evidence_lines(text):
    """Only visible lines outside comments and fenced examples are evidence."""
    text = re.sub(r'<!--.*?(?:-->|\Z)', '', text, flags=re.S)
    fence = None
    for line in text.splitlines():
        marker = FENCE.match(line)
        if fence:
            if marker and marker[1].startswith(fence) and not marker[2].strip():
                fence = None
            continue
        if marker:
            fence = marker[1]
            continue
        yield line


def report_passes(path, allow_bare=False):
    if not path.is_file() or path.resolve() != path:
        return False
    lines = list(evidence_lines(path.read_text(encoding='utf-8')))
    if allow_bare and '\n'.join(lines).strip().upper() == 'PASS':
        return True
    verdicts = []
    for line in lines:
        # A standalone verdict heading is ambiguous and must not override a field.
        if re.match(r'(?i)^ {0,3}#{1,6}\s+\**verdict\b', line):
            return False
        field = VERDICT_FIELD.fullmatch(line)
        if field:
            verdicts.append(field[1].upper())
    return verdicts == ['PASS']
