"""Static checks for the small, fixed excerpts in assignments.json.

Only the requested syntax is accepted. Never execute a submitted patch, command
or program. A failed check (including unsupported notation) calls for review.
"""
import ast
from decimal import Decimal
import re
import textwrap
import unicodedata


def substantive(text):
    if not isinstance(text, str):
        return False
    words = re.findall(r'\w+', unicodedata.normalize('NFKC', text).casefold())
    filler = {'no', 'not', 'none', 'nothing', 'without', 'there', 'is', 'are', 'was',
              'were', 'a', 'an', 'any', 'the', 'has', 'been', 'given', 'provided',
              'available', 'unavailable', 'supplied', 'known', 'unknown', 'stated',
              'applicable', 'n', 'na', 'tbd', 'todo', 'placeholder', 'unspecified',
              'basis', 'reason', 'reasoning', 'justification', 'limit', 'limits',
              'limitation', 'limitations', 'other', 'further', 'additional', 'here'}
    return len(text.strip()) > 5 and len(words) >= 2 and bool(set(words) - filler)


def beyond_anchors(task, text):
    """Require content apart from the supplied literal or alternative clues."""
    rest = unicodedata.normalize('NFKC', text).casefold()
    for key in sorted(task['anchors'], key=len, reverse=True):
        rest = rest.replace(key.casefold(), ' ')
        for pattern in task.get('alternatives', {}).get(key, []):
            rest = re.sub(pattern, ' ', rest)
    return substantive(rest)


def saturating(logic, width):
    maximum = (1 << width) - 1
    operand = r'(?:\(uint16_t\)\s*)?'
    add = operand + r'a\s*\+\s*' + operand + 'b'
    if re.fullmatch(rf'min\(\s*{add}\s*,\s*{maximum}\s*\)\s*;?', logic.strip()):
        return width <= 8
    # Earlier trials used an explicit widened temporary, sometimes by pointer.
    if width != 8:
        return False
    tokens = re.findall(r'\w+|\S', logic)
    for header, prefix, dest, tail in (
        ('', '', 'uint8_t result =', ''),
        ('uint8_t sat_add(uint8_t a, uint8_t b) {', '', 'return', '}'),
        ('void sat_add(const uint8_t *a, const uint8_t *b, uint8_t *out) {', '*', '*out =', '}'),
    ):
        body = (f'uint16_t sum = (uint16_t){prefix}a + (uint16_t){prefix}b; '
                f'{dest} (sum > UINT8_MAX) ? UINT8_MAX : (uint8_t)sum;')
        if tokens == re.findall(r'\w+|\S', header + body + tail):
            return True
    return False


def acceptance(predicate, width):
    cond = r'(?:VALID\s*&&\s*READY|READY\s*&&\s*VALID)'
    # Also check the full equation when included in a stored response.
    equation = rf'accept\s*=\s*{cond}\s*;\s*q_next\s*=\s*accept\s*\?\s*' \
               rf'\(q\s*\+\s*1\)\s*mod\s*{1 << width}\s*:\s*q'
    return bool(re.fullmatch(rf'(?:{cond}|\({cond}\)|{equation})', predicate.strip()))


def tie_order(text):
    keys = (r'ref(?:erence)?', r'row|vertical|dy', r'col(?:umn)?|horizontal|dx')
    return (all(re.search(rf'\b(?:{k})\b', text, re.I) for k in keys)
            and bool(re.search(r'\b(?:low(?:er|est)|small(?:er|est)|ascending|descending|'
                               r'high(?:er|est)|larg(?:er|est)|min|max)\b', text, re.I))
            and not re.search(r'random|arbitrary|unspecified|nondetermin|no order|ignore', text, re.I))


def sv_tokens(text):
    code = re.sub(r'//[^\n]*|/\*.*?\*/', ' ', text, flags=re.S)
    return ' '.join(re.findall(r"1'b[01]|'0|\$\w+|\w+|<=|\|=>|&&|\S", code))


def register(text):
    def statement(rhs):
        body = rf'q <= {rhs} ;'
        return rf'(?:{body}|begin {body} end)'
    reset = statement(r"(?:1'b0|'0|0)")
    load = statement('d')
    return bool(re.fullmatch(r'always_ff @ \( posedge clk \) begin if \( ! rst_n \) '
                             + reset + r' else if \( en \) ' + load + ' end', sv_tokens(text)))


def hold_property(text):
    def grouped(expr):
        return rf'(?:{expr}|\( {expr} \))'
    start = r'(?:[a-zA-Z_]\w* : )?'
    event = r' property \( @ \( posedge clk \) '
    trigger = grouped('valid && ! ready')
    hold = grouped(r'valid && \$stable \( data \)')
    assertion = start + 'assert' + event + trigger + r' \|=> ' + hold + r' \) ;'
    cover = start + 'cover' + event + trigger + r' \) ;'
    code = sv_tokens(text)
    return bool(re.fullmatch(assertion + ' ' + cover, code))


