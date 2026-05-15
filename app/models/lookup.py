from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.mixins import TimestampMixin


class LookupBase(TimestampMixin):
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)


class StoreBrand(LookupBase, Base):
    __tablename__ = "store_brands"


class StoreType(LookupBase, Base):
    __tablename__ = "store_types"


class City(LookupBase, Base):
    __tablename__ = "cities"


class State(LookupBase, Base):
    __tablename__ = "states"


class Country(LookupBase, Base):
    __tablename__ = "countries"


class Region(LookupBase, Base):
    __tablename__ = "regions"

