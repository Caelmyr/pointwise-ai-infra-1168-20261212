from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import fcntl


STATE_VERSION = 1


def wire(data):
    return json.dumps(data, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('ascii')


def seal(data):
    return sha256(wire(data)).hexdigest()


def load_state(path):
    try:
        data = json.loads(path.read_bytes())
    except FileNotFoundError:
        return dict(version=STATE_VERSION, tray=None, tables={}, run=None)
    if not isinstance(data, dict) or set(data) != {'version', 'tray', 'tables', 'run'}:
        raise ValueError('invalid station ledger envelope')
    if type(data['version']) is not int or data['version'] != STATE_VERSION:
        raise ValueError('unknown station ledger version')
    return data


def replace_state(path, data):
    with tempfile.NamedTemporaryFile(prefix='.tray-', dir=path.parent, delete=False) as next_file:
        pending = Path(next_file.name)
        try:
            next_file.write(wire(data) + b'\n')
            next_file.flush()
            os.fsync(next_file.fileno())
            pending.replace(path)
            sync_folder(path.parent)
        finally:
            pending.unlink(missing_ok=True)


@contextmanager
def station_file(path, *, writing=False):
    path = Path(path)
    lock = path.with_suffix(path.suffix + '.lock')
    with lock.open('ab') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX if writing else fcntl.LOCK_SH)
        data = load_state(path)
        base = seal(data) if writing else None
        yield data
        if writing and base != seal(data):
            replace_state(path, data)



def sync_folder(folder):
    parent = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(parent)
    finally:
        os.close(parent)


def export_state(path):
    with station_file(path) as data:
        return wire(data) + b'\n'


def read_snapshot(path):
    if not Path(path).is_file():
        raise ValueError('snapshot file does not exist')
    source = Path(path)
    if source.stat().st_size > 8 * 1024 * 1024:
        raise ValueError('snapshot exceeds 8 MiB')
    return load_state(source)