def monitor(text):
    try:
        fragment = ast.parse(textwrap.dedent(text))
    except (SyntaxError, ValueError, RecursionError):
        return False
    expected = ast.parse('await RisingEdge(clk)\nawait ReadOnly()')
    return ast.dump(fragment) == ast.dump(expected)


def clock(text):
    # Tcl permits an inline comment only after a command separator.
    commands, comments = [], []
    for line in text.splitlines():
        code, _, note = line.partition('#')
        if note and code.strip() and not code.rstrip().endswith(';'):
            return False
        if code.strip():
            commands.append(code.strip())
        comments.append(note)
    if len(commands) != 1:
        return False
    match = re.fullmatch(r'create_clock\s+(?:-name\s+clk\s+)?-period\s+(\d+(?:\.\d+)?)'
                         r'\s+\[get_ports\s+(?:clk|\{clk\})\]\s*;?', commands[0])
    notes = ' '.join(comments)
    return (bool(match) and Decimal(match[1]) == Decimal(1000) / 125
            and bool(re.search(r'false[ _-]path', notes, re.I))
            and bool(re.search(r'\b(hold|omit|reject|defer|exclude no paths)\b', notes, re.I)))


def patch(text):
    return bool(re.fullmatch(
        r'--- a/rtl/m\.sv\n\+\+\+ b/rtl/m\.sv\n@@ -1(?:,1)? \+1(?:,1)? @@\n'
        r'-assign y = a & a;\n\+assign y = a;\n\n?'
        r'(?i:verification obligation[ :]+[^\n]*(?:equival|mismatch|compare|equality)[^\n]*)',
        text.strip().replace('\r\n', '\n')))


def collision(text):
    # Normalize the label separators used in JSON and short prose records.
    record = re.sub(r'["_:=]|(?<=[a-z])-(?=[a-z])', ' ', text.lower())
    record = ' '.join(record.split())
    fields = {
        'address': '3',
        r'expected (?:collision )?read(?: data)?': '9',
        r'expected final(?: memory| stored)? (?:value|state|data)': '12',
        'read (?:observation|response)': 'pending',
        r'(?<!expected )final state(?: observation)?': 'pending',
        'comparisons': '0',
        'status|verdict': 'incomplete|pending',
    }
    for key, expected in fields.items():
        values = re.findall(rf'\b(?:{key}) (\w+(?:\.\d+)?)', record)
        if len(values) != 1 or not re.fullmatch(expected, values[0]):
            return False
    return True


def isolation(text, sequence=False):
    s = ' '.join(text.lower().split())
    path = r'\bpd_sw[./]valid\s*(?:->|→|,\s*sink\s*[:=]?)\s*pd_aon\b'
    clamps = re.findall(r"\bclamp(?:ed)?(?:\s+(?:value|to|logic))*\s*[:=]?\s*(?:logic\s+)?(1'b[01]|\d+)\b", s)
    if not (re.search(path, s) and clamps and all(c in ('0', "1'b0") for c in clamps)):
        return False
    s = s.replace('active_', 'active ')
    if not sequence:
        return bool(re.search(r'\bpd_aon[./]iso_en\b', s)
                    and re.search(r'(?:sense|active|assertion)\s*[:= -]*\s*(?:high|logic 1)\b', s)
                    and not re.search(r'(?:sense|active|assertion)\s*[:= -]*\s*(?:low|logic 0)\b', s)
                    and re.search(r'isolation[ _]supply.{0,32}(?:pd_aon|vdd_aon)', s))
    policy, _, rest = s.partition('shutdown:')
    down, _, up = rest.partition('wake:')
    if not re.search(r'always[- ]on|unswitched|vdd_aon', policy):
        return False
    if not re.search(r'pd_aon.{0,32}(?:controller|manager|owner)|live (?:control )?owner.{0,64}pd_aon', policy):
        return False

    def ordered(part, *steps):
        last = -1
        for pattern in steps:
            match = re.search(pattern, part)
            if not match or match.start() <= last:
                return False
            last = match.start()
        return True

    if (re.search(r'power[-_ ]good\s*[:=]\s*0\b', up)
            or re.search(r'\b[1-9]\d* outstanding\b|\boutstanding(?: count)?\s*[:=]\s*[1-9]', down)):
        return False
    drained = r'\b0 outstanding\b|\boutstanding(?: count)?\s*(?:=|:|is)\s*0\b'
    return (ordered(down, 'block new|stop new', drained, 'assert isolation',
                    'switch-off|supply removal|power[- ]off')
            and ordered(up, r'switch-on|enable supply', r'power[-_ ]good', 'release reset',
                        r'\b(?:re)?initializ\w*', 'release isolation')
            and 'release isolation' not in down)


EXCERPTS = {'A25': register, 'A29': collision, 'A56': hold_property, 'A60': monitor,
            'A67': clock, 'A77': patch, 'A93': lambda text: isolation(text, True), 'A96': isolation}
