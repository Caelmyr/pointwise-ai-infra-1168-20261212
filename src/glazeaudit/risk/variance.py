from fractions import Fraction

from ..specimens import rational


def evaluate(tray, table):
    """Original estimate from single-panel frequencies."""
    inclusion = table.masses()
    losses = tray.references
    expected = sum(losses.values())
    variance = sum((1 - chance) * losses[panel] ** 2 / chance for panel, chance in inclusion.items())
    return dict(marginals={tray.anchor: '1', **{panel: rational(chance) for panel, chance in inclusion.items()}},
                mean=rational(expected), variance=rational(variance), qualified=variance <= tray.limit,
                table=table.name)


def estimate(tray, table, measured):
    probabilities = table.masses()
    return rational(sum(Fraction(value) if panel == tray.anchor else Fraction(value) / probabilities[panel]
                        for panel, value in measured.items()))


def measured_contributions(tray, table, measured):
    probabilities = table.masses()
    rows = []
    for name, value in sorted(measured.items()):
        chance = Fraction(1) if name == tray.anchor else probabilities[name]
        rows.append(dict(panel=name, loss=value, chance=rational(chance), contribution=rational(value / chance)))
    return rows


def estimator_view(tray, table, measured, assigned):
    expected = {tray.anchor, *assigned}
    if set(measured) - expected:
        raise ValueError('unassigned panel found in live estimate')
    labels = sorted(expected - measured.keys())
    return dict(pending=labels, complete=len(assigned) == 2 and not labels,
                partial_total=estimate(tray, table, measured), measurements=measured_contributions(tray, table, measured))


def margin_from_limit(assessment, threshold):
    value = Fraction(assessment['variance'])
    if value < 0:
        raise ValueError('variance cannot be negative')
    distance = threshold - value
    return dict(variance=rational(value), limit=threshold, headroom=rational(distance),
                qualified=distance >= 0, on_boundary=distance == 0)


def contribution_reconciliation(expectation, readings, displayed):
    total = sum(Fraction(row['contribution']) for row in readings)
    expected = Fraction(expectation)
    result = Fraction(displayed)
    return dict(total=rational(total), shown=rational(result), tracks_displayed=total == result,
                delta_from_reference=rational(total - expected))


def compare_estimates(before, after):
    prior = {row['panel']: row for row in before['measurements']}
    found = {row['panel']: row for row in after['measurements']}
    contributions = []
    for p in sorted(prior.keys() | found.keys()):
        a, b = prior.get(p), found.get(p)
        if a != b:
            contributions.append(dict(panel=p, prior=a, current=b))
    shift = Fraction(after['partial_total']) - Fraction(before['partial_total'])
    return dict(change=rational(shift), contributions=contributions)


def anchor_residual(tray, measured):
    if tray.anchor not in measured:
        return dict(present=False, loss=None, residual=None)
    observed = measured[tray.anchor]
    return dict(present=True, loss=observed, residual=observed - tray.references[tray.anchor])


def admissible_anchor(tray, measured):
    state = anchor_residual(tray, measured)
    return dict(state, reference=tray.references[tray.anchor], panel=tray.anchor)
