from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    MetaData,
    Numeric,
    String,
    Table,
    Text,
    Uuid,
)

#допустимые статусы рекламации
STATUSES = ('draft', 'reviewing', 'revision', 'ready', 'waiting',
            'accepted', 'rejected', 'expired', 'cancelled')
metadata = MetaData()


def now():
    return datetime.now(UTC)


#таблица рекламаций
claims = Table('claims', metadata,
    Column('id', Uuid, primary_key=True),
    Column('number', String(40), unique=True, nullable=False),
    Column('status', String(20), index=True, nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False),
    Column('updated_at', DateTime(timezone=True), nullable=False),
    Column('supplier', String(200), nullable=False),
    Column('product', String(200), nullable=False),
    Column('batch', String(100), nullable=False),
    Column('quantity', Integer, nullable=False),
    Column('amount', Numeric(12, 2), nullable=False),
    Column('defect', Text, nullable=False),
    Column('warehouse_ok', Boolean),
    Column('legal_ok', Boolean),
    CheckConstraint(f'status IN {STATUSES}', name='valid_status'),
)

#таблица истории
claim_history = Table('claim_history', metadata,
    Column('id', Integer, primary_key=True),
    Column('claim_id', Uuid, ForeignKey('claims.id'), nullable=False, index=True),
    Column('action', String(40), nullable=False),
    Column('from_status', String(20)),
    Column('to_status', String(20), nullable=False),
    Column('actor_role', String(20), nullable=False),
    Column('actor', String(200), nullable=False),
    Column('comment', Text),
    Column('occurred_at', DateTime(timezone=True), nullable=False),
)
