from ..lottery import verify_draw


def pending_panels(run, anchor):
    selected = (run['marked'] or {}).get('panels', [])
    panels = [anchor, *selected]
    return dict(drawn=list(selected), ready=len(selected) == 2 and all(p in run['losses'] for p in panels),
                pending=[item for item in panels if item not in run['losses']],
                measured=[dict(panel=p, loss=run['losses'][p]) for p in panels if p in run['losses']])


def collection_status(run, anchor):
    progress = pending_panels(run, anchor)
    if anchor not in run['losses']:
        phase = 'waiting-anchor'
    elif run['marked'] is None:
        phase = 'waiting-draw'
    elif progress['pending']:
        phase = 'measuring-tail'
    else:
        phase = 'measured'
    return dict(initial=run['initial'], current=run['current'], anchor=anchor, phase=phase,
                products=sorted(run['products']), amendments=len(run['amendments']), **progress)


def audit_sample(run, tray, table):
    if not run['marked']:
        outside = sorted(run['losses'].keys() - {tray.anchor})
        return dict(draw=None, unexpected=outside, mismatches=[], ok=not outside)
    check = verify_draw(table, run['marked'])
    expected = {tray.anchor, *check['expected']['panels']}
    extra = sorted(run['losses'].keys() - expected)
    return dict(draw=check['expected'], unexpected=extra, mismatches=check['differences'],
                ok=check['ok'] and not extra)


def split_measurements(run, anchor):
    known = run['losses']
    drawn = (run['marked'] or {}).get('panels', [])
    if sorted(set(drawn)) != sorted(drawn) or anchor in drawn:
        raise ValueError('invalid locked tail roster')
    return dict(anchor=known.get(anchor), tail={label: known.get(label) for label in drawn})


def compare_progress(before, after):
    old = {row['panel']: row['loss'] for row in before['measured']}
    new = {row['panel']: row['loss'] for row in after['measured']}
    observed = [dict(panel=p, previous=old[p], current=new.get(p))
                for p in sorted(old) if old[p] != new.get(p)]
    extra = [dict(panel=p, loss=new[p]) for p in sorted(new.keys() - old.keys())]
    disappear = sorted(set(before['products']) - set(after['products']))
    return dict(immutable=not observed and not disappear, updated=observed,
                added=extra, removed_products=disappear)


def audit_measurements(run, tray, table):
    result = audit_sample(run, tray, table)
    progress = collection_status(run, tray.anchor)
    bad = []
    for panel, amount in run['losses'].items():
        if type(amount) is not int or not -1000000 <= amount <= 1000000:
            bad.append(panel)
    return dict(result, invalid_values=sorted(bad), phase=progress['phase'],
                measurements=len(run['losses']), complete=progress['ready'], ok=result['ok'] and not bad)


def next_operation(run, anchor):
    status = collection_status(run, anchor)
    if status['phase'] == 'waiting-anchor':
        return dict(operation='measure', panels=[anchor])
    if status['phase'] == 'waiting-draw':
        if 'anchor' not in run['products']:
            return dict(operation='deliver', witness='anchor')
        return dict(operation='draw')
    if status['pending']:
        return dict(operation='measure', panels=status['pending'])
    return dict(operation='deliver', witnesses=['tail', 'bench-pair', 'crate'])


def missing_by_bench(run, tray):
    present = pending_panels(run, tray.anchor)
    missing = {}
    for panel in present['pending']:
        missing.setdefault(tray.benches[panel], []).append(panel)
    return [dict(bench=k, panels=sorted(v)) for k, v in sorted(missing.items())]


def table_continuity(run):
    """Retain the first witness's origin across successor tables."""
    trail = [run['initial'], *(event['successor'] for event in run['amendments'])]
    draw = run['marked']
    return dict(anchor_origin=trail[0], trail=trail, tail_origin=draw['table'] if draw else None,
                trail_matches=trail[-1] == run['current'],
                draw_matches=draw['table'] == run['current'] if draw else None)
