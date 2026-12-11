from ..lottery import open_ticket
from ..specimens import magnitude


def start_round(data, name, assessment):
    if data['run']:
        raise ValueError('tray already started')
    data['run'] = dict(initial=name, current=name, preview=assessment, marked=None,
                       losses={}, products={}, amendments=[])
    return {'table': name, 'anchor': data['tray']['anchor']}


def switch_table(run, name):
    if run['marked']:
        raise ValueError('tail tickets already fixed')
    if name == run['current']:
        return dict(changed=False, current=name)
    run['amendments'].append(dict(previous=run['current'], successor=name))
    run['current'] = name
    return dict(changed=True, current=name)


def assign_ticket(run, table, ticket):
    if run['marked']:
        if ticket != run['marked']['ticket']:
            raise ValueError('tail tickets already fixed')
        return dict(run['marked'])
    run['marked'] = open_ticket(table, ticket)
    return dict(run['marked'])


def gather(run, anchor, panel, loss):
    assigned = run['marked']['panels'] if run['marked'] else []
    if panel != anchor and panel not in assigned:
        raise ValueError('only the anchor and drawn panels can be measured')
    value = magnitude(loss)
    if panel in run['losses'] and run['losses'][panel] != value:
        raise ValueError('observation previously recorded with another loss')
    run['losses'][panel] = value
    return dict(id=panel, loss=value)


def gather_many(run, anchor, rows):
    """Apply a terminal's completed measurement batch as a unit."""
    if not isinstance(rows, list) or not 1 <= len(rows) <= 3:
        raise ValueError('measurement batch needs one to three rows')
    draft = dict(run, losses=dict(run['losses']))
    collected = []
    for row in rows:
        from ..specimens import key, verify_fields

        verify_fields(('panel', 'loss'), row, label='measurement')
        collected.append(gather(draft, anchor, key(row['panel']), row['loss']))
    run['losses'] = draft['losses']
    return collected


def ledger_loss(run, panel):
    if panel not in run['losses']:
        raise ValueError('panel has no measured loss')
    return dict(panel=panel, loss=run['losses'][panel], first_piece=panel not in (run['marked'] or {}).get('panels', []))


def can_amend(run):
    if run['marked'] is not None:
        return dict(allowed=False, reason='sealed-draw', current=run['current'])
    if 'anchor' not in run['products']:
        return dict(allowed=False, reason='anchor-witness-not-issued', current=run['current'])
    return dict(allowed=True, reason=None, current=run['current'])


def amend_after_anchor(run, name):
    window = can_amend(run)
    if not window['allowed']:
        raise ValueError(f"cannot amend: {window['reason']}")
    return switch_table(run, name)


def peek_assignment(run, panel):
    if run['marked'] is None:
        return dict(panel=panel, scheduled=False, position=None)
    panels = run['marked']['panels']
    return dict(panel=panel, scheduled=panel in panels, position=panels.index(panel) if panel in panels else None)
