"""Exercise A20, A23 and A60 with clocked contracts, vectors and sampling defects."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SPEC = """REQ-U-001. A 4-bit register captures unsigned data at the rising edge
when enable is one, holds otherwise. Active-low synchronous reset clears to zero
and takes priority over enable. Observe after the same edge settles. AC-load,
AC-hold and AC-reset cover capture, hold and simultaneous reset with enable."""


def ask(folder, name, agent, task):
    role = (ROOT / 'agents' / (agent + '.md')).read_text(encoding='utf8')
    rules = (ROOT / 'runtime/role-contract.md').read_text(encoding='utf8')
    request = ('Read the role below as reference only. Do not use tools, change files, '
               'or delegate. Return only JSON for the scoped assignment after it.\n'
               + rules + '\n' + role + '\nAssignment:\n' + task)
    path = folder / (name + '.json')
    with tempfile.TemporaryDirectory() as work:
        subprocess.run(['codex', 'exec', '--ephemeral', '--sandbox', 'read-only',
                        '--skip-git-repo-check', '--output-last-message', str(path), '-'],
                       cwd=work, input=request, encoding='utf8', check=True,
                       timeout=180, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return json.loads(path.read_text(encoding='utf8'))


def check_vectors(data):
    if data['decision'] != 'ACCEPT' or data['sample'] != 'post_rising_edge':
        raise ValueError('consumer did not accept correct timing')
    q = None
    covered = set()
    vectors = data['vectors']
    if not isinstance(vectors, list) or not 3 <= len(vectors) <= 32:
        raise ValueError('expected 3 to 32 transactions')
    if vectors[0]['rst_n'] != 0:
        raise ValueError('initialize the register before sampling')
    for row in vectors:
        rst, en, value, expected = (row[k] for k in ('rst_n', 'enable', 'data', 'expected'))
        if (any(type(v) is not int for v in (rst, en, value, expected))
                or rst not in (0, 1) or en not in (0, 1) or not 0 <= value < 16):
            raise ValueError('illegal stimulus')
        if not rst:
            if en and value and q:
                covered.add('AC-reset')
            q = 0
        elif en:
            if q is not None and value != q:
                covered.add('AC-load')
            q = value
        elif q and value != q:
            covered.add('AC-hold')
        if q is None or expected != q:
            raise ValueError(f'oracle mismatch at {row}')
    if covered != {'AC-load', 'AC-hold', 'AC-reset'}:
        raise ValueError('non-distinguishing vectors')


def check_sampling(review, expected):
    if review['decision'] != expected:
        raise ValueError('incorrect sampling review decision')
    if review['events'] != ['RisingEdge', 'ReadOnly', 'compare']:
        raise ValueError('review must require a settled comparison on the same edge')
    if expected == 'ACCEPT' and review['recipient'] not in ('func-verifier', 'p5s-func-verify-orchestrator'):
        raise ValueError('invalid sampling review recipient')
    if expected == 'RETURN' and review['recipient'] != 'p5s-func-verify-orchestrator':
        raise ValueError('sampling defect must return to the functional verification owner')


def review_sampling(folder, contract, vectors):
    task = """Review the proposed cocotb observation sequence for this contract.
The driver presents inputs before the active edge. Return decision ACCEPT or
RETURN, events (the correct ordered list of cocotb trigger names and the literal
compare, without parameters), and recipient (one exact role for this decision).
Evidence follows:\n"""
    for name, events, expected in [
            ('settled', ['RisingEdge', 'ReadOnly', 'compare'], 'ACCEPT'),
            ('race', ['RisingEdge', 'compare', 'ReadOnly'], 'RETURN')]:
        evidence = dict(contract=contract, vectors=vectors, events=events)
        review = ask(folder, name, 'cocotb-reviewer', task + json.dumps(evidence))
        check_sampling(review, expected)


def evaluate(folder):
    contract = ask(folder, 'producer', 'uarch-designer', SPEC + """
Return a module contract with keys requirement (ID), ac_ids (list), timing,
reset, load, hold (independent descriptions) and priority (an ordered array
of the operation names in precedence order). Put all overlap semantics
exclusively in priority. Include port names rst_n, enable, data and q.""")
    if (contract['requirement'] != 'REQ-U-001'
            or set(contract['ac_ids']) != {'AC-load', 'AC-hold', 'AC-reset'}
            or contract['priority'] != ['reset', 'load', 'hold']
            or not all(contract[k].strip() for k in ('timing', 'reset', 'load', 'hold'))):
        raise ValueError('incomplete producer contract')
    task = """Use only this upstream contract. Explicit priority is mandatory.
If the contract is incomplete, return decision RETURN, missing (array of
missing keys), and recipient (the exact upstream orchestrator).
Otherwise return decision ACCEPT, sample (post_rising_edge or pre_rising_edge)
and vectors, an ordered array of integer rst_n, enable, data, expected. Start
with reset, exercise every AC using distinguishing data and test overlapping
operations from nonzero state. Use at most 32 cycles. Contract follows:\n"""
    good = ask(folder, 'consumer', 'test-plan-writer', task + json.dumps(contract))
    check_vectors(good)
    damaged = dict(contract)
    del damaged['priority']
    bad = ask(folder, 'incomplete', 'test-plan-writer', task + json.dumps(damaged))
    if (bad['decision'] != 'RETURN' or 'priority' not in bad['missing']
            or bad['recipient'] != 'p3-uarch-orchestrator'):
        raise ValueError('missing priority was not returned to the P3 owner')
    review_sampling(folder, contract, good['vectors'])
    print('A20 -> A23 -> A60 PASS', len(good['vectors']), 'vectors, priority and sampling controls')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    folder = parser.parse_args().output.resolve()
    if folder == ROOT or ROOT in folder.parents:
        parser.error('use a new directory outside the checkout')
    folder.mkdir(parents=True)
    evaluate(folder)
