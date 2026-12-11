from ..risk import estimate
from .tags import materialize


def handoff(tray, run, kind, table, risk):
    losses = run['losses']
    if tray.anchor not in losses:
        raise ValueError('anchor must be measured')
    if kind == 'anchor':
        return materialize(run, kind, dict(kind=kind, tray=tray.name, table=run['initial'],
                                           panel=tray.anchor, readout=losses[tray.anchor]))
    drawn = run['marked']['panels'] if run['marked'] else []
    if len(drawn) != 2 or any(panel not in losses for panel in drawn):
        raise ValueError('finish tail measurements first')
    detail = {panel: losses[panel] for panel in drawn}
    receipt = dict(kind=kind, tray=tray.name, table=table.name, draw=run['marked'], measurements=detail)
    if kind == 'bench-pair':
        places = {tray.benches[panel] for panel in drawn}
        if len(places) != 1:
            raise ValueError('tail panels are not from one bench')
        return materialize(run, kind, dict(receipt, bench=places.pop()))
    if kind == 'tail':
        return materialize(run, kind, receipt)
    if kind != 'crate':
        raise ValueError('unknown witness kind')
    if not risk['qualified']:
        raise ValueError('estimated reference risk exceeds tray limit')
    return materialize(run, kind, dict(receipt, anchor=losses[tray.anchor],
                                       estimate=estimate(tray, table, losses),
                                       variance=risk['variance'], limit=tray.limit,
                                       qualified=risk['qualified']))


def available_witnesses(tray, run, risk, same_bench=None):
    anchor = tray.anchor in run['losses']
    drawn = (run['marked'] or {}).get('panels', [])
    complete = anchor and len(drawn) == 2 and all(item in run['losses'] for item in drawn)
    same = len({tray.benches[name] for name in drawn}) == 1
    eligibility = dict(anchor=anchor, tail=complete, crate=complete and risk['qualified'], bench_pair=complete and same)
    report = dict(issued=sorted(run['products']), eligible=eligibility, risk_table=risk['table'],
                  variance=risk['variance'], limit=tray.limit, qualified=risk['qualified'])
    if same_bench is not None:
        report['same_bench_fraction'] = same_bench
    return report
