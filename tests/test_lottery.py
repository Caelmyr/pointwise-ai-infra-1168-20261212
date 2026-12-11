from fractions import Fraction
import unittest

from glazeaudit.lottery import (
    compare_tables, load_table, open_ticket, pair_interval, paths_by_panel, profile_table,
    sorted_bench_paths, table_ranges, validate_table, verify_draw, weighted_overlap,
)
from support import fixtures, table_document


class TestLottery(unittest.TestCase):
    def test_weights_canonicalize_split_duplicate_rows(self):
        tray, table = fixtures()
        doc = table_document()
        doc['rows'][-1]['weight'] = 2
        doc['rows'][1]['weight'] = 2
        doc['rows'].append(dict(pair=['b','c'],weight=1))
        doc['rows'].reverse()
        options = validate_table(doc,tray.tail)
        self.assertEqual(options.masses()['c'],Fraction(5,7))
        self.assertEqual(options.dump()['rows'][0],dict(pair=['b','c'],weight=3))
        self.assertNotEqual(table.total,options.total)
        equivalent = dict(doc,rows=[dict(row,weight=1) if row['pair']==['d','b'] else row for row in doc['rows']])
        self.assertEqual(table.dump(),validate_table(equivalent,tray.tail).dump())

    def test_ticket_is_half_open_and_handles_large_masses(self):
        tray, _ = fixtures()
        doc = table_document()
        doc['rows'][1]['weight'] = 10**12
        table = validate_table(doc,tray.tail)
        self.assertEqual(open_ticket(table,10**12-1)['panels'],['b','c'])
        self.assertEqual(open_ticket(table,10**12)['panels'],['b','d'])
        self.assertEqual(open_ticket(table,10**12+2)['panels'],['c','d'])
        for ticket in (-1,True,table.total):
            with self.assertRaisesRegex(ValueError,'outside'):
                open_ticket(table,ticket)

    def test_table_cannot_invent_an_unobserved_tail_candidate(self):
        tray, _ = fixtures()
        with self.assertRaisesRegex(ValueError,'each tail'):
            load_table(dict(name='x',rows=[dict(pair=['b','c'],weight=2)]),tray.tail)
        with self.assertRaisesRegex(ValueError,'two distinct'):
            load_table(dict(name='x',rows=[dict(pair=['A0','c'],weight=2)]),tray.tail)
        with self.assertRaisesRegex(ValueError,'positive ticket'):
            load_table(dict(name='x',rows=[dict(pair=['b','c'],weight=False)]),tray.tail)

    def test_preflight_draw_receipt_is_reconstructed(self):
        _, table = fixtures()
        received = open_ticket(table,4)
        self.assertTrue(verify_draw(table,received)['ok'])
        corrupted = verify_draw(table,dict(received,panels=['b','c'],stop=3))
        self.assertEqual(corrupted['differences'],['stop','panels'])
        self.assertEqual(corrupted['expected']['panels'],['c','d'])
        self.assertEqual(pair_interval(table,'b','d'),dict(pair=['b','d'],start=3,stop=4,chance='1/6'))

    def test_bench_and_partner_reports_preserve_joint_mass(self):
        tray, table = fixtures()
        view = profile_table(table,tray.benches)
        self.assertEqual(view['local_fraction'],'1/2')
        self.assertEqual(sorted_bench_paths(table,tray.benches,shared=True)[0]['panels'],['b','c'])
        partners = paths_by_panel(table,'b')
        self.assertEqual(partners['marginal'],'2/3')
        self.assertEqual([row['conditional_partner'] for row in partners['paths']],['3/4','1/4'])

    def test_pages_and_zero_ticket_intersections(self):
        tray, table = fixtures()
        one = table_ranges(table,limit=1)
        rest = table_ranges(table,offset=one['next'],limit=2)
        self.assertEqual([row['start'] for row in one['rows']+rest['rows']],[0,3,4])
        self.assertIsNone(rest['next'])
        alt = load_table(dict(name='aux',rows=[dict(pair=['b','d'],weight=1),dict(pair=['c','d'],weight=2)]),tray.tail)
        view = compare_tables(table,alt)
        self.assertTrue(view['marginal_changes'])
        self.assertIn(dict(pair=['b','c'],before='1/2',after='0'),view['path_changes'])
        self.assertEqual(weighted_overlap(table,alt)['shared_probability'],'1/2')
