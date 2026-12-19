from datetime import datetime, timezone

from sqlalchemy import select, update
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

    async def sync_dialogs(self, dialogs: dict[int, tuple[str, str]]) -> None:
        checked_at = datetime.now(timezone.utc)
        async with self.session_factory.begin() as session:
            if dialogs:
                statement = insert(TelegramSourceModel).values([
                    dict(chat_id=chat_id, name=name, channel_type=kind, enabled=False,
                         is_accessible=True, access_checked_at=checked_at)
                    for chat_id, (name, kind) in dialogs.items()
                ])
                await session.execute(statement.on_conflict_do_update(
                    index_elements=[TelegramSourceModel.chat_id],
                    set_={
                        "name": statement.excluded.name,
                        "channel_type": statement.excluded.channel_type,
                        "is_accessible": True,
                        "access_checked_at": checked_at,
                    },
                ))
            await session.execute(
                update(TelegramSourceModel)
                .where(TelegramSourceModel.chat_id.not_in(list(dialogs)))
                .values(is_accessible=False, access_checked_at=checked_at)
            )

    async def active_chat_ids(self) -> frozenset[int]:
        statement = select(TelegramSourceModel.chat_id).where(
            TelegramSourceModel.enabled.is_(True)
        )
        async with self.session_factory() as session:
            return frozenset(await session.scalars(statement))
