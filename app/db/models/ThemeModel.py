from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column

from .BaseModels import Base


class ThemeModel(Base):
    __tablename__ = "themes"

    name: Mapped[str] = mapped_column(Text, primary_key=True)
