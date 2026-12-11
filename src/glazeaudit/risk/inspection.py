"""Operator comparisons of independent coverage and reference replay."""
from fractions import Fraction

from ..specimens import rational
from .variance import design_outcomes, estimate, evaluate, margin_from_limit


# Default `begin` policy: the crate station prefers the lowest reference
# design risk. Tables are ranked by exact design variance, then by name in
# lexicographic order on an exact tie. The same-bench double chance is reported
# alongside, but risk is the primary key.
BEGIN_POLICY = 'reference-variance'


def same_bench_fraction(table, benches):
    """Probability that one draw locks both tail panels on a single bench."""
    local = sum(weight for (left, right), weight in table.rows
                if benches[left] == benches[right])
    return Fraction(local, table.total)


def table_candidates(tray, tables):
    """Rank every installed table for the default begin selection."""
    rows = []
    for table in sorted(tables, key=lambda option: option.name):
        assessment = evaluate(tray, table)
        rows.append(dict(table=table.name, variance=Fraction(assessment['variance']),
                         qualified=assessment['qualified'],
                         same_bench_fraction=rational(same_bench_fraction(table, tray.benches))))
    return rows


def choose_risk_table(tray, tables):
    """Pick the begin table: minimum reference variance, name tie-break."""
    if not tables:
        raise ValueError('install a table first')
    candidates = table_candidates(tray, tables)
    selected = min(candidates, key=lambda row: (row['variance'], row['table']))
    return dict(policy=BEGIN_POLICY, table=selected['table'],
                variance=rational(selected['variance']), qualified=selected['qualified'],
                same_bench_fraction=selected['same_bench_fraction'], candidates=[
                    dict(row, variance=rational(row['variance'])) for row in candidates])


def risk_rows(tray, tables):
    rows = []
    for table in sorted(tables, key=lambda option: option.name):
        assessment = evaluate(tray, table)
        rows.append(dict(table=table.name, mean=assessment['mean'], **margin_from_limit(assessment, tray.limit)))
    return rows


def compare_risk(tray, before, after):
    old, new = evaluate(tray, before), evaluate(tray, after)
    difference = Fraction(new['variance']) - Fraction(old['variance'])
    return dict(before=old, after=new, variance_change=rational(difference),
                same_marginals=old['marginals'] == new['marginals'],
                qualification_changed=old['qualified'] != new['qualified'])


def replay_reference(tray, table, selected):
    """Rebuild what the live estimator sees for a particular archived lottery path."""
    pair = tuple(sorted(selected))
    if not any(pair == row for row, _ in table.rows):
        raise ValueError('two panels do not form a path in this table')
    measurements = {label: tray.references[label] for label in (tray.anchor, *pair)}
    reported = Fraction(estimate(tray, table, measurements))
    expected = sum(tray.references.values())
    return dict(table=table.name, pair=list(pair), total=rational(reported), target=rational(expected),
                difference=rational(reported - expected))


def exposure_range(tray, table):
    minimum, maximum = None, None
    lowest, highest = [], []
    for pair, _ in table.rows:
        view = replay_reference(tray, table, pair)
        point = Fraction(view['total'])
        if minimum is None or point < minimum:
            minimum, lowest = point, [list(pair)]
        elif point == minimum:
            lowest.append(list(pair))
        if maximum is None or point > maximum:
            maximum, highest = point, [list(pair)]
        elif point == maximum:
            highest.append(list(pair))
    return dict(minimum=rational(minimum), maximum=rational(maximum), low_paths=lowest, high_paths=highest)


def shift_risk(tray, table, baseline_name=None):
    review = evaluate(tray, table)
    limits = margin_from_limit(review, tray.limit)
    swing = exposure_range(tray, table)
    spread = Fraction(swing['maximum']) - Fraction(swing['minimum'])
    return dict(table=table.name, baseline=baseline_name, limits=limits, reference_spread=rational(spread), **swing)


def absolute_error_profile(tray, table):
    """Historical replay histogram for absolute error of the estimated total."""
    counts = {}
    for pair, weight in table.rows:
        error = abs(Fraction(replay_reference(tray, table, pair)['difference']))
        counts[error] = counts.get(error, 0) + weight
    return [dict(error=rational(error), tickets=count, probability=rational(Fraction(count, table.total)))
            for error, count in sorted(counts.items())]


def coverage_gap(tray, table, minimum):
    floor = Fraction(minimum)
    if not 0 <= floor <= 1:
        raise ValueError('coverage floor must be a probability')
    p = table.masses()
    rows = []
    for panel in tray.tail:
        weight = p[panel]
        if weight < floor:
            rows.append(dict(panel=panel, inclusion=rational(weight), shortfall=rational(floor - weight)))
    return dict(floor=rational(floor), undersupplied=rows)


def audit_reference_replay(tray, table):
    """Check that operator replay preserves the finite population reference total."""
    bins = [dict(replay_reference(tray, table, pair), weight=weight) for pair, weight in table.rows]
    weighted = sum(Fraction(view['total']) * view['weight'] for view in bins)
    expected = Fraction(sum(tray.references.values()))
    observed = weighted / table.total
    return dict(population=rational(expected), replay_mean=rational(observed), unbiased=observed == expected,
                distinct_totals=len({view['total'] for view in bins}), paths=len(bins))


def reference_path_summary(tray, table, pair):
    report = replay_reference(tray, table, pair)
    probability = next(Fraction(weight, table.total) for labels, weight in table.rows if list(labels) == report['pair'])
    error = Fraction(report['difference'])
    return dict(report, joint=rational(probability), absolute_error=rational(abs(error)),
                squared_error=rational(error * error))
