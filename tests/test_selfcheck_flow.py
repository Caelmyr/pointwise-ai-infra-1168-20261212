"""End-to-end repair checks driven through the real CLI, read-only HTTP and files.

Two self-check trays reproduce the reported incidents:

1. split and twin give every tail panel the same 1/2 chance, yet must produce
   different crate decisions; a cross-bench draw can never claim bench-pair.
2. After the anchor witness is issued, amending split -> mixed (same drawn
   pair at ticket 0, same panel chances) still withdraws the crate certificate,
   because qualification is re-derived from the whole table actually used.

The amendment case runs the anchor stage in one process and the re-open,
tail lock and witness checks in a separate CLI process, mirroring operations.
"""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError
from urllib.request import urlopen

from glazeaudit.release import unpack
from glazeaudit.station import server_for
from glazeaudit.station.http import request
from support import temporary_file, tray_document, table_document
from glazeaudit.station import action


TRAY = dict(name='selfcheck', anchor='anchor', limit=100, panels=[
    dict(id='anchor', bench='door', reference=5),
    dict(id='b', bench='B', reference=0),
    dict(id='e', bench='B', reference=0),
    dict(id='c', bench='C', reference=10),
    dict(id='d', bench='C', reference=10),
])
SPLIT = dict(name='split', rows=[dict(pair=list(pair), weight=1)
                                 for pair in (('b', 'c'), ('b', 'd'), ('c', 'e'), ('d', 'e'))])
TWIN = dict(name='twin', rows=[dict(pair=list(pair), weight=1)
                               for pair in (('b', 'e'), ('c', 'd'))])
MIXED = dict(name='mixed', rows=[dict(pair=list(pair), weight=1)
                                 for pair in (('b', 'c'), ('b', 'e'), ('c', 'd'), ('d', 'e'))])


class CliProcess:
    def __init__(self, state):
        self.state = Path(state)
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')

    def run(self, *args, expect=0):
        proc = subprocess.run([sys.executable, '-m', 'glazeaudit', '--state', str(self.state), *args],
                              capture_output=True, env=self.env, text=True)
        assert proc.returncode == expect, proc.stderr
        return proc.stdout

    def json(self, *args, expect=0):
        return json.loads(self.run(*args, expect=expect))

    def bytes(self, *args, expect=0):
        proc = subprocess.run([sys.executable, '-m', 'glazeaudit', '--state', str(self.state), *args],
                              capture_output=True, env=self.env)
        assert proc.returncode == expect, proc.stderr
        return proc.stdout


