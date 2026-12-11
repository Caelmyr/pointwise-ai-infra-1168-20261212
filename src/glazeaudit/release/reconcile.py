"""Check issued artifacts against the ledger and the measurement provenance."""
from ..ledger import seal
from .tags import unpack


def verify_product(blob, tray, run):
    form = unpack(blob)
    kind = form.get('kind')
    results = []
    if form.get('tray') != tray.name:
        results.append('tray_mismatch')
    original = run['products'].get(kind)
    if original is None:
        results.append('not_in_issue_log')
    elif original.encode('ascii') != blob:
        results.append('different_witness_bytes')
    losses = run['losses']
    if kind == 'anchor':
        if form.get('panel') != tray.anchor or form.get('readout') != losses.get(tray.anchor):
            results.append('anchor_readout_mismatch')
        if form.get('table') != run['initial']:
            results.append('anchor_origin_mismatch')
    elif kind in ('tail', 'bench-pair', 'crate'):
        marked = run['marked']
        if not marked or form.get('draw') != marked or form.get('table') != marked.get('table'):
            results.append('draw_origin_mismatch')
        if marked and form.get('measurements') != {name: losses.get(name) for name in marked['panels']}:
            results.append('tail_readout_mismatch')
        if kind == 'bench-pair' and marked and any(tray.benches[name] != form.get('bench')
                                                     for name in marked['panels']):
            results.append('bench_mismatch')
        if kind == 'crate' and form.get('anchor') != losses.get(tray.anchor):
            results.append('anchor_readout_mismatch')
    else:
        results.append('unknown_kind')
    return dict(kind=kind, ok=not results, findings=results, content_digest=seal(form))


def audit_products(tray, run):
    reviews = []
    for kind, raw in sorted(run['products'].items()):
        try:
            report = verify_product(raw.encode('ascii'), tray, run)
        except (ValueError, TypeError, UnicodeError):
            report = dict(kind=kind, ok=False, findings=['broken_envelope'])
        reviews.append(report)
    return dict(witnesses=reviews, ok=all(review['ok'] for review in reviews))


def review_bundle(raw, tray, run):
    from .tags import unpack_bundle

    reports = [verify_product(blob, tray, run) for blob in unpack_bundle(raw)]
    return dict(witnesses=reports, ok=all(row['ok'] for row in reports))


def issue_provenance(blob):
    report = unpack(blob)
    draw = report.get('draw')
    if draw is None:
        return dict(tray=report['tray'], kind=report['kind'], table=report['table'], panels=[report['panel']])
    return dict(tray=report['tray'], kind=report['kind'], table=report['table'], panels=draw['panels'],
                ticket=draw['ticket'], legal_interval=[draw['start'], draw['stop']])


def compare_witnesses(older, newer):
    old = unpack(older)
    new = unpack(newer)
    changed = sorted(name for name in old.keys() | new.keys() if old.get(name) != new.get(name))
    return dict(same=older == newer, fields=changed,
                before=dict(kind=old.get('kind'), table=old.get('table')),
                after=dict(kind=new.get('kind'), table=new.get('table')))
