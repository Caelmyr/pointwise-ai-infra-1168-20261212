import argparse
import json
from pathlib import Path
import sys

from .ledger import export_state, read_snapshot
from .specimens import load_document
from .station import action, benchmark, demonstration, server_for


def parser():
    cli = argparse.ArgumentParser(description='Glaze audit witness station')
    cli.add_argument('--state', type=Path, default=Path('tray.json'))
    ops = cli.add_subparsers(dest='command', required=True)
    for name in ('intake', 'install', 'batch', 'snapshot-diff', 'verify', 'verify-bundle', 'origin'):
        ops.add_parser(name).add_argument('input', type=Path)
    for name in ('assess', 'amend', 'table-profile', 'risk-profile', 'risk-histogram', 'risk-mean',
                 'table-digest', 'compare', 'preview-ticket', 'partners', 'path', 'bench-paths',
                 'replay', 'coverage', 'ranges'):
        command = ops.add_parser(name)
        command.add_argument('name')
        if name in ('path', 'replay'):
            command.add_argument('left')
            command.add_argument('right')
        elif name == 'compare':
            command.add_argument('other')
        elif name == 'preview-ticket':
            command.add_argument('ticket', type=int)
        elif name == 'partners':
            command.add_argument('panel')
        elif name == 'bench-paths':
            command.add_argument('--shared', action='store_true')
        elif name == 'coverage':
            command.add_argument('floor')
        elif name == 'ranges':
            command.add_argument('--offset', type=int, default=0)
            command.add_argument('--limit', type=int, default=50)
    for name in ('deliver', 'read'):
        ops.add_parser(name).add_argument('kind')
    for name in ('measurement', 'assignment'):
        ops.add_parser(name).add_argument('panel')
    ops.add_parser('bundle').add_argument('kinds', nargs='+')
    ops.add_parser('draw').add_argument('ticket', type=int)
    ops.add_parser('amendment').add_argument('sequence', type=int)
    measure = ops.add_parser('measure')
    measure.add_argument('panel')
    measure.add_argument('loss', type=int)
    references = ops.add_parser('references')
    references.add_argument('--after')
    references.add_argument('--limit', type=int, default=16)
    amendments = ops.add_parser('amendments')
    amendments.add_argument('--after', type=int, default=0)
    amendments.add_argument('--limit', type=int, default=32)
    ops.add_parser('panels').add_argument('--bench')
    diff = ops.add_parser('witness-diff')
    diff.add_argument('input', type=Path)
    diff.add_argument('other', type=Path)
    for name in ('begin', 'manifest', 'benches', 'anchor-card', 'tables', 'status', 'estimate', 'audit',
                 'available', 'health', 'inventory', 'amend-window', 'steps', 'issued', 'checkpoint', 'progress',
                 'snapshot', 'demo', 'fault-replay'):
        ops.add_parser(name)
    ops.add_parser('bench').add_argument('--rounds', type=int, default=3)
    http = ops.add_parser('serve')
    http.add_argument('--host', default='127.0.0.1')
    http.add_argument('--port', type=int, default=8644)
    return cli


def witness_bytes(path):
    with path.open('rb') as stream:
        blob = stream.read(65537)
    if len(blob) > 65536:
        raise ValueError('witness file exceeds 64 KiB')
    return blob


def command_args(command, args):
    if 'input' not in args:
        return args
    path = args.pop('input')
    if command in ('intake', 'install'):
        args['document'] = load_document(path)
    elif command == 'batch':
        args['rows'] = load_document(path)['measurements']
    elif command == 'snapshot-diff':
        args['snapshot'] = read_snapshot(path)
    else:
        args['raw'] = witness_bytes(path)
        if command == 'witness-diff':
            args['other'] = witness_bytes(args['other'])
    return args


def main(argv=None):
    args = vars(parser().parse_args(argv)).copy()
    path, command = args.pop('state'), args.pop('command')
    try:
        if command == 'serve':
            with server_for(path, args['host'], args['port']) as http:
                http.serve_forever()
            return 0
        if command in ('demo', 'fault-replay'):
            result = demonstration(path, fault=command == 'fault-replay')
        elif command == 'bench':
            result = benchmark(args['rounds'])
        elif command == 'snapshot':
            result = export_state(path)
        else:
            result = action(path, command, **command_args(command, args))
    except (OSError, TypeError, ValueError, KeyError) as ex:
        print(str(ex), file=sys.stderr)
        return 2
    if isinstance(result, bytes):
        sys.stdout.buffer.write(result)
    else:
        print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
