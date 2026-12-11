from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import accumulate

from ..specimens import key


@dataclass(frozen=True)
class Table:
    name: str
    rows: tuple

    @property
    def total(self):
        return sum(weight for _, weight in self.rows)

    def masses(self):
        marginal = defaultdict(int)
        for pair, weight in self.rows:
            for panel in pair:
                marginal[panel] += weight
        return {panel: Fraction(weight, self.total) for panel, weight in sorted(marginal.items())}

    def dump(self):
        return dict(name=self.name, rows=[dict(pair=list(pair), weight=weight) for pair, weight in self.rows])


def load_table(raw, tail):
    totals = defaultdict(int)
    listed = set(tail)
    for row in raw['rows']:
        pair = tuple(sorted(map(key, row['pair'])))
        if len(pair) != 2 or pair[0] == pair[1] or set(pair) - listed:
            raise ValueError('rows must contain two distinct tail panels')
        weight = row['weight']
        if type(weight) is not int or not 1 <= weight <= 10**12:
            raise ValueError('invalid positive ticket weight')
        totals[pair] += weight
    if {name for pair in totals for name in pair} != listed:
        raise ValueError('each tail panel needs some tickets')
    return Table(key(raw['name']), tuple(sorted(totals.items())))


def open_ticket(table, ticket):
    if type(ticket) is not int or not 0 <= ticket < table.total:
        raise ValueError('ticket outside current table')
    lower = 0
    for (pair, _), upper in zip(table.rows, accumulate(weight for _, weight in table.rows)):
        if ticket < upper:
            return dict(ticket=ticket, start=lower, stop=upper, panels=list(pair), table=table.name)
        lower = upper
    raise RuntimeError('table total differs from its rows')


def validate_table(raw, tail):
    from ..specimens import verify_fields

    verify_fields(('name', 'rows'), raw, label='table')
    if not isinstance(raw['rows'], list) or not 1 <= len(raw['rows']) <= 4096:
        raise ValueError('table must have between 1 and 4096 rows')
    for row in raw['rows']:
        verify_fields(('pair', 'weight'), row, label='ticket row')
        if not isinstance(row['pair'], list) or len(row['pair']) != 2:
            raise ValueError('ticket rows require two panel names')
    return load_table(raw, tail)
