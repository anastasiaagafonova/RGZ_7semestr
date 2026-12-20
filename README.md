# Рекламации поставщикам — вариант 5

Учебный проект по дисциплине «Разработка программных приложений».

<!-- Замените OWNER/REPO на владельца и имя публичного репозитория -->
[![CI/CD](https://github.com/OWNER/REPO/actions/workflows/pipeline.yml/badge.svg)](https://github.com/OWNER/REPO/actions/workflows/pipeline.yml)

## Запуск в GitHub Codespaces

В репозитории выберите Code → Codespaces → Create codespace on main. В терминале выполните:

```bash
read -rsp "Пароль базы данных: " POSTGRES_PASSWORD
echo
export POSTGRES_PASSWORD
docker compose up -d --build
docker compose ps -a
```

В Ports откройте порт 8000 (при необходимости Forward a Port), нажмите Open in Browser, добавьте `/docs` к адресу. Порт оставляйте Private.

## Запуск (PowerShell)

Установите Docker Desktop, запустите его. Откройте PowerShell в корне проекта.

```powershell
$env:POSTGRES_PASSWORD = Read-Host "Пароль базы данных"
docker compose up -d --build
docker compose ps -a
Invoke-RestMethod http://localhost:8000/health
```

Swagger: http://localhost:8000/docs. Остановка: `docker compose down` (данные сохраняются).

## Проверка через Swagger

POST `/api/v1/claims`, заголовки `X-Role: quality`, `X-Actor: Student` (используйте латиницу в HTTP-заголовках):

```json
{"supplier":"ООО Поставка","product":"Стул","batch":"B-001","quantity":2,"amount":5000,"defect":"Повреждение товара"}
```

Скопируйте `id` из ответа. POST `/api/v1/claims/{id}/actions/{action}`:

| Действие | X-Role | Тело | Статус после действия |
|---|---|---|---|
| submit | quality | `{}` | reviewing |
| check_warehouse | warehouse | `{"warehouse_ok":true}` | reviewing |
| check_legal | lawyer | `{"legal_ok":true}` | reviewing |
| finish_checks | system | `{}` | ready |
| send | quality | `{}` | waiting |
| accept | supplier | `{"comment":"Согласовано"}` | accepted |

GET `/api/v1/claims/{id}/history` показывает историю. GET `/api/v1/claims/{id}/actions` требует X-Role; условия при выводе списка не проверяются. GET `/api/v1/claims?status=accepted&status=draft&supplier=ООО Поставка&limit=20&offset=0` возвращает список и total. Для дат используются ISO 8601. Ошибки: 403, 404, 409, 422, 503.

При отрицательной проверке `finish_checks` переводит в `revision`, `resubmit` повторно отправляет на проверку. `cancel` доступно из draft/revision. Из waiting доступны `reject` (supplier), `timeout` (system). Таймер 10 дней моделируется действием, без планировщика.

## Проверка кода

База данных описана таблицами SQLAlchemy Core, подключение через asyncpg. ORM отсутствует.

Локальные тесты State (8 проверок, не требуют базы): `python -m pytest -q tests/test_states.py`. Семь API-тестов требуют PostgreSQL 16.

CI автоматически запускает `ruff check .` и `python -m pytest -q` с PostgreSQL 16 после `python -m scripts.create_schema`. Локально при наличии Python 3.12 и PostgreSQL 16 с БД `claims` (имя пользователя postgres):

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
$env:POSTGRES_PASSWORD = Read-Host "Пароль базы данных"
$env:POSTGRES_HOST = "localhost"
.\.venv\Scripts\python -m scripts.create_schema
.\.venv\Scripts\python -m ruff check .
.\.venv\Scripts\python -m pytest -q
```

## Документы

`docs/01_bpmn.bpmn` — BPMN 2.0; `docs/01_bpmn.drawio` и `docs/02_states.drawio` — редактируемые схемы, рядом PNG; `docs/states.md` — состояния и переходы. После правок синхронизируйте исходники и PNG.
CI measurement.
