from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    false,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.database import Base

class CityMapping(Base):
    __tablename__ = "city_mapping"

    user_input: Mapped[str] = mapped_column(String(100), nullable=False, primary_key=True)
    resolved_name: Mapped[str] = mapped_column(String(100), nullable=False)

class Cities(Base):
    __tablename__ = "cities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)

class ReactionType(str, Enum):
    LIKE = "like"
    DISLIKE = "dislike"
    LIKE_AND_MESSAGE = "like_and_message"

class MediaType(Enum):
    PHOTO = "photo"
    VIDEO = "video"
    CIRCLE = "circle"

class User(Base):
    __tablename__ = "users"
    __table_args__ = (Index("ix_users_feed", "city", "is_active", "is_banned", "age"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tg_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    gender: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=True)
    looking_for: Mapped[str] = mapped_column(String(255), nullable=False)
    rating: Mapped[Decimal] = mapped_column(
         Numeric(precision=10, scale=4),
         default=Decimal("0.0000"),
         server_default="0.0000",
         nullable=False
    )
    media: Mapped[list["UserMedia"]] = relationship(
        back_populates="user",
        # order_by="UserMedia.position",
        cascade="all, delete-orphan",
    )
    premium_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true(), nullable=False)
    is_banned: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    #show age city looking_for tg_id

    @property
    def is_premium(self) -> bool:
        return self.premium_until is not None and self.premium_until > datetime.now(timezone.utc)
    @property
    def show_aclt(self):
        return {"age": self.age, "city": self.city, "looking_for": self.looking_for, "tg_id": self.tg_id}

    @property
    def show_userid(self):
        return self.id


    @property
    def show_form(self):
        return self.name, self.age, self.city, self.description



    def __repr__(self):
        return (f"<User:\n"
                f" ID:{self.id}\n TG_ID:{self.tg_id}\n NAME:{self.name}\n"
                f"AGE:{self.age}\n GENDER:{self.gender}\n CITY:{self.city}\n "
                f"DESCRIPTION:{self.description}\n LOOKING_FOR:{self.looking_for}\n"
                f" \n RATING:{self.rating}\n>")

    def __iter__(self):
        for col in self.__table__.columns:
            yield col.name, getattr(self, col.name)


class UserMedia(Base):

    __tablename__ = "user_media"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    media_type: Mapped[MediaType] = mapped_column( nullable=False)
    file_id: Mapped[str] = mapped_column(String(255), nullable=False)
    user: Mapped["User"] = relationship(back_populates="media")


    @property
    def return_user_media(self):
        return self.file_id

    def __repr__(self):
        return f"<UserMedia id={self.id} user_id={self.user_id} type={self.media_type} file_id={self.file_id}>"

    def __iter__(self):
        for col in self.__table__.columns:
            yield col.name, getattr(self, col.name)


class Action(Base):
    __tablename__ = "actions"
    __table_args__ = (
        UniqueConstraint("from_user_id", "to_user_id", name="uq_from_to_user"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    from_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    to_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reaction: Mapped[ReactionType] = mapped_column(nullable=False)
    message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    from_user: Mapped['User'] = relationship(foreign_keys=[from_user_id])
    to_user: Mapped['User'] = relationship(foreign_keys=[to_user_id])

class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    charge_id: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    stars: Mapped[int] = mapped_column(Integer, nullable=False)
    days: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (UniqueConstraint("from_user_id", "to_user_id", name="uq_report_pair"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    from_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    to_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(String(50), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())