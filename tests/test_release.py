import unittest

from glazeaudit.collection import assign_ticket, gather_many
from glazeaudit.release import (
    audit_products, available_witnesses, bundle_products, compare_witnesses, fetch_product,
    handoff, issue_provenance, pack, review_bundle, unpack, unpack_bundle, verify_product,
)
from support import fixtures, run_document


PASS = dict(qualified=True,variance='0',table='open')
FAIL = dict(qualified=False,variance='51',table='open')


class TestRelease(unittest.TestCase):
    def prepared(self, ticket=0):
        tray, table = fixtures()
        run = run_document()
        assign_ticket(run,table,ticket)
        values = dict(b=0,c=3,d=7)
        gather_many(run,tray.anchor,[dict(panel=panel,loss=values.get(panel,5))
                                     for panel in [tray.anchor,*run['marked']['panels']]])
        return tray, table, run

    def test_unqualified_crate_still_allows_independent_tail_witness(self):
        tray, table, run = self.prepared()
        with self.assertRaisesRegex(ValueError,'exceeds'):
            handoff(tray,run,'crate',table,FAIL)
        self.assertNotIn('crate',run['products'])
        tail = handoff(tray,run,'tail',table,FAIL)
        self.assertEqual(unpack(tail)['measurements'],dict(b=0,c=3))
        self.assertTrue(available_witnesses(tray,run,FAIL)['eligible']['bench_pair'])
        self.assertFalse(available_witnesses(tray,run,FAIL)['eligible']['crate'])

    def test_cross_bench_pair_cannot_become_same_bench_witness(self):
        tray, table, run = self.prepared(ticket=3)
        with self.assertRaisesRegex(ValueError,'one bench'):
            handoff(tray,run,'bench-pair',table,PASS)
        self.assertTrue(verify_product(handoff(tray,run,'crate',table,PASS),tray,run)['ok'])
        self.assertNotIn('bench-pair',run['products'])

    def test_issued_anchor_preserves_initial_origin_after_renewal(self):
        tray, table, run = self.prepared()
        old = handoff(tray,run,'anchor',table,PASS)
        run['current']='successor'
        self.assertEqual(handoff(tray,run,'anchor',table,PASS),old)
        self.assertEqual(fetch_product(run,'anchor'),old)
        self.assertEqual(issue_provenance(old)['table'],'open')
        self.assertTrue(verify_product(old,tray,run)['ok'])

    def test_good_checksum_alone_does_not_authorize_substituted_reading(self):
        tray, table, run = self.prepared()
        good = handoff(tray,run,'anchor',table,PASS)
        counterfeit = pack(dict(unpack(good),readout=0))
        self.assertEqual(compare_witnesses(good,counterfeit)['fields'],['readout'])
        self.assertEqual(verify_product(counterfeit,tray,run)['findings'],
                         ['different_witness_bytes','anchor_readout_mismatch'])
        with self.assertRaisesRegex(ValueError,'sealed tray'):
            unpack(good.replace(b'"readout":5',b'"readout":4'))

    def test_bundles_keep_identity_and_reject_duplicate_kind(self):
        tray, table, run = self.prepared()
        anchor = handoff(tray,run,'anchor',table,PASS)
        pair = handoff(tray,run,'bench-pair',table,PASS)
        raw = bundle_products(run,['anchor','bench-pair'])
        self.assertEqual(unpack_bundle(raw),[anchor,pair])
        self.assertTrue(review_bundle(raw,tray,run)['ok'])
        self.assertEqual(issue_provenance(pair)['legal_interval'],[0,3])
        with self.assertRaisesRegex(ValueError,'repeated'):
            unpack_bundle(anchor + anchor)
        with self.assertRaisesRegex(ValueError,'length'):
            unpack_bundle(raw[:-1])

    def test_broken_stored_material_is_visible_in_audit(self):
        tray, table, run = self.prepared()
        handoff(tray,run,'anchor',table,PASS)
        handoff(tray,run,'tail',table,PASS)
        run['products']['anchor']='lost seal'
        review = audit_products(tray,run)
        self.assertFalse(review['ok'])
        self.assertEqual(review['witnesses'][0]['findings'],['broken_envelope'])
        self.assertTrue(review['witnesses'][1]['ok'])
