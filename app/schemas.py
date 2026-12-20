from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


#данные при создании рекламации
class ClaimCreate(BaseModel):
    model_config = ConfigDict(extra='forbid')
    supplier: str = Field(min_length=1, max_length=200)
    product: str = Field(min_length=1, max_length=200)
    batch: str = Field(min_length=1, max_length=100)
    quantity: int = Field(gt=0)
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    defect: str = Field(min_length=1)


class ClaimOut(ClaimCreate):
    id: UUID
    number: str
    status: str
    created_at: datetime
    updated_at: datetime
    warehouse_ok: bool | None
    legal_ok: bool | None


#данные для действия и доработки
class ActionIn(BaseModel):
    model_config = ConfigDict(extra='forbid')
    comment: str | None = None
    supplier: str | None = Field(default=None, min_length=1, max_length=200)
    product: str | None = Field(default=None, min_length=1, max_length=200)
    batch: str | None = Field(default=None, min_length=1, max_length=100)
    quantity: int | None = Field(default=None, gt=0)
    amount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    defect: str | None = Field(default=None, min_length=1)
    warehouse_ok: bool | None = None
    legal_ok: bool | None = None


class ClaimList(BaseModel):
    items: list[ClaimOut]
    total: int


class ActionList(BaseModel):
    actions: list[str]


class HistoryOut(BaseModel):
    id: int
    claim_id: UUID
    action: str
    from_status: str | None
    to_status: str
    actor_role: str
    actor: str
    comment: str | None
    occurred_at: datetime


class HealthOut(BaseModel):
    status: Literal['ok']
    db: Literal['ok']


class ErrorOut(BaseModel):
    error: str
    detail: str
