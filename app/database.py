import os

from sqlalchemy import URL
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

#подключение к postgresql
url = URL.create('postgresql+asyncpg', username='postgres',
                 password=os.getenv('POSTGRES_PASSWORD'),
                 host=os.getenv('POSTGRES_HOST', 'localhost'), database='claims')
engine = create_async_engine(url, pool_pre_ping=True, poolclass=NullPool)
