from hashlib import sha256
from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from .BaseModels import Base


def hash_message(text: str) -> bytes:
    normalized = " ".join(text.split())
    return sha256(normalized.encode("utf-8")).digest()


class TelegramMessageModel(Base):
    __tablename__ = "telegram_messages"
    __table_args__ = (
        CheckConstraint(
            "sender_id IS NOT NULL AND sender_id > 0",
            name="ck_telegram_messages_sender_id",
        ),
    )

    chat_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("telegram_sources.chat_id", name="fk_message_source"),
        primary_key=True, autoincrement=False,
    )
    message_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    topic_id: Mapped[int | None] = mapped_column(BigInteger)
    sender_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("telegram_contacts.id", name="fk_telegram_messages_sender_id")
    )
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    text: Mapped[str] = mapped_column(Text)
    text_hash: Mapped[bytes] = mapped_column(index=True, default=lambda ctx: hash_message(
        ctx.get_current_parameters()["text"]
    ))