class TestSelfCheckFlow(unittest.TestCase):
    def setUp(self):
        self.folder = TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.work = Path(self.folder.name)
        (self.work / 'ledger').mkdir()
        self.cli = CliProcess(self.work / 'ledger' / 'tray.json')
        self._write('tray.json', TRAY)
        self._write('split.json', SPLIT)
        self._write('twin.json', TWIN)
        self._write('mixed.json', MIXED)
        self.cli.run('intake', str(self.work / 'tray.json'))

    def _write(self, name, document):
        (self.work / name).write_text(json.dumps(document))

    def install(self, *tables):
        for name in tables:
            self.cli.run('install', str(self.work / f'{name}.json'))

    def issue_anchor(self):
        self.cli.json('measure', 'anchor', '5')
        return self.cli.bytes('deliver', 'anchor')

    def test_equal_marginal_tables_split_and_twin_get_different_crate_decisions(self):
        self.install('split', 'twin')
        begin = self.cli.json('begin')
        self.assertEqual(begin['table'], 'split')
        self.assertEqual(begin['policy'], 'reference-variance')
        anchor = self.issue_anchor()
        draw = self.cli.json('draw', '0')
        self.assertEqual(draw['panels'], ['b', 'c'])  # real split ticket 0
        self.cli.json('measure', 'b', '0')
        self.cli.json('measure', 'c', '10')
        available = self.cli.json('available')
        self.assertEqual(available['variance'], '0')
        self.assertTrue(available['eligible']['crate'])
        self.assertFalse(available['eligible']['bench_pair'])
        tail = self.cli.bytes('deliver', 'tail')
        crate = self.cli.bytes('deliver', 'crate')
        body = unpack(crate)
        self.assertEqual(body['table'], 'split')
        self.assertEqual(body['limit'], 100)
        self.assertEqual(body['variance'], '0')
        self.assertEqual(body['estimate'], '25')
        self.assertEqual(self.cli.bytes('read', 'crate'), crate)
        # A cross-bench draw cannot masquerade as one physical bench-pair.
        self.cli.run('deliver', 'bench-pair', expect=2)
        self.cli.run('read', 'bench-pair', expect=2)
        # Witnesses verify independently against the reopened ledger.
        self.assertTrue(self.cli.json('verify', self._save('crate.glaze', crate))['ok'])
        self.assertTrue(self.cli.json('verify', self._save('tail.glaze', tail))['ok'])
        self.assertTrue(self.cli.json('audit')['ok'])
        # Locked tail: another amendment is impossible; equal-value retry stays.
        self.cli.run('amend', 'twin', expect=2)
        self.cli.json('measure', 'b', '0')
        self.assertEqual(self.cli.bytes('read', 'anchor'), anchor)

    def test_twin_issues_bench_pair_but_never_a_crate(self):
        self.install('twin')
        self.cli.json('begin')
        self.issue_anchor()
        self.assertEqual(self.cli.json('draw', '0')['panels'], ['b', 'e'])
        self.cli.json('measure', 'b', '0')
        self.cli.json('measure', 'e', '0')
        available = self.cli.json('available')
        self.assertEqual(available['variance'], '400')
        self.assertFalse(available['eligible']['crate'])
        self.assertTrue(available['eligible']['bench_pair'])
        pair = self.cli.bytes('deliver', 'bench-pair')
        self.assertEqual(unpack(pair)['bench'], 'B')
        self.cli.bytes('deliver', 'tail')
        self.cli.run('deliver', 'crate', expect=2)
        # No successful crate artifact exists for any downstream reader.
        self.cli.run('read', 'crate', expect=2)
        self.assertTrue(self.cli.json('audit')['ok'])

    def test_amend_after_anchor_rechecks_crate_on_the_actual_tail_table(self):
        # First process: intake, install split, begin and sign the anchor only.
        first = CliProcess(self.work / 'amended.json')
        first.run('intake', str(self.work / 'tray.json'))
        first.run('install', str(self.work / 'split.json'))
        first.json('begin')
        first.json('measure', 'anchor', '5')
        anchor = first.bytes('deliver', 'anchor')
        anchor_path = self.work / 'anchor.glaze'
        anchor_path.write_bytes(anchor)

        # A genuinely separate process reopens the same work file, then adds
        # mixed and amends onto it before the tail lock.
        second = CliProcess(self.work / 'amended.json')
        second.run('install', str(self.work / 'mixed.json'))
        amended = second.json('amend', 'mixed')
        self.assertTrue(amended['changed'])
        draw = second.json('draw', '0')
        self.assertEqual(draw['table'], 'mixed')
        self.assertEqual(draw['panels'], ['b', 'c'])  # same pair and chances, different whole table
        second.json('measure', 'b', '0')
        second.json('measure', 'c', '10')
        available = second.json('available')
        self.assertEqual(available['risk_table'], 'mixed')
        self.assertEqual(available['variance'], '200')
        self.assertFalse(available['eligible']['crate'])
        self.assertFalse(available['eligible']['bench_pair'])
        tail = second.bytes('deliver', 'tail')
        second.run('deliver', 'crate', expect=2)
        second.run('read', 'crate', expect=2)
        # The anchor keeps its original bytes and split origin; tail belongs to mixed.
        self.assertEqual(second.bytes('read', 'anchor'), anchor)
        anchor_view = second.json('verify', str(anchor_path))
        self.assertTrue(anchor_view['ok'])
        tail_path = self.work / 'tail.glaze'
        tail_path.write_bytes(tail)
        self.assertTrue(second.json('verify', str(tail_path))['ok'])
        provenance = second.json('origin', str(tail_path))
        self.assertEqual(provenance['table'], 'mixed')
        self.assertEqual(provenance['legal_interval'], [0, 1])
        status = second.json('status')
        self.assertEqual(status['initial'], 'split')
        self.assertEqual(status['current'], 'mixed')
        self.assertEqual(status['amendments'], 1)
        continuity = second.json('audit')['provenance']
        self.assertEqual(continuity['anchor_origin'], 'split')
        self.assertEqual(continuity['tail_origin'], 'mixed')
        self.assertTrue(second.json('health')['ok'])
        second.run('amend', 'split', expect=2)  # sealed after the tail lock

    def test_readonly_http_matches_cli_available_and_witness_bytes(self):
        state = self.work / 'http.json'
        action(state, 'intake', document=TRAY)
        action(state, 'install', document=TWIN)
        action(state, 'begin')
        action(state, 'measure', panel='anchor', loss=5)
        action(state, 'deliver', kind='anchor')
        action(state, 'draw', ticket=0)
        action(state, 'measure', panel='b', loss=0)
        action(state, 'measure', panel='e', loss=0)
        pair = action(state, 'deliver', kind='bench-pair')
        with server_for(state, '127.0.0.1', 0) as server:
            worker = Thread(target=server.serve_forever, kwargs={'poll_interval': 0.02}, daemon=True)
            worker.start()
            port = server.server_address[1]
            try:
                with urlopen(f'http://127.0.0.1:{port}/available', timeout=2) as response:
                    available = json.load(response)
                self.assertEqual(available['variance'], '400')
                self.assertFalse(available['eligible']['crate'])
                with urlopen(f'http://127.0.0.1:{port}/read?kind=bench-pair', timeout=2) as response:
                    self.assertEqual(response.read(), pair)
                with self.assertRaises(HTTPError) as context:
                    urlopen(f'http://127.0.0.1:{port}/read?kind=crate', timeout=2)
                self.assertEqual(context.exception.code, 400)
                self.assertEqual(request(state, '/draw?ticket=0')[0], 404)  # no write route over HTTP
            finally:
                server.shutdown()
                worker.join(timeout=2)

    def test_unchanged_table_real_success_remains_available(self):
        # Control run: no amendment, the qualified crate survives a re-open.
        state = self.work / 'control.json'
        action(state, 'intake', document=TRAY)
        action(state, 'install', document=SPLIT)
        action(state, 'begin')
        action(state, 'measure', panel='anchor', loss=5)
        action(state, 'deliver', kind='anchor')
        action(state, 'draw', ticket=0)
        action(state, 'measure', panel='b', loss=0)
        action(state, 'measure', panel='c', loss=10)
        crate = action(state, 'deliver', kind='crate')
        reopened = CliProcess(state)
        self.assertEqual(reopened.bytes('read', 'crate'), crate)
        self.assertTrue(reopened.json('available')['eligible']['crate'])
        self.assertTrue(reopened.json('audit')['ok'])

    def test_legacy_demo_and_existing_binary_format_are_preserved(self):
        state = temporary_file(self)
        action(state, 'intake', document=tray_document())
        action(state, 'install', document=table_document())
        action(state, 'begin')
        action(state, 'measure', panel='A0', loss=0)
        anchor = action(state, 'deliver', kind='anchor')
        self.assertTrue(anchor.startswith(b'GLAZE/1\n'))
        self.assertEqual(len(anchor.splitlines()), 3)
        action(state, 'draw', ticket=0)
        action(state, 'batch', rows=[dict(panel='b', loss=2), dict(panel='c', loss=0)])
        # Existing fixture-style round still completes with the corrected math.
        action(state, 'deliver', kind='tail')
        from glazeaudit.ledger import export_state
        self.assertIsInstance(export_state(state), bytes)

    def _save(self, name, blob):
        path = self.work / name
        path.write_bytes(blob)
        return str(path)


if __name__ == '__main__':
    unittest.main()
