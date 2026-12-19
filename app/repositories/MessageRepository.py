from datetime import datetime

from sqlalchemy import func, select

from app.db.models import TelegramMessageEventModel as Event
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import ContactModel, TelegramMessageModel, TelegramTopicModel


class MessageRepository:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self.session_factory = session_factory

    async def save_message(
        self,
        *,
        chat_id: int,
        message_id: int,
        topic_id: int | None,
        sender: ContactModel,
        sent_at: datetime,
        text: str,
    ) -> None:
        statement = (
            insert(TelegramMessageModel)
            .values(
                chat_id=chat_id,
                message_id=message_id,
                topic_id=topic_id,
                sender_id=sender.id,
                sent_at=sent_at,
                text=text,
            )
            .on_conflict_do_nothing(
                index_elements=[TelegramMessageModel.chat_id, TelegramMessageModel.message_id]
            )
        )
        async with self.session_factory.begin() as session:
            if sender.phone or sender.username:
                contact_insert = insert(ContactModel).values(
                    id=sender.id,
                    first_name=sender.first_name,
                    last_name=sender.last_name,
                    phone=sender.phone,
                    username=sender.username,
                )
                await session.execute(
                    contact_insert.on_conflict_do_update(
                        index_elements=[ContactModel.id],
                        set_={
                            "first_name": contact_insert.excluded.first_name,
                            "last_name": contact_insert.excluded.last_name,
                            "phone": func.coalesce(
                                contact_insert.excluded.phone, ContactModel.phone
                            ),
                            "username": func.coalesce(
                                contact_insert.excluded.username, ContactModel.username
                            ),
                        },
                    )
                )
            elif await session.get(ContactModel, sender.id) is None:
                return

            if topic_id is not None:
                await session.execute(
                    insert(TelegramTopicModel)
                    .values(chat_id=chat_id, topic_id=topic_id)
                    .on_conflict_do_nothing(
                        index_elements=[TelegramTopicModel.chat_id, TelegramTopicModel.topic_id]
                    )
                )
            await session.execute(statement)

    async def save_reply(
        self, chat_id: int, parent_id: int, reply_id: int, actor_id: int,
        text: str, sent_at: datetime,
    ) -> None:
        async with self.session_factory.begin() as session:
            if await session.get(TelegramMessageModel, (chat_id, parent_id)) is None:
                return
            await session.execute(
                insert(Event).values(
                    chat_id=chat_id, message_id=parent_id, kind="reply",
                    event_message_id=reply_id, actor_id=actor_id,
                    text=text, occurred_at=sent_at,
                ).on_conflict_do_nothing(index_elements=[Event.chat_id, Event.event_message_id])
            )

    async def save_change(
        self, chat_id: int, message_id: int, occurred_at: datetime,
        *, new_text: str | None = None,
    ) -> None:
        # None denotes deletion. An empty string is a cleared caption.
        async with self.session_factory.begin() as session:
            original = await session.get(
                TelegramMessageModel, (chat_id, message_id), with_for_update=True,
            )
            if original is None:
                return
            latest = await session.scalar(
                select(Event).where(
                    Event.chat_id == chat_id, Event.message_id == message_id,
                    Event.kind.in_(("edited", "deleted")),
                ).order_by((Event.kind == "deleted").desc(), Event.occurred_at.desc(),
                           Event.recorded_at.desc()).limit(1)
            )
            if latest and latest.kind == "deleted":
                return
            previous = latest.text if latest else original.text
            if new_text == previous:
                return
            session.add(Event(
                chat_id=chat_id, message_id=message_id,
                kind="deleted" if new_text is None else "edited",
                text=previous if new_text is None else new_text,
                occurred_at=occurred_at,
            ))
