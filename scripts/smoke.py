import json
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

BASE = 'http://localhost:8000'


def request(path, data=None):
    req = Request(BASE + path, data=None if data is None else json.dumps(data).encode(),
                  headers={'Content-Type': 'application/json', 'X-Role': 'quality', 'X-Actor': 'CI'})
    with urlopen(req, timeout=5) as response:
        return response.status, json.load(response)


#ожидание готовности приложения
for _ in range(60):
    try:
        code, result = request('/health')
        if code == 200 and result['db'] == 'ok':
            print('Health: 200')
            break
    except (URLError, TimeoutError, ConnectionResetError):
        pass
    time.sleep(2)
else:
    raise RuntimeError('Приложение недоступно')

#создание рекламации и выполнение действия
code, item = request('/api/v1/claims', {'supplier': 'Test', 'product': 'Стул',
                     'batch': 'B-1', 'quantity': 1, 'amount': 1000, 'defect': 'Скол'})
assert code == 201 and item['status'] == 'draft'
print('Create: 201')
code, item = request(f"/api/v1/claims/{item['id']}/actions/submit", {'comment': 'Smoke test'})
assert code == 200 and item['status'] == 'reviewing'
print('Submit: 200; smoke test passed')
