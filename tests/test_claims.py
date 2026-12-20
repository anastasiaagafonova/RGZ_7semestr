from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
PATH = '/api/v1/claims'


def headers(role='quality'):
    return {'X-Role': role, 'X-Actor': 'Test'}


def create():
    response = client.post(PATH, headers=headers(), json={
        'supplier': 'Поставщик ' + uuid4().hex, 'product': 'Стул', 'batch': 'B-10',
        'quantity': 2, 'amount': 5000, 'defect': 'Повреждение упаковки'})
    assert response.status_code == 201
    return response.json()


def action(item, name, role='quality', **fields):
    return client.post(f"{PATH}/{item['id']}/actions/{name}", headers=headers(role), json=fields)


def ready(item):
    assert action(item, 'submit').status_code == 200
    assert action(item, 'check_warehouse', 'warehouse', warehouse_ok=True).json()['status'] == 'reviewing'
    assert action(item, 'check_legal', 'lawyer', legal_ok=True).json()['status'] == 'reviewing'
    assert action(item, 'finish_checks', 'system').json()['status'] == 'ready'


#проверка создания и истории
def test_create():
    item = create()
    assert item['status'] == 'draft'
    assert item['number'].startswith('REC-')
    history = client.get(f"{PATH}/{item['id']}/history").json()
    assert history[0]['action'] == 'create'
    assert history[0]['from_status'] is None


#проверка успешного завершения
def test_accept():
    item = create()
    ready(item)
    assert action(item, 'send').json()['status'] == 'waiting'
    assert action(item, 'accept', 'supplier').json()['status'] == 'accepted'
    assert client.get(f"{PATH}/{item['id']}/actions", headers=headers('supplier')).json() == {'actions': []}


#проверка недопустимого действия и роли
def test_invalid_action():
    item = create()
    assert action(item, 'accept', 'supplier').status_code == 409
    assert action(item, 'submit', 'warehouse').status_code == 403
    assert len(client.get(f"{PATH}/{item['id']}/history").json()) == 1


#проверка обеих ветвей и возврата на доработку
def test_revision():
    item = create()
    action(item, 'submit')
    assert action(item, 'finish_checks', 'system').status_code == 422
    action(item, 'check_legal', 'lawyer', legal_ok=True)
    action(item, 'check_warehouse', 'warehouse', warehouse_ok=False)
    assert action(item, 'finish_checks', 'system').json()['status'] == 'revision'
    result = action(item, 'resubmit', defect='Уточнено').json()
    assert result['status'] == 'reviewing'
    assert result['warehouse_ok'] is None and result['legal_ok'] is None


#проверка остальных конечных состояний
def test_final_states():
    assert action(create(), 'cancel').json()['status'] == 'cancelled'
    for name, role, status in [('reject', 'supplier', 'rejected'), ('timeout', 'system', 'expired')]:
        item = create()
        ready(item)
        action(item, 'send')
        assert action(item, name, role).json()['status'] == status


#проверка фильтров и валидации
def test_list_and_validation():
    item = create()
    result = client.get(PATH, params={'supplier': item['supplier'], 'status': ['draft', 'ready']}).json()
    assert result['total'] == 1 and result['items'][0]['id'] == item['id']
    bad = client.get(PATH, params={'limit': 101})
    assert bad.status_code == 422 and set(bad.json()) == {'error', 'detail'}
    assert client.get(f'{PATH}/{uuid4()}').status_code == 404


#проверка доступности базы
def test_health():
    assert client.get('/health').json() == {'status': 'ok', 'db': 'ok'}
