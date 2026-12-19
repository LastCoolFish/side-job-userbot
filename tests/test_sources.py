from datetime import datetime, timezone
from types import SimpleNamespace

from telethon.tl.types import Channel, Chat, ChatPhotoEmpty, User

from app.db.models import TelegramSourceModel as Source
from app.repositories.SourceRepository import SourceRepository
from app.services.sources import sync_dialogs
from db_case import DatabaseTestCase


class DialogClient:
    def __init__(self, dialogs, fail=False):
        self.dialogs = dialogs
        self.fail = fail

    async def iter_dialogs(self, *, ignore_migrated):
        for chat_id, entity in self.dialogs.items():
            yield SimpleNamespace(id=chat_id, entity=entity)
        if self.fail:
            raise OSError("second page failed")


class SyncTests(DatabaseTestCase):
    async def test_sync(self):
        repo = SourceRepository(self.sessions)
        await repo.seed({-1})
        now = datetime.now(timezone.utc)
        photo = ChatPhotoEmpty()
        group = Chat(1, "Group", photo, 2, now, 1)
        dialogs = {
            -1: group,
            -1000000000002: Channel(2, "Forum", photo, now, megagroup=True),
            -1000000000003: Channel(3, "News", photo, now, broadcast=True),
            4: User(4),
            -5: Chat(5, "Left", photo, 2, now, 1, left=True),
        }
        await sync_dialogs(DialogClient(dialogs), repo)
        self.assertEqual(await repo.active_chat_ids(), {-1})
        async with self.sessions() as session:
            self.assertIsNone(await session.get(Source, 4))
            self.assertIsNone(await session.get(Source, -5))
            self.assertEqual((await session.get(Source, -1000000000002)).channel_type, "megagroup")
            self.assertEqual((await session.get(Source, -1000000000003)).channel_type, "broadcast")
            checked = (await session.get(Source, -1)).access_checked_at
        with self.assertRaises(OSError):
            await sync_dialogs(DialogClient({4: User(4)}, fail=True), repo)
        async with self.sessions() as session:
            self.assertEqual((await session.get(Source, -1)).access_checked_at, checked)
        await sync_dialogs(DialogClient({}), repo)
        async with self.sessions() as session:
            source = await session.get(Source, -1)
            self.assertTrue(source.enabled)
            self.assertFalse(source.is_accessible)
        group.title = "Renamed"
        await sync_dialogs(DialogClient(dialogs), repo)
        async with self.sessions() as session:
            source = await session.get(Source, -1)
            self.assertEqual(source.name, "Renamed")
            self.assertTrue(source.is_accessible)
            self.assertTrue(source.enabled)
