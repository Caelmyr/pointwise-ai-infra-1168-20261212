from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from ..collection import compare_progress
from ..release import unpack
from ..risk import compare_estimates
from .service import action


def everyday():
    return dict(name='daily', anchor='preflight', limit=0, panels=[
        dict(id='preflight', bench='door', reference=3),
        dict(id='a', bench='blue', reference=2),
        dict(id='b', bench='blue', reference=0),
    ])


def demonstration(path, *, fault=False):
    action(path, 'intake', document=everyday())
    table = dict(name='routine', rows=[dict(pair=['a', 'b'], weight=3)])
    action(path, 'install', document=table)
    action(path, 'begin')
    action(path, 'measure', panel='preflight', loss=5)
    anchor = action(path, 'deliver', kind='anchor')
    first_progress = action(path, 'status')
    first_estimate = action(path, 'estimate')
    if fault:
        try:
            action(path, 'draw', ticket=3)
        except ValueError as exc:
            refused = str(exc)
        else:
            raise RuntimeError('invalid sample was drawn')
    else:
        refused = None
    draw = action(path, 'draw', ticket=1)
    action(path, 'batch', rows=[dict(panel='a', loss=8), dict(panel='b', loss=0)])
    crate = action(path, 'deliver', kind='crate')
    batch = action(path, 'bundle', kinds=['anchor', 'crate'])
    verified = action(path, 'verify-bundle', raw=batch)
    return dict(draw=draw, first=unpack(anchor), crate=unpack(crate), verified=verified,
                stable=compare_progress(first_progress, action(path, 'status')),
                live_delta=compare_estimates(first_estimate, action(path, 'estimate')), refused=refused)


def benchmark(rounds):
    if not 1 <= rounds <= 30:
        raise ValueError('benchmark rounds must be in [1,30]')
    tick = perf_counter()
    with TemporaryDirectory(prefix='glazeaudit-') as directory:
        for counter in range(rounds):
            witness = demonstration(Path(directory) / f'round-{counter}.json')
            if not witness['verified']['ok']:
                raise RuntimeError('benchmark got invalid witness')
    return dict(rounds=rounds, products=rounds*2, seconds=round(perf_counter()-tick, 6))
