from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from glazeaudit.lottery import load_table
from glazeaudit.specimens import validate_manifest


def tray_document():
    return dict(name='alcove', anchor='A0', limit=50, panels=[
        dict(id='A0', bench='door', reference=-3), dict(id='b', bench='east', reference=0),
        dict(id='c', bench='east', reference=9), dict(id='d', bench='west', reference=2),
    ])


def table_document(name='open'):
    return dict(name=name, rows=[dict(pair=['d','c'],weight=2), dict(pair=['c','b'],weight=3),
                                dict(pair=['d','b'],weight=1)])


def fixtures():
    tray = validate_manifest(tray_document())
    return tray, load_table(table_document(), tray.tail)


def run_document():
    return dict(initial='open', current='open', preview={}, marked=None, losses={}, products={}, amendments=[])


def temporary_file(case):
    folder = TemporaryDirectory()
    case.addCleanup(folder.cleanup)
    return Path(folder.name) / 'work.json'


def frozen_copy(document):
    return deepcopy(document)
