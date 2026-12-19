import os
from unittest import IsolatedAsyncioTestCase
from uuid import uuid4

from sqlalchemy import URL
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.schema import prepare_schema


class DatabaseTestCase(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        env = os.environ
        schema = "test_" + uuid4().hex
        engine = create_async_engine(URL.create(
            "postgresql+asyncpg", host=env["POSTGRES_HOST"], port=int(env["POSTGRES_PORT"]),
            database=env["POSTGRES_DB"], username=env["POSTGRES_USER"],
            password=env["POSTGRES_PASSWORD"],
        ))
        self.addAsyncCleanup(engine.dispose)
        # One connection and an outer rollback isolate every DDL and data change.
        conn = await engine.connect()
        self.addAsyncCleanup(conn.close)
        await conn.exec_driver_sql(f"CREATE SCHEMA {schema}")
        await conn.exec_driver_sql(f"SET LOCAL search_path TO {schema}")
        await conn.run_sync(prepare_schema)
        self.conn = conn
        self.sessions = async_sessionmaker(conn, join_transaction_mode="create_savepoint")
