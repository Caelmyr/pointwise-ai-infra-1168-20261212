"""The operator's document boundary, shared by CLI and stored manifests."""
import json
from pathlib import Path

from .manifest import key, parse_tray


MAX_DOCUMENT = 1024 * 1024


def unique_keys(items):
    result = {}
    for name, value in items:
        if name in result:
            raise ValueError(f'duplicate key {name}')
        result[name] = value
    return result


def load_document(path):
    with Path(path).open('rb') as stream:
        payload = stream.read(MAX_DOCUMENT + 1)
    return decode_document(payload)


def decode_document(payload):
    if not payload or len(payload) > MAX_DOCUMENT:
        raise ValueError('document is empty or exceeds intake limit')
    try:
        data = json.loads(payload.decode('utf-8'), object_pairs_hook=unique_keys)
    except (UnicodeError, RecursionError) as error:
        raise ValueError('invalid data document') from error
    if not isinstance(data, dict):
        raise ValueError('document must be an object')
    return data


def verify_fields(fields, value, *, label):
    if not isinstance(value, dict):
        raise ValueError(f'{label} must be an object')
    known, supplied = set(fields), set(value)
    if known != supplied:
        absent = ', '.join(sorted(known - supplied)) or '-'
        extra = ', '.join(sorted(supplied - known)) or '-'
        raise ValueError(f'{label} has missing fields {absent}; unknown fields {extra}')


def validate_manifest(raw):
    verify_fields(('name', 'anchor', 'panels', 'limit'), raw, label='tray')
    entries = raw['panels']
    if not isinstance(entries, list) or not 3 <= len(entries) <= 33:
        raise ValueError('manifest requires 3 to 33 panel entries')
    for row in entries:
        verify_fields(('id', 'bench', 'reference'), row, label='panel')
    return parse_tray(raw)


def intake_summary(tray):
    reference_values = tray.references
    zero = [key for key, value in reference_values.items() if value == 0]
    normal = [key for key, value in reference_values.items() if value > 0]
    negative = [key for key, value in reference_values.items() if value < 0]
    return dict(name=tray.name, anchor=tray.anchor, tail_count=len(tray.tail), limit=tray.limit,
                references=dict(zero=zero, positive=normal, negative=negative))


def validate_labels(tray, names):
    supplied = list(map(key, names))
    if len(set(supplied)) != len(supplied):
        raise ValueError('panel list repeats a label')
    if any(name not in tray.references for name in supplied):
        raise ValueError('unknown panel')
    return supplied
