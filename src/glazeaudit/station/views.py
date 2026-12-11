from ..collection import (
    audit_measurements, can_amend, collection_status, ledger_loss, missing_by_bench,
    next_operation, peek_assignment, split_measurements, table_continuity,
)
from ..ledger import (
    amendment_page, artifact_storage, check_links, diff_snapshot, inventory,
    lookup_amendment, phase_snapshot, table_digest,
)
from ..lottery import (
    compare_tables, open_ticket, pair_interval, paths_by_panel, profile_table,
    sorted_bench_paths, table_ranges, weighted_overlap,
)
from ..release import (
    audit_products, available_witnesses, bundle_products, compare_witnesses,
    issue_provenance, review_bundle, verify_product,
)
from ..risk import (
    absolute_error_profile, admissible_anchor, audit_reference_replay, compare_risk,
    contribution_reconciliation, coverage_gap, estimator_view, evaluate, reference_path_summary,
    risk_rows, same_bench_fraction, shift_risk,
)
from ..specimens import anchor_card, bench_summary, intake_summary, key, rational, reference_page, selected_panels, validate_labels


STATE_VIEWS = {'health', 'inventory', 'snapshot-diff', 'checkpoint'}
TRAY_VIEWS = {'manifest', 'references', 'panels', 'benches', 'anchor-card', 'tables', 'ranges',
              'table-profile', 'compare', 'preview-ticket', 'partners', 'path', 'bench-paths',
              'risk-profile', 'replay', 'risk-histogram', 'risk-mean', 'coverage', 'table-digest'}
RUN_VIEWS = {'status', 'amendments', 'amendment', 'amend-window', 'estimate', 'audit', 'steps', 'issued',
             'progress', 'measurement', 'assignment', 'bundle', 'verify', 'verify-bundle', 'origin',
             'witness-diff', 'available'}


def view_state(data, command, args):
    if command == 'health':
        faults = check_links(data)
        return dict(ok=not faults, faults=faults, phase=phase_snapshot(data))
    if command == 'checkpoint':
        return phase_snapshot(data)
    if command == 'snapshot-diff':
        return diff_snapshot(args['snapshot'], data)
    return inventory(data)


def view_tray(data, tray, command, args, select):
    if command == 'manifest':
        return intake_summary(tray)
    if command == 'references':
        return reference_page(tray, **args)
    if command == 'panels':
        return dict(panels=selected_panels(tray, args.get('bench')))
    if command == 'benches':
        return dict(benches=bench_summary(tray))
    if command == 'anchor-card':
        return anchor_card(tray)
    if command == 'tables':
        return dict(tables=risk_rows(tray, [select(name) for name in data['tables']]))
    table = select(key(args['name']))
    if command == 'ranges':
        return table_ranges(table, args.get('offset', 0), args.get('limit', 50))
    if command == 'table-profile':
        return profile_table(table, tray.benches)
    if command == 'table-digest':
        return table_digest(data, table.name)
    if command == 'compare':
        other = select(key(args['other']))
        return dict(compare_tables(table, other), overlap=weighted_overlap(table, other),
                    risk=compare_risk(tray, table, other))
    if command == 'preview-ticket':
        return open_ticket(table, args['ticket'])
    if command == 'partners':
        return paths_by_panel(table, key(args['panel']))
    if command == 'path':
        panels = validate_labels(tray, (args['left'], args['right']))
        return pair_interval(table, *panels)
    if command == 'bench-paths':
        return dict(paths=sorted_bench_paths(table, tray.benches, shared=args['shared']))
    if command == 'replay':
        return reference_path_summary(tray, table, (key(args['left']), key(args['right'])))
    if command == 'risk-histogram':
        return dict(bins=absolute_error_profile(tray, table))
    if command == 'risk-mean':
        return audit_reference_replay(tray, table)
    if command == 'coverage':
        return coverage_gap(tray, table, args['floor'])
    return shift_risk(tray, table)


def view_run(tray, run, table, command, args):
    if command == 'status':
        return collection_status(run, tray.anchor)
    if command == 'amendments':
        return amendment_page(run, **args)
    if command == 'amendment':
        return lookup_amendment(run, args['sequence'])
    if command == 'amend-window':
        return can_amend(run)
    if command == 'estimate':
        view = estimator_view(tray, table, run['losses'], (run['marked'] or {}).get('panels', []))
        return dict(view, table=table.name, anchor=admissible_anchor(tray, run['losses']),
                    reconcile=contribution_reconciliation(sum(tray.references.values()), view['measurements'],
                                                           view['partial_total']))
    if command == 'audit':
        collection = audit_measurements(run, tray, table)
        witnesses = audit_products(tray, run)
        return dict(collection=collection, witnesses=witnesses, provenance=table_continuity(run),
                    ok=collection['ok'] and witnesses['ok'])
    if command == 'steps':
        return next_operation(run, tray.anchor)
    if command == 'issued':
        return artifact_storage(run)
    if command == 'progress':
        return dict(split_measurements(run, tray.anchor), missing=missing_by_bench(run, tray))
    if command == 'measurement':
        return ledger_loss(run, key(args['panel']))
    if command == 'assignment':
        return peek_assignment(run, key(args['panel']))
    if command == 'bundle':
        return bundle_products(run, args['kinds'])
    if command == 'verify':
        return verify_product(args['raw'], tray, run)
    if command == 'verify-bundle':
        return review_bundle(args['raw'], tray, run)
    if command == 'origin':
        return issue_provenance(args['raw'])
    if command == 'witness-diff':
        return compare_witnesses(args['raw'], args['other'])
    if command == 'available':
        risk = evaluate(tray, table)
        return available_witnesses(tray, run, risk, rational(same_bench_fraction(table, tray.benches)))
    raise ValueError('unknown operation')
