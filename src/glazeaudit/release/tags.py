from hashlib import sha256
import json

from ..ledger import wire


MAGIC = b'GLAZE/1\n'


def pack(form):
    body = wire(form)
    return MAGIC + sha256(body).hexdigest().encode('ascii') + b'\n' + body + b'\n'


def unpack(blob):
    head, checksum, payload = blob.splitlines()
    if head + b'\n' != MAGIC or not blob.endswith(b'\n') or sha256(payload).hexdigest().encode() != checksum:
        raise ValueError('invalid sealed tray witness')
    document = json.loads(payload)
    if not isinstance(document, dict):
        raise ValueError('witness body must be an object')
    return document


def materialize(run, kind, form):
    encoded = pack(form)
    prior = run['products'].setdefault(kind, encoded.decode('ascii'))
    return prior.encode('ascii')


def fetch_product(run, kind):
    if kind not in run['products']:
        raise ValueError('witness has not been issued')
    return run['products'][kind].encode('ascii')



def bundle_products(run, requested):
    if not requested or len(requested) > 4 or len(set(requested)) != len(requested):
        raise ValueError('select one to four different witness kinds')
    return b''.join(fetch_product(run, kind) for kind in requested)


def unpack_bundle(blob):
    if not blob or len(blob) > 65536 or not blob.endswith(b'\n'):
        raise ValueError('invalid witness bundle length')
    lines = blob.splitlines(keepends=True)
    if len(lines) % 3:
        raise ValueError('truncated witness bundle')
    result = []
    seen = set()
    for offset in range(0, len(lines), 3):
        item = b''.join(lines[offset:offset + 3])
        tag = unpack(item).get('kind')
        if not isinstance(tag, str) or tag in seen:
            raise ValueError('missing or repeated witness kind in bundle')
        seen.add(tag)
        result.append(item)
    return result
