from fractions import Fraction

from ..specimens import rational


def design_outcomes(tray, table):
    """Exact Horvitz-Thompson total for every paired path with its ticket mass.

    A legal draw selects both panels of one paired path, so the joint inclusion
    structure matters: marginal frequencies alone cannot describe the design.
    Each outcome keeps the anchor at its original value and re-weights every
    observed tail panel by the inverse of its actual inclusion probability.
    """
    inclusion = table.masses()
    losses = tray.references
    anchor_term = losses[tray.anchor]
    outcomes = []
    for pair, weight in table.rows:
        total = anchor_term + sum(losses[panel] / inclusion[panel] for panel in pair)
        outcomes.append(dict(pair=list(pair), weight=weight, total=Fraction(total)))
    return outcomes


def evaluate(tray, table):
    """Reference design mean and variance over the finite lottery table."""
    inclusion = table.masses()
    outcomes = design_outcomes(tray, table)
    total_mass = sum(item['weight'] for item in outcomes)
    mean = sum(item['total'] * item['weight'] for item in outcomes) / total_mass
    variance = sum((item['total'] - mean) ** 2 * item['weight'] for item in outcomes) / total_mass
    return dict(marginals={tray.anchor: '1', **{panel: rational(chance) for panel, chance in inclusion.items()}},
                mean=rational(mean), variance=rational(variance), qualified=variance <= tray.limit,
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
