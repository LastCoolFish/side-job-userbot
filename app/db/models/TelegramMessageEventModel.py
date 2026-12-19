from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger, CheckConstraint, DateTime, Enum, ForeignKeyConstraint, Index, Text,
    UniqueConstraint, text as sql,
)
from sqlalchemy.orm import Mapped, mapped_column

from .BaseModels import Base


class TelegramMessageEventModel(Base):
    __tablename__ = "telegram_message_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["chat_id", "message_id"],
            ["telegram_messages.chat_id", "telegram_messages.message_id"],
        ),
        CheckConstraint(
            "(kind = 'reply') = (event_message_id IS NOT NULL)",
            name="ck_reply_message_id",
        ),
        CheckConstraint("kind = 'deleted' OR text IS NOT NULL", name="ck_event_text"),
        UniqueConstraint("chat_id", "event_message_id"),
        Index("ix_event_history", "chat_id", "message_id", "occurred_at"),
        Index("uq_deleted_message", "chat_id", "message_id",
              unique=True, postgresql_where=sql("kind = 'deleted'")),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    chat_id: Mapped[int] = mapped_column(BigInteger)
    message_id: Mapped[int] = mapped_column(BigInteger)
    kind: Mapped[str] = mapped_column(Enum("edited", "reply", "deleted", name="message_event_kind"))
    event_message_id: Mapped[int | None] = mapped_column(BigInteger)
    actor_id: Mapped[int | None] = mapped_column(BigInteger)
    text: Mapped[str | None] = mapped_column(Text)
    # Telegram timestamps have second precision. Keep receipt order for ties.
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=sql("clock_timestamp()")
    )
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
