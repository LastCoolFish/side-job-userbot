from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import URL
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from .schema import prepare_schema


@asynccontextmanager
async def open_database(
    *, host: str, port: int, database: str, user: str, password: str
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    url = URL.create(
        "postgresql+asyncpg",
        host=host,
        port=port,
        database=database,
        username=user,
        password=password,
    )
    engine = create_async_engine(
        url,
        hide_parameters=True,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=0,
    )
    try:
        async with engine.begin() as connection:
            await connection.run_sync(prepare_schema)
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()
