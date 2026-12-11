from fractions import Fraction

from ..specimens import rational
from .table import open_ticket


def table_ranges(table, offset=0, limit=50):
    if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= 200:
        raise ValueError('invalid table range page')
    cursor = 0
    page = []
    for i, (pair, weight) in enumerate(table.rows):
        end = cursor + weight
        if i >= offset:
            if len(page) == limit:
                return dict(rows=page, next=i, total=table.total)
            page.append(dict(pair=list(pair), start=cursor, stop=end, weight=weight))
        cursor = end
    return dict(rows=page, next=None, total=table.total)


def profile_table(table, benches):
    locations = {}
    same = 0
    for (left, right), weight in table.rows:
        a, b = sorted((benches[left], benches[right]))
        locations[(a, b)] = locations.get((a, b), 0) + weight
        same += weight if a == b else 0
    return dict(table=table.name, tickets=table.total, distinct_paths=len(table.rows),
                local_fraction=rational(Fraction(same, table.total)), bench_pairs=[
                    dict(benches=list(places), tickets=weight, chance=rational(Fraction(weight, table.total)))
                    for places, weight in sorted(locations.items())
                ])


def verify_draw(table, receipt):
    original = open_ticket(table, receipt['ticket'])
    fields = ('table', 'start', 'stop', 'panels', 'ticket')
    changed = [field for field in fields if original[field] != receipt.get(field)]
    return dict(ok=not changed, differences=changed, expected=original)


def pair_interval(table, left, right):
    requested = tuple(sorted((left, right)))
    cursor = 0
    for pair, mass in table.rows:
        if pair == requested:
            return dict(pair=list(pair), start=cursor, stop=cursor + mass, chance=rational(Fraction(mass, table.total)))
        cursor += mass
    return dict(pair=list(requested), start=None, stop=None, chance='0')


def compare_tables(old, new):
    changes = []
    a, b = old.masses(), new.masses()
    for panel in sorted(a.keys() | b.keys()):
        left, right = a.get(panel, Fraction()), b.get(panel, Fraction())
        if left != right:
            changes.append(dict(panel=panel, before=rational(left), after=rational(right)))
    s = {pair: Fraction(weight, old.total) for pair, weight in old.rows}
    t = {pair: Fraction(weight, new.total) for pair, weight in new.rows}
    paths = []
    for pair in sorted(s.keys() | t.keys()):
        left, right = s.get(pair, Fraction()), t.get(pair, Fraction())
        if left != right:
            paths.append(dict(pair=list(pair), before=rational(left), after=rational(right)))
    return dict(marginal_changes=changes, path_changes=paths)


def weighted_overlap(old, new):
    """Measure overlap in exact pair paths before an operator amends a table."""
    common = 0
    rows = dict(new.rows)
    for pair, weight in old.rows:
        if pair in rows:
            common += min(Fraction(weight, old.total), Fraction(rows[pair], new.total))
    return dict(shared_probability=rational(common), changed_probability=rational(1 - common),
                old_table=old.name, new_table=new.name)


def paths_by_panel(table, panel):
    p = table.masses().get(panel)
    if p is None:
        raise ValueError('panel has no lottery exposure')
    picked = []
    for pair, mass in table.rows:
        if panel not in pair:
            continue
        other = pair[1] if pair[0] == panel else pair[0]
        chance = Fraction(mass, table.total)
        picked.append(dict(partner=other, joint=rational(chance), conditional_partner=rational(chance / p)))
    return dict(panel=panel, marginal=rational(p), paths=picked)


def sorted_bench_paths(table, bench_of, *, shared):
    choices = []
    for pair, weight in table.rows:
        benches = [bench_of[panel] for panel in pair]
        if (benches[0] == benches[1]) is shared:
            choices.append(dict(panels=list(pair), benches=benches, tickets=weight))
    return choices
