import pytest
from fastapi import HTTPException

from app.schemas import ActionIn
from app.states import STATES


def execute(claim, action, role, **fields):
    STATES[claim['status']]().execute(claim, action, role, ActionIn(**fields))


def draft():
    return {'status': 'draft', 'warehouse_ok': None, 'legal_ok': None}


#проверка перехода на проверку
def test_submit():
    claim = draft()
    execute(claim, 'submit', 'quality')
    assert claim['status'] == 'reviewing'


def test_parallel():
    claim = draft()
    execute(claim, 'submit', 'quality')
    execute(claim, 'check_warehouse', 'warehouse', warehouse_ok=True)
    assert claim['status'] == 'reviewing'
    with pytest.raises(HTTPException) as error:
        execute(claim, 'finish_checks', 'system')
    assert error.value.status_code == 422
    execute(claim, 'check_legal', 'lawyer', legal_ok=True)
    execute(claim, 'finish_checks', 'system')
    assert claim['status'] == 'ready'


def test_revision():
    claim = draft()
    execute(claim, 'submit', 'quality')
    execute(claim, 'check_legal', 'lawyer', legal_ok=False)
    execute(claim, 'check_warehouse', 'warehouse', warehouse_ok=True)
    execute(claim, 'finish_checks', 'system')
    assert claim['status'] == 'revision'
    execute(claim, 'resubmit', 'quality', defect='Уточнено')
    assert claim['status'] == 'reviewing'
    assert claim['warehouse_ok'] is None and claim['legal_ok'] is None


@pytest.mark.parametrize('action,role,result', [
    ('accept', 'supplier', 'accepted'), ('reject', 'supplier', 'rejected'),
    ('timeout', 'system', 'expired'),
])
def test_supplier_result(action, role, result):
    claim = {'status': 'waiting'}
    execute(claim, action, role)
    assert claim['status'] == result
    assert STATES[result]().available(role) == []


def test_cancel():
    for status in ('draft', 'revision'):
        claim = {'status': status}
        execute(claim, 'cancel', 'quality')
        assert claim['status'] == 'cancelled'


def test_errors():
    claim = draft()
    with pytest.raises(HTTPException) as error:
        execute(claim, 'submit', 'warehouse')
    assert error.value.status_code == 403
    with pytest.raises(HTTPException) as error:
        execute(claim, 'accept', 'supplier')
    assert error.value.status_code == 409
