from datetime import date, datetime, timezone

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    name: Mapped[str] = mapped_column(String(80))
    birth_date: Mapped[date] = mapped_column(Date)
    country: Mapped[str] = mapped_column(String(2))
    language: Mapped[str] = mapped_column(String(2), default="en")
    topics: Mapped[list] = mapped_column(JSON, default=list)
    source_ids: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Event(Base):
    """A calendar entry. Recurrence lives on the row, removed dates live in EventException."""

    __tablename__ = "events"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    group_id: Mapped[str | None] = mapped_column(String(36), nullable=True)  # events created together by multi-date select
    title: Mapped[str] = mapped_column(String(200))
    notes: Mapped[str] = mapped_column(String(1000), default="")
    color: Mapped[str] = mapped_column(String(7), default="#0E7C73")
    all_day: Mapped[bool] = mapped_column(Boolean, default=True)
    start_time: Mapped[str | None] = mapped_column(String(5), nullable=True)
    end_time: Mapped[str | None] = mapped_column(String(5), nullable=True)
    start_date: Mapped[date] = mapped_column(Date)
    freq: Mapped[str] = mapped_column(String(8), default="none")  # none|daily|weekly|monthly|yearly
    interval: Mapped[int] = mapped_column(Integer, default=1)
    byweekday: Mapped[list | None] = mapped_column(JSON, nullable=True)  # 0=Mon..6=Sun
    until: Mapped[date | None] = mapped_column(Date, nullable=True)
    count: Mapped[int | None] = mapped_column(Integer, nullable=True)

    exceptions: Mapped[list["EventException"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class EventException(Base):
    """One removed occurrence of a recurring event."""

    __tablename__ = "event_exceptions"
    __table_args__ = (UniqueConstraint("event_id", "day"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), index=True)
    day: Mapped[date] = mapped_column(Date)


class Habit(Base):
    __tablename__ = "habits"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    color: Mapped[str] = mapped_column(String(7), default="#0E7C73")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    logs: Mapped[list["HabitLog"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class HabitLog(Base):
    __tablename__ = "habit_logs"
    __table_args__ = (UniqueConstraint("habit_id", "day"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    habit_id: Mapped[int] = mapped_column(ForeignKey("habits.id", ondelete="CASCADE"), index=True)
    day: Mapped[date] = mapped_column(Date)


class TelegramChannel(Base):
    __tablename__ = "telegram_channels"
    __table_args__ = (UniqueConstraint("user_id", "username"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    username: Mapped[str] = mapped_column(String(32))
    topic: Mapped[str] = mapped_column(String(20))


class Weight(Base):
    """Adapted weight. A missing row means the initial value (1.0)."""

    __tablename__ = "weights"
    __table_args__ = (UniqueConstraint("user_id", "kind", "key"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(10))  # topic | source
    key: Mapped[str] = mapped_column(String(64))
    value: Mapped[float] = mapped_column()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AdaptationEvent(Base):
    """Audit log: which action changed which weights, so the effect is visible to the user."""

    __tablename__ = "adaptation_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    action: Mapped[str] = mapped_column(String(10))
    article_id: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(String(300))
    topic: Mapped[str] = mapped_column(String(20))
    source_key: Mapped[str] = mapped_column(String(64))
    deltas: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class HiddenArticle(Base):
    __tablename__ = "hidden_articles"
    __table_args__ = (UniqueConstraint("user_id", "article_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    article_id: Mapped[str] = mapped_column(String(32))


class TarotDraw(Base):
    """One card per user per day. Re-opening the day shows the same card."""

    __tablename__ = "tarot_draws"
    __table_args__ = (UniqueConstraint("user_id", "day"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    day: Mapped[date] = mapped_column(Date)
    slot: Mapped[int] = mapped_column(Integer)
    card_id: Mapped[int] = mapped_column(Integer)
    reversed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DiceRoll(Base):
    __tablename__ = "dice_rolls"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    sides: Mapped[int] = mapped_column(Integer)
    result: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Article(Base):
    """Every article ever fetched, shared by all users. Topic is NOT stored: it comes from each user's own source settings.

    Datetimes here are naive UTC. `demo` rows come from the offline sample data and are never mixed with real news.
    """

    __tablename__ = "articles"
    __table_args__ = (Index("ix_articles_source_pub", "source_id", "demo", "published"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True)  # sha1 of the canonical URL
    source_id: Mapped[str] = mapped_column(String(64), index=True)
    title: Mapped[str] = mapped_column(String(300))
    url: Mapped[str] = mapped_column(String(1000))
    summary: Mapped[str] = mapped_column(String(500), default="")
    published: Mapped[datetime] = mapped_column(DateTime)
    ext_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # Telegram message number
    demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, index=True)  # when we first saw it


class SourceState(Base):
    """How far back a Telegram channel has been read. RSS feeds have no archive to walk."""

    __tablename__ = "source_state"
    source_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    oldest_ext_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    exhausted: Mapped[bool] = mapped_column(Boolean, default=False)
