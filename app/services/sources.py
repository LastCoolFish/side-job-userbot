import asyncio
import logging

from sqlalchemy.exc import SQLAlchemyError
from telethon import TelegramClient
from telethon.errors import FloodWaitError
from telethon.tl.types import Channel, Chat

from app.repositories.SourceRepository import SourceRepository


logger = logging.getLogger(__name__)


async def sync_dialogs(client: TelegramClient, repository: SourceRepository) -> None:
    # Only publish a complete snapshot. Never mark missing chats on a failed page.
    dialogs = {}
    async for dialog in client.iter_dialogs(ignore_migrated=True):
        entity = dialog.entity
        if isinstance(entity, Chat):
            if entity.left or entity.deactivated:
                continue
            kind = "group"
        elif isinstance(entity, Channel):
            if entity.left or getattr(entity, "monoforum", False):
                continue
            kind = "megagroup" if entity.megagroup or entity.gigagroup else "broadcast"
        else:
            continue
        dialogs[dialog.id] = (entity.title, kind)

    await repository.sync_dialogs(dialogs)
    logger.info("Synced %d Telegram groups and channels", len(dialogs))


async def poll_dialogs(client: TelegramClient, repository: SourceRepository) -> None:
    while True:
        delay = 30 * 60
        try:
            await sync_dialogs(client, repository)
        except FloodWaitError as error:
            delay = max(delay, error.seconds)
            logger.warning("Telegram rate limit, next dialog sync in %d seconds", delay)
        except Exception:
            logger.exception("Could not sync Telegram dialogs, keeping previous snapshot")
        await asyncio.sleep(delay)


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
