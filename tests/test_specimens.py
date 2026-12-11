import unittest

from glazeaudit.specimens import (
    anchor_card, bench_summary, decode_document, intake_summary, key, magnitude, reference_page,
    selected_panels, tray_changes, validate_labels, validate_manifest,
)
from support import fixtures, tray_document


class TestSpecimens(unittest.TestCase):
    def test_zero_and_negative_are_real_measurements(self):
        tray, _ = fixtures()
        self.assertEqual(magnitude(0), 0)
        self.assertEqual(intake_summary(tray)['references'], dict(zero=['b'], positive=['c','d'], negative=['A0']))
        self.assertEqual(anchor_card(tray)['reference'], -3)
        self.assertEqual(anchor_card(tray)['permitted_followup'], 3)
        for invalid in (True, 0.0, '0', 1000001):
            with self.assertRaisesRegex(ValueError, 'integer'):
                magnitude(invalid)

    def test_panels_and_benches_have_stable_labels(self):
        tray, _ = fixtures()
        reversed_rows = tray_document()
        reversed_rows['panels'].reverse()
        self.assertEqual(tray, validate_manifest(reversed_rows))
        self.assertEqual(selected_panels(tray, 'east'), [dict(id='b', bench='east', compulsory=False),
                                                       dict(id='c', bench='east', compulsory=False)])
        self.assertEqual(bench_summary(tray)[0], dict(bench='door', panels=['A0'], compulsory=True))
        self.assertEqual(key('002'), '002')
        self.assertNotEqual(key('0'), key('00'))

    def test_manifest_identifies_conflicting_panel_identity(self):
        source = tray_document()
        source['panels'][1]['id'] = source['anchor']
        with self.assertRaisesRegex(ValueError,'distinct'):
            validate_manifest(source)
        source = tray_document()
        source['anchor'] = 'elsewhere'
        with self.assertRaisesRegex(ValueError,'anchor'):
            validate_manifest(source)
        with self.assertRaisesRegex(ValueError,'unknown fields'):
            validate_manifest(dict(tray_document(), extra=True))

    def test_document_detects_repeated_key_even_in_nested_object(self):
        with self.assertRaisesRegex(ValueError,'duplicate key'):
            decode_document(b'{"panel":{"id":"a","id":"b"}}')
        with self.assertRaisesRegex(ValueError,'invalid data document'):
            decode_document(b'\xff')
        with self.assertRaisesRegex(ValueError,'exceeds intake'):
            decode_document(b' ' * (1024**2 + 1))
        with self.assertRaisesRegex(ValueError,'must be an object'):
            decode_document(b'[1]')

    def test_reference_cursor_preserves_old_value_and_order(self):
        tray, _ = fixtures()
        first = reference_page(tray, limit=2)
        tail = reference_page(tray, after=first['next'], limit=2)
        self.assertEqual([row['panel'] for row in first['rows'] + tail['rows']], ['A0','b','c','d'])
        self.assertIsNone(tail['next'])
        with self.assertRaisesRegex(ValueError,'unknown panel cursor'):
            reference_page(tray, after='absent')

    def test_manifest_comparison_keeps_zero_distinct_from_absence(self):
        prior, _ = fixtures()
        changed = tray_document()
        changed['panels'].pop(1)
        report = tray_changes(prior,validate_manifest(changed))
        self.assertEqual(report['changes'],[dict(panel='b',old_bench='east',new_bench=None,
                                                 old_reference=0,new_reference=None)])
        self.assertEqual(validate_labels(prior,['b','A0']),['b','A0'])
        with self.assertRaisesRegex(ValueError,'repeats'):
            validate_labels(prior,['b','b'])
