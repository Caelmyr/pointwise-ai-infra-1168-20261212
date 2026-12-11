from ..collection import amend_after_anchor, assign_ticket, gather, gather_many, start_round
from ..ledger import station_file
from ..lottery import load_table, validate_table
from ..release import fetch_product, handoff
from ..risk import choose_risk_table, evaluate, same_bench_fraction
from ..specimens import key, parse_tray, validate_manifest
from .views import RUN_VIEWS, STATE_VIEWS, TRAY_VIEWS, view_run, view_state, view_tray


WRITES = {'intake', 'install', 'begin', 'amend', 'draw', 'measure', 'deliver', 'batch'}


def action(path, command, **args):
    with station_file(path, writing=command in WRITES) as data:
        return dispatch(data, command, args)


def dispatch(data, command, args):
    if command in STATE_VIEWS:
        return view_state(data, command, args)
    if command == 'intake':
        tray = validate_manifest(args['document']).export()
        if data['tray'] is not None and tray != data['tray']:
            raise ValueError('this ledger already holds another tray')
        data['tray'] = tray
        return tray
    if data['tray'] is None:
        raise ValueError('intake a tray first')
    tray = parse_tray(data['tray'])
    tables = data['tables']
    if command == 'install':
        table = validate_table(args['document'], tray.tail)
        content = table.dump()
        accepted = tables.setdefault(table.name, content)
        if accepted != content:
            raise ValueError('table name already has another design')
        return content
    if command in TRAY_VIEWS:
        return view_tray(data, tray, command, args, lambda name: select_table(tray, tables, name))
    run = data['run']
    if command == 'assess':
        return evaluate(tray, select_table(tray, tables, key(args['name'])))
    if command == 'begin':
        decision = choose_risk_table(tray, [select_table(tray, tables, name) for name in sorted(tables)])
        name = decision['table']
        table = select_table(tray, tables, name)
        start_round(data, name, evaluate(tray, table))
        return decision
    if run is None:
        raise ValueError('begin a round first')
    if command == 'amend':
        name = key(args['name'])
        select_table(tray, tables, name)
        return amend_after_anchor(run, name)
    if command == 'measure':
        return gather(run, tray.anchor, key(args['panel']), args['loss'])
    if command == 'batch':
        return gather_many(run, tray.anchor, args['rows'])
    if command == 'read':
        return fetch_product(run, args['kind'])
    table = select_table(tray, tables, run['current'])
    if command in RUN_VIEWS:
        return view_run(tray, run, table, command, args)
    if command == 'draw':
        if 'anchor' not in run['products']:
            raise ValueError('issue the anchor witness first')
        return assign_ticket(run, table, args['ticket'])
    if command == 'deliver':
        # Crate qualification is always re-derived from the table that actually
        # locked the tail tickets, never from the snapshot taken at begin.
        risk = evaluate(tray, table)
        return handoff(tray, run, args['kind'], table, risk)
    raise ValueError('unknown operation')


def select_table(tray, tables, name):
    if name not in tables:
        raise ValueError('table not installed')
    return load_table(tables[name], tray.tail)
