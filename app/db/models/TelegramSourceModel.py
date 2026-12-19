from datetime import datetime

from sqlalchemy import DateTime, BigInteger, Boolean, Text, true
from sqlalchemy.orm import Mapped, mapped_column

from .BaseModels import Base


class TelegramSourceModel(Base):
    __tablename__ = "telegram_sources"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    enabled: Mapped[bool] = mapped_column(Boolean, server_default=true())
    name: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(Text)
    channel_type: Mapped[str | None] = mapped_column(Text)
    is_accessible: Mapped[bool | None] = mapped_column(Boolean)
    access_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
