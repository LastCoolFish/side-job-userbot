import os
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock
from uuid import uuid4

from sqlalchemy import URL, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from telethon.tl.types import User

from app.db.models import TelegramMessageEventModel as Event, TelegramMessageModel as Message
from app.db.models.TelegramMessageModel import hash_message
from app.db.schema import prepare_schema
from app.handlers.messages import create_message_handler, create_edit_handler, create_delete_handler
from app.repositories.MessageRepository import MessageRepository


class EventTests(IsolatedAsyncioTestCase):
    async def test_history(self):
        env = os.environ
        schema = "test_" + uuid4().hex
        engine = create_async_engine(URL.create(
            "postgresql+asyncpg", host=env["POSTGRES_HOST"], port=int(env["POSTGRES_PORT"]),
            database=env["POSTGRES_DB"], username=env["POSTGRES_USER"],
            password=env["POSTGRES_PASSWORD"],
        ))
        self.addAsyncCleanup(engine.dispose)
        # One connection and an outer rollback isolate every DDL and data change.
        async with engine.connect() as conn:
            await conn.exec_driver_sql(f"CREATE SCHEMA {schema}")
            await conn.exec_driver_sql(f"SET LOCAL search_path TO {schema}")
            await conn.run_sync(prepare_schema)
            await conn.exec_driver_sql("INSERT INTO telegram_sources(chat_id) VALUES (-1)")
            await conn.exec_driver_sql(
                "INSERT INTO telegram_contacts(id,first_name,username) VALUES (9, 'Test', '@test')"
            )
            await conn.exec_driver_sql("ALTER TABLE telegram_messages DROP COLUMN text_hash")
            await conn.exec_driver_sql(
                "INSERT INTO telegram_messages(chat_id,message_id,sender_id,sent_at,text) "
                "VALUES (-1,1,9,now(),'a   b')"
            )
            await conn.run_sync(prepare_schema)
            await conn.run_sync(prepare_schema)
            sessions = async_sessionmaker(conn, join_transaction_mode="create_savepoint")
            repo = MessageRepository(sessions)
            sources = SimpleNamespace(chat_ids={-1})
            now = datetime.now(timezone.utc)
            msg = SimpleNamespace(reply_to=SimpleNamespace(reply_to_msg_id=1), edit_date=now)
            event = SimpleNamespace(
                id=2, chat_id=-1, sender_id=9, raw_text="reply", message=msg, date=now,
                get_sender=AsyncMock(return_value=User(id=9, first_name="Test", username="test")),
                get_chat=AsyncMock(return_value=None),
            )
            on_new = create_message_handler(repo, sources)
            await on_new(event)
            await on_new(event)
            event.id = 1
            for body in ["original edit", "original edit", "last"]:
                event.raw_text = body
                await create_edit_handler(repo, sources)(event)
            on_delete = create_delete_handler(repo, sources)
            for chat in [None, -2, -1, -1]:
                await on_delete(SimpleNamespace(chat_id=chat, deleted_ids=[1, 999]))
            async with sessions() as session:
                original = await session.get(Message, (-1, 1))
                self.assertEqual(original.text, "a   b")
                self.assertEqual(original.text_hash, hash_message("a b"))
                self.assertEqual((await session.get(Message, (-1, 2))).text_hash, hash_message("reply"))
                history = list(await session.scalars(select(Event).order_by(Event.recorded_at)))
                self.assertEqual([(e.kind, e.text) for e in history], [
                    ("reply", "reply"), ("edited", "original edit"),
                    ("edited", "last"), ("deleted", "last"),
                ])
                self.assertEqual(history[0].event_message_id, 2)
                self.assertEqual(history[0].actor_id, 9)
