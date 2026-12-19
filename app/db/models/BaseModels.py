from sqlalchemy import BigInteger
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base model for all tables used to fetch metadata."""

    __abstract__ = True


class IdMixin:
    """Adds an externally assigned Telegram ID as the primary key."""

    __abstract__ = True
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)


class BaseModel(Base, IdMixin):
    __abstract__ = True
