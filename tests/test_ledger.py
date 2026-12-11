from concurrent.futures import ThreadPoolExecutor
import json
import unittest

from glazeaudit.ledger import (
    amendment_page, artifact_storage, check_links, diff_snapshot, export_state, inventory,
    lookup_amendment, phase_snapshot, read_snapshot, seal, station_file, table_digest,
)
from support import frozen_copy, run_document, table_document, temporary_file, tray_document


class TestLedger(unittest.TestCase):
    def setUp(self):
        self.path = temporary_file(self)

    def test_archived_envelope_round_trips_after_reopening(self):
        with station_file(self.path, writing=True) as ledger:
            ledger['tray'] = tray_document()
            ledger['tables']['open'] = table_document()
        archived = export_state(self.path)
        self.assertTrue(archived.endswith(b'\n'))
        self.assertEqual(json.loads(archived), read_snapshot(self.path))
        found = inventory(read_snapshot(self.path))
        self.assertEqual(found['tables'][0]['fingerprint'], table_digest(read_snapshot(self.path),'open')['hash'])
        self.assertNotEqual(found['tables'][0]['fingerprint'],found['digest'])

    def test_writes_rollback_on_fault(self):
        with station_file(self.path, writing=True) as ledger:
            ledger['tray'] = tray_document()
        previous = self.path.read_bytes()
        with self.assertRaisesRegex(RuntimeError,'lost power'):
            with station_file(self.path, writing=True) as ledger:
                ledger['tables']['open'] = table_document()
                raise RuntimeError('lost power')
        self.assertEqual(self.path.read_bytes(),previous)
        with station_file(self.path) as ledger:
            self.assertEqual(ledger['tables'],{})

    def test_overlapping_read_modify_write_keeps_each_registration(self):
        def write(name):
            with station_file(self.path, writing=True) as ledger:
                ledger['tables'][name] = table_document(name)
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(write,['t0','t1','t2']))
        self.assertEqual(set(read_snapshot(self.path)['tables']),{'t0','t1','t2'})

    def test_link_audit_catches_broken_amendment_and_wrong_table(self):
        ledger = dict(version=1,tray=tray_document(),tables={'open':table_document()},run=run_document())
        self.assertEqual(check_links(ledger),[])
        ledger['run']['amendments'] = [dict(previous='wrong',successor='new')]
        ledger['run']['marked'] = dict(table='retired',panels=['b','b'])
        ledger['run']['losses']['d']=3
        self.assertEqual(set(check_links(ledger)),{'draw_table_differs_from_working_table','measurements_outside_draw',
                                                     'duplicate_panel_in_draw','amendment_chain_break','amendment_head_mismatch'})

    def test_snapshots_distinguish_amendments_from_consumed_tail(self):
        state = dict(version=1,tray=tray_document(),tables={'open':table_document()},run=run_document())
        updated = frozen_copy(state)
        updated['tables']['new'] = table_document('new')
        updated['run']['current'] = 'new'
        updated['run']['amendments'].append(dict(previous='open',successor='new'))
        delta = diff_snapshot(state,updated)
        self.assertEqual(delta['new_tables'],['new'])
        self.assertIsNone(phase_snapshot(updated)['ticket'])
        self.assertEqual(amendment_page(updated['run'])['rows'][0],lookup_amendment(updated['run'],1))
        self.assertIsNone(amendment_page(updated['run'])['next'])

    def test_witness_inventory_hashes_material_and_version_guard(self):
        run = run_document()
        run['products']['anchor'] = 'ABC\n'
        entries = artifact_storage(run)
        self.assertEqual(entries['total_octets'],4)
        self.assertEqual(len(entries['entries'][0]['digest']),64)
        self.assertEqual(seal(dict(a=1,b=2)),seal(dict(b=2,a=1)))
        self.path.write_text('{"version":7,"tray":null,"tables":{},"run":null}')
        with self.assertRaisesRegex(ValueError,'version'):
            read_snapshot(self.path)
