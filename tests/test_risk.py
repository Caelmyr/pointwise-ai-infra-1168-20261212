import unittest

from glazeaudit.lottery import load_table
from glazeaudit.risk import (
    absolute_error_profile, admissible_anchor, audit_reference_replay, compare_estimates, compare_risk,
    contribution_reconciliation, coverage_gap, estimate, estimator_view, evaluate,
    margin_from_limit, reference_path_summary, shift_risk,
)
from glazeaudit.specimens import validate_manifest
from support import fixtures, tray_document


class TestRisk(unittest.TestCase):
    def test_complete_coverage_has_certain_selection_and_no_risk(self):
        tray = tray_document()
        tray['panels'].pop()
        tray['limit'] = 0
        tray = validate_manifest(tray)
        table = load_table(dict(name='fixed',rows=[dict(pair=['b','c'],weight=4)]),tray.tail)
        risk = evaluate(tray,table)
        self.assertEqual(risk['marginals'],{'A0':'1','b':'1','c':'1'})
        self.assertEqual(risk['variance'],'0')
        self.assertTrue(risk['qualified'])
        self.assertEqual(risk['mean'],'6')

    def test_live_estimation_uses_measured_not_reference_values(self):
        tray, table = fixtures()
        values = {'A0':5,'b':4,'c':10}
        self.assertEqual(estimate(tray,table,values),'23')
        report = estimator_view(tray,table,values,['b','c'])
        self.assertTrue(report['complete'])
        self.assertEqual(report['measurements'][2]['chance'],'5/6')
        self.assertEqual(report['measurements'][2]['contribution'],'12')
        self.assertTrue(contribution_reconciliation('8', report['measurements'],'23')['tracks_displayed'])
        with self.assertRaisesRegex(ValueError,'unassigned'):
            estimator_view(tray,table,values,['b','d'])

    def test_reference_replay_has_exact_design_mean_and_bounded_chances(self):
        tray, table = fixtures()
        self.assertEqual(audit_reference_replay(tray,table),dict(population='8', replay_mean='8',
                                                               unbiased=True,distinct_totals=3,paths=3))
        path = reference_path_summary(tray,table,('b','c'))
        self.assertEqual(path['joint'],'1/2')
        self.assertEqual(path['total'],'39/5')
        self.assertEqual(path['squared_error'],'1/25')
        self.assertEqual(sum(int(row['tickets']) for row in absolute_error_profile(tray,table)),6)

    def test_threshold_ties_and_explicit_coverage_floor(self):
        self.assertTrue(margin_from_limit({'variance':'50'},50)['on_boundary'])
        self.assertFalse(margin_from_limit({'variance':'101/2'},50)['qualified'])
        tray, table = fixtures()
        self.assertEqual(coverage_gap(tray,table,'2/3')['undersupplied'],
                         [dict(panel='d',inclusion='1/2',shortfall='1/6')])
        with self.assertRaisesRegex(ValueError,'probability'):
            coverage_gap(tray,table,'5/4')

    def test_incomplete_measurement_preserves_zero_as_observed(self):
        tray, table = fixtures()
        before = estimator_view(tray,table,{'A0':0},['b','d'])
        after = estimator_view(tray,table,{'A0':0,'b':0},['b','d'])
        self.assertEqual(before['pending'],['b','d'])
        self.assertEqual(after['pending'],['d'])
        self.assertFalse(after['complete'])
        self.assertEqual(compare_estimates(before,after)['change'],'0')
        self.assertEqual(compare_estimates(before,after)['contributions'][0]['panel'],'b')
        self.assertEqual(admissible_anchor(tray,{'A0':0})['residual'],3)
        self.assertFalse(admissible_anchor(tray,{})['present'])

    def test_risk_views_keep_interval_and_mean_separate(self):
        tray, table = fixtures()
        view = shift_risk(tray,table)
        self.assertIn(['b','d'],view['low_paths'])
        self.assertIn(['c','d'],view['high_paths'])
        same = compare_risk(tray,table,table)
        self.assertTrue(same['same_marginals'])
        self.assertFalse(same['qualification_changed'])
