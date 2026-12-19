from collections.abc import Awaitable, Callable

from datetime import datetime, timezone

from telethon import events
from telethon.tl.types import User

from app.db.models import ContactModel
from app.repositories.MessageRepository import MessageRepository
from app.services.sources import ActiveSources


def create_message_handler(
    repository: MessageRepository,
    sources: ActiveSources,
) -> Callable[[events.NewMessage.Event], Awaitable[None]]:
    async def on_message(event: events.NewMessage.Event) -> None:
        chat_id = event.chat_id
        if chat_id is None or chat_id not in sources.chat_ids:
            return

        text = event.raw_text
        if not text or not text.strip():
            return
        if event.sender_id is None or event.sender_id <= 0:
            return
        sender = await event.get_sender()
        if not isinstance(sender, User):
            return

        reply = event.message.reply_to
        parent_id = getattr(reply, "reply_to_msg_id", None)
        # A forum topic header alone is not a reply to a user message.
        topic_only = getattr(reply, "forum_topic", False) and not reply.reply_to_top_id
        if parent_id and not topic_only and not getattr(reply, "reply_to_peer_id", None):
            await repository.save_reply(chat_id, parent_id, event.id, sender.id, text, event.date)

        first_name = (sender.first_name or "").strip()
        if not first_name:
            return
        username = (sender.username or "").strip().lstrip("@")
        contact = ContactModel(
            id=sender.id,
            first_name=first_name,
            last_name=(sender.last_name or "").strip() or None,
            phone=(sender.phone or "").strip() or None,
            username=f"@{username}" if username else None,
        )
        topic_id = None
        if reply and getattr(reply, "forum_topic", False):
            topic_id = reply.reply_to_top_id or reply.reply_to_msg_id
        else:
            chat = await event.get_chat()
            if getattr(chat, "forum", False):
                topic_id = 1

        await repository.save_message(
            chat_id=chat_id,
            message_id=event.id,
            topic_id=topic_id,
            sender=contact,
            sent_at=event.date,
            text=text,
        )

    return on_message


def create_edit_handler(repository: MessageRepository, sources: ActiveSources):
    async def on_edit(event: events.MessageEdited.Event) -> None:
        if event.chat_id not in sources.chat_ids or event.raw_text is None:
            return
        await repository.save_change(
            event.chat_id, event.id, event.message.edit_date or datetime.now(timezone.utc),
            new_text=event.raw_text,
        )

    return on_edit


def create_delete_handler(repository: MessageRepository, sources: ActiveSources):
    async def on_delete(event: events.MessageDeleted.Event) -> None:
        # Without a chat ID, a channel message ID is ambiguous.
        if event.chat_id not in sources.chat_ids:
            return
        detected_at = datetime.now(timezone.utc)
        for message_id in event.deleted_ids:
            await repository.save_change(event.chat_id, message_id, detected_at)

    return on_delete
