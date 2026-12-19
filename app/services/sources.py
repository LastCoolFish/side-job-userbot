import asyncio
import logging

from sqlalchemy.exc import SQLAlchemyError

from app.repositories.SourceRepository import SourceRepository


logger = logging.getLogger(__name__)


class ActiveSources:
    def __init__(self, repository: SourceRepository) -> None:
        self.repository = repository
        self.chat_ids: frozenset[int] = frozenset()

    async def refresh(self) -> None:
        self.chat_ids = await self.repository.active_chat_ids()

    async def poll(self, interval: int) -> None:
        while True:
            await asyncio.sleep(interval)
            try:
                await self.refresh()
            except (SQLAlchemyError, OSError):
                logger.exception("Could not refresh Telegram sources")
