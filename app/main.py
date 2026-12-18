from datetime import datetime, timezone
from uuid import UUID, uuid4
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text, insert, update
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.database import engine
from app.tables import claims, claim_history, now
from app.schemas import (ActionIn, ActionList, ClaimCreate, ClaimList, ClaimOut,
                         ErrorOut, HealthOut, HistoryOut)
from app.states import STATES


app = FastAPI(title='Рекламации поставщикам')
ROLES = {'quality', 'warehouse', 'lawyer', 'supplier', 'system'}
PATH = '/api/v1/claims'
ERRORS = {403: 'forbidden', 404: 'not_found', 409: 'invalid_action',
          422: 'validation_error', 503: 'db_unavailable'}
RESPONSES = {code: {'model': ErrorOut} for code in ERRORS}


#единый формат ошибок
@app.exception_handler(StarletteHTTPException)
async def http_error(request, exc):
    return JSONResponse(status_code=exc.status_code, content={
        'error': ERRORS.get(exc.status_code, 'http_error'), 'detail': str(exc.detail)})


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    detail = '; '.join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
    return JSONResponse(status_code=422, content={'error': 'validation_error', 'detail': detail})


@app.exception_handler(SQLAlchemyError)
@app.exception_handler(OSError)
async def database_error(request, exc):
    return JSONResponse(status_code=503, content={'error': 'db_unavailable',
                                                  'detail': 'База данных недоступна'})


def role_header(x_role: str = Header()):
    if x_role not in ROLES:
        raise HTTPException(403, 'Неизвестная роль')
    return x_role


def actor_header(x_actor: str = Header(min_length=1, max_length=200)):
    return x_actor


async def get_claim(conn, claim_id, lock=False):
    stmt = select(claims).where(claims.c.id == claim_id)
    if lock:
        stmt = stmt.with_for_update()
    row = (await conn.execute(stmt)).mappings().first()
    if row is None:
        raise HTTPException(404, 'Рекламация не найдена')
    return dict(row)


async def add_history(conn, claim, action, previous, role, actor, comment=None):
    await conn.execute(insert(claim_history).values(
        claim_id=claim['id'], action=action, from_status=previous,
        to_status=claim['status'], actor_role=role, actor=actor,
        comment=comment, occurred_at=now()))


#создание рекламации и первой записи истории
@app.post(PATH, response_model=ClaimOut, status_code=201, responses=RESPONSES)
async def create_claim(data: ClaimCreate, role: str = Depends(role_header),
                       actor: str = Depends(actor_header)):
    if role != 'quality':
        raise HTTPException(403, 'Создавать рекламацию может только отдел качества')
    timestamp = now()
    claim = dict(id=uuid4(), number='REC-' + uuid4().hex[:16].upper(),
                 status='draft', created_at=timestamp, updated_at=timestamp,
                 warehouse_ok=None, legal_ok=None, **data.model_dump())
    async with engine.begin() as conn:
        await conn.execute(insert(claims).values(**claim))
        await add_history(conn, claim, 'create', None, role, actor)
    return claim


@app.get(PATH + '/{claim_id}', response_model=ClaimOut, responses=RESPONSES)
async def read_claim(claim_id: UUID):
    async with engine.connect() as conn:
        return await get_claim(conn, claim_id)


#список с фильтрами и пагинацией
@app.get(PATH, response_model=ClaimList, responses=RESPONSES)
async def list_claims(status: list[str] | None = Query(None), created_from: datetime | None = None,
                      created_to: datetime | None = None, supplier: str | None = None,
                      limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
    stmt = select(claims)
    if status:
        if set(status) - STATES.keys():
            raise HTTPException(422, 'Неизвестный статус')
        stmt = stmt.where(claims.c.status.in_(status))
    if created_from is not None:
        if created_from.tzinfo is None:
            created_from = created_from.replace(tzinfo=timezone.utc)
        stmt = stmt.where(claims.c.created_at >= created_from)
    if created_to is not None:
        if created_to.tzinfo is None:
            created_to = created_to.replace(tzinfo=timezone.utc)
        stmt = stmt.where(claims.c.created_at <= created_to)
    if supplier is not None:
        stmt = stmt.where(claims.c.supplier == supplier)
    async with engine.connect() as conn:
        total = await conn.scalar(select(func.count()).select_from(stmt.subquery()))
        rows = (await conn.execute(stmt.order_by(claims.c.created_at.desc(), claims.c.id.desc())
                                  .limit(limit).offset(offset))).mappings().all()
    return {'items': [dict(row) for row in rows], 'total': total}


@app.get(PATH + '/{claim_id}/actions', response_model=ActionList, responses=RESPONSES)
async def available_actions(claim_id: UUID, role: str = Depends(role_header)):
    async with engine.connect() as conn:
        claim = await get_claim(conn, claim_id)
    return {'actions': STATES[claim['status']]().available(role)}


#изменение рекламации и запись истории в одной транзакции
@app.post(PATH + '/{claim_id}/actions/{action}', response_model=ClaimOut, responses=RESPONSES)
async def do_action(claim_id: UUID, action: str, data: ActionIn, role: str = Depends(role_header),
                    actor: str = Depends(actor_header)):
    async with engine.begin() as conn:
        claim = await get_claim(conn, claim_id, lock=True)
        previous = claim['status']
        STATES[previous]().execute(claim, action, role, data)
        claim['updated_at'] = now()
        await conn.execute(update(claims).where(claims.c.id == claim_id).values(**claim))
        await add_history(conn, claim, action, previous, role, actor, data.comment)
    return claim


@app.get(PATH + '/{claim_id}/history', response_model=list[HistoryOut], responses=RESPONSES)
async def history(claim_id: UUID):
    async with engine.connect() as conn:
        await get_claim(conn, claim_id)
        rows = (await conn.execute(select(claim_history).where(claim_history.c.claim_id == claim_id)
                                  .order_by(claim_history.c.id))).mappings().all()
    return [dict(row) for row in rows]


@app.get('/health', response_model=HealthOut, responses=RESPONSES)
async def health():
    async with engine.connect() as conn:
        await conn.execute(text('SELECT 1'))
    return {'status': 'ok', 'db': 'ok'}
