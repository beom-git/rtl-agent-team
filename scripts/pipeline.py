"""Sequential Codex controller. Codex performs the role work between transitions."""
import argparse
import json
from pathlib import Path

from gates.skill_completion import PIPELINE, REGISTRY, inputs
from pipeline_state import event, transaction
from rtl_change_snapshot import initialize
from verify_gate import phase_checks, verdict


def transition(root, state, args):
    completed = state['completed']
    number = 1
    while number <= 6 and str(number) in completed:
        if (completed[str(number)] != inputs(root, number)
                or verdict(phase_checks(root, number))[1]):
            for i in range(number, 7):
                completed.pop(str(i), None)
            event(state, 'invalidate', number, 'inputs or evidence changed')
            break
        number += 1
    code = 0
    checks = []
    action = args.command
    if args.phase is not None and args.phase != number:
        raise ValueError(f'current phase is {number}, requested {args.phase}')
    if action == 'resolve':
        if not args.decision or not args.decision.strip() or not state.get('waiting'):
            raise ValueError('a pending decision and explicit user response are required')
        event(state, action, number, args.decision)
        state.update(waiting=False, attempts=0, feedback=0)
    elif state.get('waiting'):
        code = 3
    elif number <= 6:
        if action == 'start':
            initialize(root)
            checks = phase_checks(root, number, entry=True)
            code = verdict(checks)[1]
        elif action == 'feedback':
            if number != 5 or verdict(phase_checks(root, 5))[1] == 0:
                raise ValueError('feedback requires a failed P5')
            state['feedback'] += 1
            if state['feedback'] > 2:
                state['waiting'] = True
                code = 3
            else:
                completed.pop('4')
                number = 4
                state['attempts'] = 0
            event(state, action, number, args.reason)
        elif action == 'pause':
            state['waiting'] = True
            event(state, action, number, args.reason)
            code = 3
        elif action == 'advance':
            revision = inputs(root, number)
            checks = phase_checks(root, number)
            code = verdict(checks)[1]
            if not code:
                if revision != inputs(root, number):
                    raise ValueError('inputs changed during gate evaluation')
                completed[str(number)] = revision
                event(state, 'PASS', number, revision)
                state['attempts'] = 0
                number += 1
            elif args.failed_repair:
                if code != 1:
                    raise ValueError('only measured failures count as failed repairs')
                state['attempts'] += 1
                event(state, 'repair failed', number, args.failed_repair)
                if state['attempts'] >= 2:
                    state['waiting'] = True
                    code = 3
    state['status'] = ('waiting' if state.get('waiting') else
                       'completed' if number > 6 else 'in_progress')
    state['current'] = number if number <= 6 else None
    return {'status': state['status'], 'phase': state['current'], 'attempts': state['attempts'],
            'skill': PIPELINE[number - 1] if number <= 6 else None,
            'owner': REGISTRY['phases'][str(number)]['owner'] if number <= 6 else None,
            'checks': checks}, code


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command', choices=['start', 'status', 'advance', 'feedback', 'pause', 'resolve'])
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--phase', type=int, choices=range(1, 7))
    p.add_argument('--failed-repair', help='description of a measured unsuccessful repair')
    p.add_argument('--reason')
    p.add_argument('--decision')
    args = p.parse_args()
    if not args.root.is_dir():
        p.error('project root must exist')
    if args.command in ('pause', 'feedback') and not args.reason:
        p.error('provide --reason')
    if args.command == 'advance' and not args.phase:
        p.error('provide --phase to avoid a repeated advance')
    root = args.root.resolve()
    try:
        with transaction(root) as state:
            result, code = transition(root, state, args)
        print(json.dumps(result))
        return code
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError) as exc:
        print(json.dumps({'status': 'error', 'error': str(exc)}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
