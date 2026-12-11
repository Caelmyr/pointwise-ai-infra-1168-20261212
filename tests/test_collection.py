import unittest

from glazeaudit.collection import (
    amend_after_anchor, assign_ticket, audit_measurements, can_amend, collection_status,
    compare_progress, gather, gather_many, ledger_loss, missing_by_bench, next_operation,
    peek_assignment, split_measurements, start_round, table_continuity,
)
from support import fixtures, run_document, tray_document


class TestCollection(unittest.TestCase):
    def test_anchor_and_draw_are_distinct_progress_stages(self):
        tray, table = fixtures()
        data = dict(tray=tray_document(),run=None)
        start_round(data,table.name,dict(qualified=True))
        run = data['run']
        self.assertEqual(next_operation(run,tray.anchor),dict(operation='measure',panels=['A0']))
        self.assertFalse(can_amend(run)['allowed'])
        gather(run,tray.anchor,'A0',0)
        self.assertEqual(next_operation(run,tray.anchor),dict(operation='deliver',witness='anchor'))
        self.assertEqual(ledger_loss(run,'A0')['loss'],0)
        run['products']['anchor'] = 'issued'
        self.assertEqual(next_operation(run,tray.anchor)['operation'],'draw')

    def test_amendment_retains_the_initial_origin_and_locks_on_draw(self):
        tray, table = fixtures()
        run = run_document()
        with self.assertRaisesRegex(ValueError,'not-issued'):
            amend_after_anchor(run,'other')
        run['products']['anchor'] = 'receipt'
        self.assertFalse(amend_after_anchor(run,'open')['changed'])
        self.assertTrue(amend_after_anchor(run,'other')['changed'])
        self.assertEqual(table_continuity(run)['trail'],['open','other'])
        self.assertEqual(table_continuity(run)['anchor_origin'],'open')
        assign_ticket(run,table,1)
        with self.assertRaisesRegex(ValueError,'sealed-draw'):
            amend_after_anchor(run,'open')
        self.assertFalse(table_continuity(run)['draw_matches'])

    def test_duplicate_ticket_does_not_change_assignment(self):
        _, table = fixtures()
        run = run_document()
        first = assign_ticket(run,table,2)
        self.assertEqual(assign_ticket(run,table,2),first)
        with self.assertRaisesRegex(ValueError,'already fixed'):
            assign_ticket(run,table,3)
        self.assertEqual(peek_assignment(run,'c'),dict(panel='c',scheduled=True,position=1))
        self.assertFalse(peek_assignment(run,'d')['scheduled'])

    def test_batch_measurement_reverts_partially_valid_update(self):
        tray, table = fixtures()
        run = run_document()
        assign_ticket(run,table,0)
        with self.assertRaisesRegex(ValueError,'drawn panels'):
            gather_many(run,tray.anchor,[dict(panel='b',loss=2),dict(panel='d',loss=1)])
        self.assertEqual(run['losses'],{})
        result = gather_many(run,tray.anchor,[dict(panel='b',loss=2),dict(panel='c',loss=0)])
        self.assertEqual(result[-1],dict(id='c',loss=0))
        with self.assertRaisesRegex(ValueError,'another loss'):
            gather(run,tray.anchor,'c',9)

    def test_visibility_retains_measured_zero_and_missing_tail(self):
        tray, table = fixtures()
        run = run_document()
        assign_ticket(run,table,3)
        gather(run,tray.anchor,'A0',0)
        before = collection_status(run,tray.anchor)
        self.assertEqual(missing_by_bench(run,tray),[dict(bench='east',panels=['b']),dict(bench='west',panels=['d'])])
        gather(run,tray.anchor,'b',0)
        self.assertEqual(split_measurements(run,tray.anchor),dict(anchor=0,tail={'b':0,'d':None}))
        self.assertTrue(compare_progress(before,collection_status(run,tray.anchor))['immutable'])
        self.assertEqual(compare_progress(before,collection_status(run,tray.anchor))['added'],[dict(panel='b',loss=0)])

    def test_audit_reconstructs_real_draw_and_reports_invalid_extras(self):
        tray, table = fixtures()
        run = run_document()
        assign_ticket(run,table,0)
        gather_many(run,tray.anchor,[dict(panel='b',loss=1),dict(panel='c',loss=2),dict(panel='A0',loss=0)])
        self.assertTrue(audit_measurements(run,tray,table)['complete'])
        run['losses']['d'] = 1.25
        audit = audit_measurements(run,tray,table)
        self.assertFalse(audit['ok'])
        self.assertEqual(audit['unexpected'],['d'])
        self.assertEqual(audit['invalid_values'],['d'])


    def test_unissued_tail_cannot_appear_as_valid_earlier_measurement(self):
        tray, table = fixtures()
        run = run_document()
        run['losses'].update(A0=3, b=0)
        reviewed = audit_measurements(run, tray, table)
        self.assertIsNone(reviewed['draw'])
        self.assertFalse(reviewed['ok'])
        self.assertEqual(reviewed['unexpected'], ['b'])
