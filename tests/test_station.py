import json
import os
import subprocess
import sys
from threading import Thread
import unittest
from urllib.request import urlopen

from glazeaudit.release import unpack
from glazeaudit.station import action, benchmark, demonstration, server_for
from glazeaudit.station.http import request
from support import table_document, temporary_file, tray_document


class TestStation(unittest.TestCase):
    def setUp(self):
        self.path = temporary_file(self)

    def use(self, operation, **options):
        return action(self.path,operation,**options)

    def installed(self):
        self.use('intake',document=tray_document())
        self.use('install',document=table_document())

    def test_normal_cli_reopens_draw_and_anchor_across_processes(self):
        self.installed()
        self.use('begin')
        self.use('measure',panel='A0',loss=0)
        cli = [sys.executable,'-m','glazeaudit','--state',str(self.path)]
        env = dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
        anchor = subprocess.run([*cli,'deliver','anchor'],check=True,capture_output=True,env=env).stdout
        self.assertEqual(unpack(anchor)['readout'],0)
        read = subprocess.run([*cli,'read','anchor'],check=True,capture_output=True,env=env).stdout
        self.assertEqual(read,anchor)
        self.assertEqual(self.use('draw',ticket=0)['panels'],['b','c'])

    def test_actual_http_returns_signed_bytes_and_health(self):
        outcome = demonstration(self.path)
        self.assertTrue(outcome['verified']['ok'])
        with server_for(self.path,'127.0.0.1',0) as server:
            worker=Thread(target=server.serve_forever,kwargs=dict(poll_interval=0.02),daemon=True)
            worker.start()
            port=server.server_address[1]
            try:
                with urlopen(f'http://127.0.0.1:{port}/read?kind=crate',timeout=2) as reader:
                    self.assertEqual(reader.headers['Content-Type'],'application/octet-stream')
                    self.assertEqual(reader.read(),self.use('read',kind='crate'))
                with urlopen(f'http://127.0.0.1:{port}/healthz',timeout=2) as reader:
                    self.assertTrue(json.load(reader)['ok'])
            finally:
                server.shutdown()
                worker.join(timeout=2)

    def test_fault_replay_invalid_ticket_never_blocks_good_ticket(self):
        outcome = demonstration(self.path,fault=True)
        self.assertIn('outside',outcome['refused'])
        self.assertEqual(outcome['crate']['estimate'],'13')
        self.assertEqual(self.use('status')['phase'],'measured')
        self.assertTrue(self.use('audit')['ok'])
        self.assertTrue(outcome['stable']['immutable'])

    def test_replacing_current_table_keeps_origin_and_closes_on_draw(self):
        self.installed()
        self.use('install',document=table_document('replacement'))
        self.use('begin')
        self.use('measure',panel='A0',loss=-3)
        first = self.use('deliver',kind='anchor')
        self.assertTrue(self.use('amend',name='replacement')['changed'])
        path = self.use('draw',ticket=3)
        self.assertEqual(path['table'],'replacement')
        self.assertEqual(self.use('read',kind='anchor'),first)
        self.assertEqual(self.use('amendment',sequence=1)['previous'],'open')
        self.assertFalse(self.use('amend-window')['allowed'])
        with self.assertRaisesRegex(ValueError,'sealed-draw'):
            self.use('amend',name='open')

    def test_readonly_api_rejects_unknown_fields_and_never_draws(self):
        self.installed()
        response, routes = request(self.path,'/routes')
        self.assertEqual(response,200)
        self.assertIn('/audit',routes['routes'])
        self.assertEqual(request(self.path,'/missing')[0],404)
        self.assertEqual(request(self.path,'/assess?name=open&name=other')[0],400)
        self.assertEqual(request(self.path,'/assess?name=open')[0],200)
        self.assertEqual(request(self.path,'/healthz')[1]['phase']['ticket'],None)

    def test_operator_preview_renders_actual_ticket_intervals(self):
        self.installed()
        self.assertEqual(self.use('ranges',name='open',offset=1,limit=1)['rows'][0]['pair'],['b','d'])
        profile=self.use('risk-mean',name='open')
        self.assertEqual(profile['population'],profile['replay_mean'])
        self.assertTrue(profile['unbiased'])
        self.assertEqual(self.use('preview-ticket',name='open',ticket=3)['start'],3)
        self.assertEqual(self.use('table-profile',name='open')['local_fraction'],'1/2')
        self.assertEqual(self.use('bench-paths',name='open',shared=True)['paths'][0]['panels'],['b','c'])

    def test_complete_round_benchmark_exercises_real_signatures(self):
        report=benchmark(1)
        self.assertEqual(report['products'],2)
        self.assertGreaterEqual(report['seconds'],0)
        with self.assertRaisesRegex(ValueError,'rounds'):
            benchmark(31)

    def test_install_replayed_table_is_byte_stable_under_order_change(self):
        self.installed()
        initial = self.path.read_bytes()
        table = table_document()
        table['rows'].reverse()
        for row in table['rows']:
            row['pair'].reverse()
        self.use('install',document=table)
        self.assertEqual(self.path.read_bytes(),initial)
        table['rows'][0]['weight'] += 1
        with self.assertRaisesRegex(ValueError,'another design'):
            self.use('install',document=table)
        self.assertEqual(self.path.read_bytes(),initial)

    def test_measurement_idempotency_maintains_manifest_and_anchor_bytes(self):
        self.installed()
        self.use('begin')
        self.use('measure',panel='A0',loss=3)
        image = self.use('deliver',kind='anchor')
        before = self.path.read_bytes()
        self.use('measure',panel='A0',loss=3)
        self.assertEqual(self.use('deliver',kind='anchor'),image)
        self.assertEqual(self.path.read_bytes(),before)
        with self.assertRaisesRegex(ValueError,'another loss'):
            self.use('measure',panel='A0',loss=5)
        self.assertEqual(self.use('read',kind='anchor'),image)
