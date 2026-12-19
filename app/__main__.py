import argparse
import asyncio
import logging
import os

from telethon import TelegramClient, events

from .db.engine import open_database
from .handlers.messages import create_delete_handler, create_edit_handler, create_message_handler
from .repositories.MessageRepository import MessageRepository
from .repositories.SourceRepository import SourceRepository
from .services.sources import ActiveSources, poll_dialogs


logger = logging.getLogger(__name__)


def required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise ValueError(f"Set {name} in the environment")
    return value


async def collect_messages(client: TelegramClient) -> None:
    seed_sources = [
        source.strip()
        for source in os.getenv("TG_SOURCE_CHATS", "").split(",")
        if source.strip()
    ]
    refresh_interval = int(os.getenv("TG_SOURCE_REFRESH_SECONDS", "5"))
    if refresh_interval < 1:
        raise ValueError("TG_SOURCE_REFRESH_SECONDS must be at least 1")

    async with open_database(
        host=required_env("POSTGRES_HOST"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        database=required_env("POSTGRES_DB"),
        user=required_env("POSTGRES_USER"),
        password=required_env("POSTGRES_PASSWORD"),
    ) as session_factory:
        chat_ids = {
            int(source)
            if source.lstrip("-").isdecimal()
            else await client.get_peer_id(source)
            for source in seed_sources
        }
        source_repository = SourceRepository(session_factory)
        await source_repository.seed(chat_ids)
        sources = ActiveSources(source_repository)
        await sources.refresh()

        repository = MessageRepository(session_factory)
        handlers = [
            (create_message_handler(repository, sources), events.NewMessage()),
            (create_edit_handler(repository, sources), events.MessageEdited()),
            (create_delete_handler(repository, sources), events.MessageDeleted()),
        ]
        for handler, builder in handlers:
            client.add_event_handler(handler, builder)
        tasks = [
            asyncio.create_task(sources.poll(refresh_interval)),
            asyncio.create_task(poll_dialogs(client, source_repository)),
        ]
        try:
            logger.info("Listening for new messages in %d chats", len(sources.chat_ids))
            await client.run_until_disconnected()
        finally:
            for handler, _ in handlers:
                client.remove_event_handler(handler)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)


async def run(login: bool) -> None:
    client = TelegramClient(
        os.getenv("TG_SESSION_PATH", "telegram"),
        int(required_env("TG_API_ID")),
        required_env("TG_API_HASH"),
        catch_up=False,
        sequential_updates=True,
    )
    try:
        if login:
            await client.start()
            logger.info("Telegram session saved")
            return

        await client.connect()
        if not await client.is_user_authorized():
            raise ValueError("Authorize first with: docker compose run --rm userbot --login")
        await collect_messages(client)
    finally:
        await client.disconnect()


def main() -> None:
    parser = argparse.ArgumentParser(description="Store new Telegram messages in PostgreSQL")
    parser.add_argument("--login", action="store_true", help="authorize and save the Telegram session")
    args = parser.parse_args()

    os.umask(0o077)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    try:
        asyncio.run(run(args.login))
    except ValueError as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
