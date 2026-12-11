"""Read-only ledger inspection, independent of release logic."""
from collections import Counter
from hashlib import sha256
from .state import seal


def inventory(data):
    run = data['run']
    tables = [dict(name=name, fingerprint=seal(content), pairs=len(content['rows']))
              for name, content in sorted(data['tables'].items())]
    return dict(version=data['version'], tray=data['tray']['name'] if data['tray'] else None,
                tables=tables, open=run is not None, digest=seal(data))


def amendment_page(run, *, after=0, limit=32):
    if type(after) is not int or after < 0 or type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError('invalid amendment page')
    all_rows = run['amendments']
    rows = [dict(row, sequence=index) for index, row in enumerate(all_rows, 1) if index > after]
    return dict(rows=rows[:limit], next=rows[limit - 1]['sequence'] if len(rows) > limit else None)


def stored_witnesses(run):
    rows = []
    for kind, value in sorted(run['products'].items()):
        data = value.encode('ascii')
        rows.append(dict(kind=kind, octets=len(data), digest=sha256(data).hexdigest()))
    return rows


def check_links(data):
    failures = []
    tray, tables, run = data['tray'], data['tables'], data['run']
    if tray is None and (tables or run):
        failures.append('references_without_manifest')
    if any(name != value['name'] for name, value in tables.items()):
        failures.append('table_registry_key_mismatch')
    if run is None:
        return failures
    assigned = run['marked']
    if run['initial'] not in tables or run['current'] not in tables:
        failures.append('unknown_working_table')
    if assigned and assigned['table'] != run['current']:
        failures.append('draw_table_differs_from_working_table')
    if tray is not None:
        allowed = {tray['anchor'], *((assigned or {}).get('panels', []))}
        if set(run['losses']) - allowed:
            failures.append('measurements_outside_draw')
    if assigned and any(count > 1 for count in Counter(assigned['panels']).values()):
        failures.append('duplicate_panel_in_draw')
    previous = run['initial']
    for event in run['amendments']:
        if event['previous'] != previous or event['successor'] not in tables:
            failures.append('amendment_chain_break')
        previous = event['successor']
    if previous != run['current']:
        failures.append('amendment_head_mismatch')
    return failures


def phase_snapshot(data):
    run = data['run']
    if run is None:
        return dict(open=False, amendments=0, products=[], measurements=[], ticket=None)
    marked = run['marked']
    return dict(open=True, amendments=len(run['amendments']), products=sorted(run['products']),
                measurements=sorted(run['losses']), ticket=marked['ticket'] if marked else None,
                table=run['current'], initial=run['initial'])


def diff_snapshot(older, newer):
    """Compare two archived snapshots without assuming the paths stayed fixed."""
    a, b = phase_snapshot(older), phase_snapshot(newer)
    missing = sorted(set(a['products']) - set(b['products']))
    return dict(before=a, after=b, removed_products=missing,
                new_tables=sorted(set(newer['tables']) - set(older['tables'])),
                tray_changed=older['tray'] != newer['tray'],
                measurements_removed=sorted(set(a['measurements']) - set(b['measurements'])))


def lookup_amendment(run, index):
    if type(index) is not int or not 1 <= index <= len(run['amendments']):
        raise ValueError('amendment number is not recorded')
    return dict(run['amendments'][index - 1], sequence=index)


def table_digest(data, name):
    doc = data['tables'].get(name)
    if doc is None:
        raise ValueError('table not installed')
    return dict(name=name, hash=seal(doc), rows=len(doc['rows']), total=sum(row['weight'] for row in doc['rows']))


def artifact_storage(run):
    entries = stored_witnesses(run)
    return dict(entries=entries, total_octets=sum(row['octets'] for row in entries))
