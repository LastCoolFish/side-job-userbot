from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import TelegramSourceModel


class SourceRepository:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self.session_factory = session_factory

    async def seed(self, chat_ids: set[int]) -> None:
        if not chat_ids:
            return

        statement = (
            insert(TelegramSourceModel)
            .values([{"chat_id": chat_id} for chat_id in chat_ids])
            .on_conflict_do_nothing(index_elements=[TelegramSourceModel.chat_id])
        )
        async with self.session_factory.begin() as session:
            await session.execute(statement)

    async def active_chat_ids(self) -> frozenset[int]:
        statement = select(TelegramSourceModel.chat_id).where(
            TelegramSourceModel.enabled.is_(True)
        )
        async with self.session_factory() as session:
            return frozenset(await session.scalars(statement))
