"""Reference design variance, default begin policy and finite-table gating.

These tests pin the repaired flow on the self-check tray:

    anchor:5  b:0  e:0  c:10  d:10   (b,e share bench B; c,d share bench C)
    crate limit = 100

Every listed table gives each tail panel the same marginal chance (1/2), but
the paired design has different real variance:

    split  (bc bd ce de) -> variance 0    -> crate passes
    twin   (be cd)       -> variance 400  -> crate fails, same-bench certain
    mixed  (bc be cd de) -> variance 200  -> crate fails after the amend
"""
import unittest
from fractions import Fraction

from glazeaudit.lottery import load_table
from glazeaudit.risk import (
    BEGIN_POLICY, choose_risk_table, design_outcomes, evaluate, same_bench_fraction, table_candidates,
)
from glazeaudit.specimens import rational, validate_manifest
from support import fixtures


def selfcheck_tray():
    return validate_manifest(dict(name='selfcheck', anchor='anchor', limit=100, panels=[
        dict(id='anchor', bench='door', reference=5),
        dict(id='b', bench='B', reference=0),
        dict(id='e', bench='B', reference=0),
        dict(id='c', bench='C', reference=10),
        dict(id='d', bench='C', reference=10),
    ]))


def named_table(tray, name, pairs):
    return load_table(dict(name=name, rows=[dict(pair=list(pair), weight=1) for pair in pairs]), tray.tail)


SPLIT_PAIRS = [('b', 'c'), ('b', 'd'), ('c', 'e'), ('d', 'e')]
TWIN_PAIRS = [('b', 'e'), ('c', 'd')]
MIXED_PAIRS = [('b', 'c'), ('b', 'e'), ('c', 'd'), ('d', 'e')]


class TestDesignVariance(unittest.TestCase):
    def setUp(self):
        self.tray = selfcheck_tray()

    def assess(self, name, pairs):
        return evaluate(self.tray, named_table(self.tray, name, pairs))

    def test_equal_marginals_do_not_mean_equal_design_risk(self):
        split, twin, mixed = (self.assess('split', SPLIT_PAIRS),
                              self.assess('twin', TWIN_PAIRS),
                              self.assess('mixed', MIXED_PAIRS))
        # The defect under repair: identical marginal tables were rated alike.
        marginals = dict(anchor='1', b='1/2', c='1/2', d='1/2', e='1/2')
        for report in (split, twin, mixed):
            self.assertEqual(report['marginals'], marginals)
            self.assertEqual(report['mean'], '25')
        self.assertEqual(split['variance'], '0')
        self.assertTrue(split['qualified'])
        self.assertEqual(twin['variance'], '400')
        self.assertFalse(twin['qualified'])
        self.assertEqual(mixed['variance'], '200')
        self.assertFalse(mixed['qualified'])

    def test_limit_equality_is_admissible(self):
        from dataclasses import replace

        strict = replace(self.tray, limit=0)
        self.assertTrue(evaluate(strict, named_table(strict, 'split', SPLIT_PAIRS))['qualified'])
        boundary = replace(self.tray, limit=400)
        self.assertTrue(evaluate(boundary, named_table(boundary, 'twin', TWIN_PAIRS))['qualified'])
        self.assertFalse(evaluate(strict, named_table(strict, 'twin', TWIN_PAIRS))['qualified'])

    def test_outcomes_are_exact_rationals_and_weighted(self):
        table = load_table(dict(name='weighted', rows=[
            dict(pair=['b', 'c'], weight=2), dict(pair=['b', 'd'], weight=1),
            dict(pair=['c', 'e'], weight=1), dict(pair=['d', 'e'], weight=1)]), self.tray.tail)
        outcomes = design_outcomes(self.tray, table)
        self.assertEqual([row['weight'] for row in outcomes], [2, 1, 1, 1])
        self.assertTrue(all(type(row['total']) is Fraction for row in outcomes))
        report = evaluate(self.tray, table)
        self.assertEqual(report['mean'], '25')
        self.assertEqual(report['variance'], '50/3')
        # Reweighting the same paths moves the variance without changing the mean.
        other = load_table(dict(name='other', rows=[
            dict(pair=['b', 'c'], weight=1), dict(pair=['c', 'd'], weight=2),
            dict(pair=['b', 'e'], weight=1), dict(pair=['d', 'e'], weight=1)]), self.tray.tail)
        self.assertEqual(evaluate(self.tray, other)['variance'], rational(Fraction(1400, 9)))

    def test_design_formula_matches_horvitz_thompson_structure(self):
        # On the existing fixture the corrected enumeration must stay exact and
        # keep the reference population as the design mean.
        tray, table = fixtures()
        report = evaluate(tray, table)
        self.assertEqual(report['mean'], str(sum(tray.references.values())))
        self.assertGreater(Fraction(report['variance']), 0)

    def test_same_bench_chance_is_the_joint_pair_mass(self):
        split = named_table(self.tray, 'split', SPLIT_PAIRS)
        twin = named_table(self.tray, 'twin', TWIN_PAIRS)
        mixed = named_table(self.tray, 'mixed', MIXED_PAIRS)
        self.assertEqual(same_bench_fraction(split, self.tray.benches), Fraction(0))
        self.assertEqual(same_bench_fraction(twin, self.tray.benches), Fraction(1))
        self.assertEqual(same_bench_fraction(mixed, self.tray.benches), Fraction(1, 2))


class TestBeginPolicy(unittest.TestCase):
    def setUp(self):
        self.tray = selfcheck_tray()
        self.tables = [named_table(self.tray, name, pairs)
                       for name, pairs in (('twin', TWIN_PAIRS), ('split', SPLIT_PAIRS),
                                           ('mixed', MIXED_PAIRS))]

    def test_default_begin_prefers_lowest_reference_variance(self):
        decision = choose_risk_table(self.tray, self.tables)
        self.assertEqual(decision['policy'], BEGIN_POLICY)
        self.assertEqual(decision['table'], 'split')
        self.assertEqual(decision['variance'], '0')
        self.assertTrue(decision['qualified'])
        # The bench station's preference is visible but never overrides risk.
        by_name = {row['table']: row for row in decision['candidates']}
        self.assertEqual(by_name['twin']['same_bench_fraction'], '1')
        self.assertEqual(by_name['split']['same_bench_fraction'], '0')

    def test_variance_tie_breaks_on_table_name(self):
        equal = [named_table(self.tray, 'zeta', TWIN_PAIRS),
                 named_table(self.tray, 'alpha', TWIN_PAIRS)]
        self.assertEqual(choose_risk_table(self.tray, equal)['table'], 'alpha')
        rows = table_candidates(self.tray, equal)
        self.assertEqual([row['table'] for row in rows], ['alpha', 'zeta'])

    def test_empty_table_set_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'install a table first'):
            choose_risk_table(self.tray, [])


if __name__ == '__main__':
    unittest.main()
