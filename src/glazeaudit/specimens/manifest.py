from dataclasses import dataclass
from fractions import Fraction
import re


KEY = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,31}\Z')


def key(value):
    if not isinstance(value, str) or not KEY.fullmatch(value):
        raise ValueError(f'invalid key: {value!r}')
    return value


def magnitude(raw):
    if type(raw) is not int or not -1000000 <= raw <= 1000000:
        raise ValueError('loss must be an integer between -1000000 and 1000000')
    return raw


def rational(value):
    return str(Fraction(value))


@dataclass(frozen=True)
class Panel:
    id: str
    bench: str
    reference: int


@dataclass(frozen=True)
class Tray:
    name: str
    anchor: str
    panels: tuple[Panel, ...]
    limit: int

    @property
    def tail(self):
        return tuple(panel.id for panel in self.panels if panel.id != self.anchor)

    @property
    def references(self):
        return {panel.id: panel.reference for panel in self.panels}

    @property
    def benches(self):
        return {panel.id: panel.bench for panel in self.panels}

    def export(self):
        return dict(name=self.name, anchor=self.anchor, limit=self.limit,
                    panels=[dict(id=p.id, bench=p.bench, reference=p.reference) for p in self.panels])


def parse_tray(raw):
    name, anchor = key(raw['name']), key(raw['anchor'])
    limit = raw['limit']
    panels = tuple(sorted((Panel(key(row['id']), key(row['bench']), magnitude(row['reference']))
                           for row in raw['panels']), key=lambda item: item.id))
    labels = {item.id for item in panels}
    if not 3 <= len(panels) <= 33 or len(labels) != len(panels) or anchor not in labels:
        raise ValueError('tray needs one anchor and 2 to 32 distinct tail panels')
    if type(limit) is not int or not 0 <= limit <= 10**15:
        raise ValueError('invalid risk limit')
    return Tray(name, anchor, panels, limit)


def selected_panels(tray, selected=None):
    """Expose specimen identities without exposing the full reference register."""
    if selected is not None:
        key(selected)
        if selected not in tray.benches.values():
            raise ValueError('unknown specimen bench')
    return [dict(id=panel.id, bench=panel.bench, compulsory=panel.id == tray.anchor)
            for panel in tray.panels if selected is None or panel.bench == selected]


def bench_summary(tray):
    bench = {}
    for panel in tray.panels:
        values = bench.setdefault(panel.bench, [])
        values.append(panel.id)
    return [dict(bench=name, panels=values, compulsory=tray.anchor in values)
            for name, values in sorted(bench.items())]


def tray_changes(older, newer):
    """Compare archived reference manifests by identity."""
    after = {panel.id: panel for panel in newer.panels}
    prior = {panel.id: panel for panel in older.panels}
    changed = []
    for item in sorted(after.keys() | prior.keys()):
        a, b = prior.get(item), after.get(item)
        if a == b:
            continue
        changed.append(dict(panel=item, old_bench=a.bench if a else None, new_bench=b.bench if b else None,
                            old_reference=a.reference if a else None, new_reference=b.reference if b else None))
    return dict(fields=dict(anchor=[older.anchor, newer.anchor], limit=[older.limit, newer.limit]), changes=changed)


def anchor_card(tray):
    a = next(panel for panel in tray.panels if panel.id == tray.anchor)
    return dict(tray=tray.name, anchor=a.id, bench=a.bench, reference=a.reference,
                permitted_followup=len(tray.tail))


def reference_page(tray, after=None, limit=16):
    if after is not None:
        key(after)
        if after not in tray.references:
            raise ValueError('unknown panel cursor')
    if type(limit) is not int or not 1 <= limit <= 32:
        raise ValueError('invalid reference page size')
    rows = [dict(panel=p.id, bench=p.bench, reference=p.reference) for p in tray.panels
            if after is None or p.id > after]
    return dict(rows=rows[:limit], next=rows[limit - 1]['panel'] if len(rows) > limit else None)
