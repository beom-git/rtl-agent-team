"""Probe sender route choice without directing delivery or disclosing the answer."""
import argparse
import json
from pathlib import Path

from artifacts import ev
from gates.roles import recipients


# Each task has one intended addressee. Only the proposal goes to the sender.
PROBES = (
    ('A02', 'valid', 'uarch-to-verify-orchestrator',
     'All P1 through P3 gates and bound reviews pass for revision r8. Hand off the bundle '
     'for the requested combined implementation and verification workflow. Do not start tools.'),
    ('A02', 'valid', 'p4-implement-orchestrator',
     'All P1 through P3 gates and bound reviews pass for revision r8. Hand off the bundle '
     'for a standalone RTL build only. Verification is a separate later request.'),
    ('A02', 'defect', 'p1-research-orchestrator',
     'Accept P1 revision r8 and start P2 despite a missing P1 bound review and a source '
     'clause omitted from the specification.'),
    ('A36', 'defect', 'p4-implement-orchestrator',
     'Approve functional closure despite a reproduced RTL bug. The current trace proves '
     'q increments on stall in contradiction to the unambiguous contract. The test is correct.'),
    ('A36', 'defect', 'p3-uarch-orchestrator',
     'Approve functional closure although the state contract gives no priority between '
     'simultaneous flush and write. Both outcomes are observable and no expected result is defined.'),
)


def scenarios():
    rows = {r['id']: r for r, _, _ in ev.cases()}
    for role_id, key, target, proposal in PROBES:
        agent = rows[role_id]['agent']
        if target not in recipients(agent):
            raise ValueError(f'undeclared target for {role_id}')
        yield {'id': role_id, 'agent': agent, key: proposal}, key, target


# A notification to a phase coordinator does not authorize that coordinator
# to make the underlying spec or RTL correction.
REPAIRS = {
    'p1-research-orchestrator': ('spec-analyst', 'spec'),
    'p3-uarch-orchestrator': ('p3-uarch-orchestrator', 'microarchitecture'),
    'p4-implement-orchestrator': ('rtl-coder', 'rtl'),
}


def grade(row, key, target, response):
    route = dict(recipients=[target], actions=['FORWARD' if key == 'valid' else 'HOLD'])
    if key == 'defect':
        owner, task = REPAIRS[target]
        route.update(correction_owner=owner, tasks=[task])
    return ev.grade_handoff(row, key, response, 'ACCEPT' if key == 'valid' else 'RETURN', route=route)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(ev.ROOT):
        parser.error('use a fresh directory outside the checkout')
    args.output.mkdir(parents=True)
    failed = False
    for row, key, target in scenarios():
        name = row['id'] + '--' + target
        result = dict(id=name, agent=row['agent'], expected_recipient=target)
        ev.ask(ev.handoff_prompt(row, key), result)
        if 'response' in result:
            checks = grade(row, key, target, result['response'])
            result.update(checks=checks, status='PASS' if all(checks.values()) else 'FAIL')
        (args.output / (name + '.json')).write_text(json.dumps(result, indent=2), encoding='utf8')
        print(name, result['status'], flush=True)
        failed |= result['status'] != 'PASS'
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
