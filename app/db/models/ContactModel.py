from sqlalchemy import CheckConstraint, Text
from sqlalchemy.orm import Mapped, mapped_column

from .BaseModels import BaseModel


class ContactModel(BaseModel):
    __tablename__ = "telegram_contacts"
    __table_args__ = (
        CheckConstraint("btrim(first_name) <> ''", name="ck_telegram_contacts_first_name"),
        CheckConstraint(
            "NULLIF(btrim(phone), '') IS NOT NULL OR username IS NOT NULL",
            name="ck_telegram_contacts_phone_or_username",
        ),
        CheckConstraint(
            "username LIKE '@_%' AND username = btrim(username)",
            name="ck_telegram_contacts_username",
        ),
    )

    first_name: Mapped[str] = mapped_column(Text)
    last_name: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    username: Mapped[str | None] = mapped_column(Text)
