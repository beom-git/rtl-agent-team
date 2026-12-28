"""Serialize project transitions, retaining the last complete checkpoint after interruption."""
import fcntl
import os
from contextlib import contextmanager
from datetime import datetime, timezone

from gates.skill_completion import load
from rtl_change_snapshot import state_path
from verify_evidence import atomic_json


@contextmanager
def transaction(root):
    directory = state_path(root).parent
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / 'codex-pipeline.json'
    if path.is_symlink():
        raise ValueError('unsafe checkpoint')
    fd = os.open(directory / 'codex-pipeline.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = load(path) if path.exists() else {
            'version': 1, 'completed': {}, 'attempts': 0, 'feedback': 0, 'history': []}
        yield state
        atomic_json(path, state)


def event(state, action, phase, detail):
    state['history'].append({'time': datetime.now(timezone.utc).isoformat(),
                             'action': action, 'phase': phase, 'detail': detail})
