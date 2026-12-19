from sqlalchemy import BigInteger, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from .BaseModels import Base


class TelegramTopicModel(Base):
    __tablename__ = "telegram_topics"

    chat_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("telegram_sources.chat_id"), primary_key=True, autoincrement=False
    )
    topic_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    theme_name: Mapped[str | None] = mapped_column(Text, ForeignKey("themes.name"))
