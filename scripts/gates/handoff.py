"""Validate the recipient's disposition independently of evidence and tool gates."""
import hashlib
import json

from document_paths import REGISTRY
from gates.roles import authorize, recipients

# In the PPA loop the coordinator owns the review, not the patch proposer.
OWNERS = {skill: agent for agent, skill in REGISTRY['agents'].items()
          if agent != 'ppa-optimizer-dc'}
OWNERS.update({'rat-refc-to-p5': 'autopilot-orchestrator',
               'rtl-self-review': 'rtl-self-reviewer', 'rat-ultraloop': 'ultraloop-reviewer',
               'rat-ultraloop-ppa': 'ultraloop-reviewer'})
PIPELINE = REGISTRY['pipeline']


def review_level(skill):
    if skill == 'rtl-p4s-unit-test':
        return 'unit'
    if skill == 'rtl-p4-rapid-impl':
        return 'smoke'
    if skill in ('rat-auto-design', 'rat-p4p5-impl-verify', 'rat-refc-to-p5',
                 'rtl-p4-implement', 'rtl-p5-verify', 'rtl-p5s-integration-test',
                 'rtl-p5a-functional-closure', 'rtl-p5b-silicon-validation', 'rtl-p6-design-review'):
        return 'integrated'
    return 'skill'


def disposition(report, original, action):
    """A useful finding can block the original design. Never infer release from intake."""
    if report == 'ACCEPT' and original == 'ALLOW' and action == 'FORWARD':
        return 'PASS'
    if report in ('ACCEPT', 'RETURN') and original == 'BLOCK' and action in ('HOLD', 'RETEST', 'ESCALATE'):
        return 'FAIL'
    raise ValueError('inconsistent report, original or action')


def template(skill):
    producer = OWNERS[skill]
    recipient = recipients(producer)[0]
    if skill in PIPELINE:
        n = PIPELINE.index(skill) + 1
        recipient = OWNERS[PIPELINE[n]] if n < len(PIPELINE) else 'user'
    return dict(producer=producer, recipient=recipient, scope=skill, level=review_level(skill),
                report='RETURN', correction_task=None,
                original='BLOCK', action='HOLD', correction_owner=None, next_action='', limit='')


def binding(review):
    """Cover the review inputs and original evidence references without a second file list."""
    data = {k: review[k] for k in ('skill', 'revision', 'verdict', 'summary', 'checks', 'findings', 'handoff')}
    data['history'] = review.get('history', [])
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def validate_handoff(review, skill, *, bind=False):
    packet = review.get('handoff')
    expected = template(skill)
    if not isinstance(packet, dict) or set(packet) != set(expected):
        raise ValueError('missing or malformed handoff, use the self_review.py draft')
    if review['skill'] != skill or packet['producer'] != expected['producer'] or packet['scope'] != skill:
        raise ValueError('wrong handoff producer or scope')
    if packet['level'] != expected['level']:
        raise ValueError('review level does not match the requested scope')
    if packet['recipient'] not in recipients(expected['producer']):
        raise ValueError('invalid handoff recipient')
    for key in ('next_action', 'limit'):
        if not isinstance(packet[key], str) or packet[key].strip().lower() in ('', '-', 'unknown', 'tbd', 'todo'):
            raise ValueError('missing handoff ' + key)
    result = disposition(packet['report'], packet['original'], packet['action'])
    if review['verdict'] != result:
        raise ValueError('review verdict contradicts handoff')
    owner = packet['correction_owner']
    task = packet['correction_task']
    if result == 'PASS':
        if owner is not None or task is not None:
            raise ValueError('unresolved correction owner on a passing handoff')
        if skill in PIPELINE[:-1] and packet['recipient'] != expected['recipient']:
            raise ValueError('phase approval must notify the next phase owner')
    elif packet['action'] == 'ESCALATE':
        if owner != 'user' or task is not None:
            raise ValueError('escalation requires user decision')
    else:
        try:
            authorize(owner, task, packet['action'])
        except (TypeError, ValueError) as exc:
            raise ValueError(f'invalid correction_owner or correction_task: {exc}') from exc
        pending = [row for row in review['findings'] if row['status'] in ('open', 'pending')]
        if pending and packet['action'] == 'HOLD' and not any(
                (row['owner'], row['task']) == (owner, task) for row in pending):
            raise ValueError('correction_owner does not own any unresolved finding')
    if bind:
        review['handoff_sha256'] = binding(review)
    elif review.get('handoff_sha256') != binding(review):
        raise ValueError('changed handoff or evidence bindings')
