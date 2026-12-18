import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, computed_field, field_validator, model_validator

from .services.catalog import SOURCE_BY_ID, SOURCES, TOPICS
from .services.age_gate import MIN_AGE, access_status
from .services.zodiac import age_on, zodiac_of

Language = Literal["en", "ru"]
Topic = Literal["world", "technology", "science", "business", "sport"]
HEX = r"^#[0-9a-fA-F]{6}$"
TIME = r"^([01]\d|2[0-3]):[0-5]\d$"


# ---------- auth / profile ----------
def _check_birth(v: date) -> date:
    if v >= date.today() or v.year < 1900:
        raise ValueError("birth_date must be in the past")
    return v


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=80)
    birth_date: date
    country: str = Field(min_length=2, max_length=2)
    language: Language = "en"
    topics: list[Topic] = Field(default_factory=list)  # required from the minimum age, ignored below it
    source_ids: list[str] = Field(default_factory=list)  # empty -> every feed of the chosen topics

    @field_validator("country")
    @classmethod
    def _country(cls, v: str) -> str:
        return v.upper()

    @field_validator("birth_date")
    @classmethod
    def _birth(cls, v: date) -> date:
        return _check_birth(v)

    @model_validator(mode="after")
    def _news_settings(self):
        unknown = [s for s in self.source_ids if s not in SOURCE_BY_ID]
        if unknown:
            raise ValueError(f"unknown sources: {unknown}")
        if access_status(self.birth_date) != "ok":  # news and entertainment are not offered, so nothing is stored for them
            self.topics, self.source_ids = [], []
        elif not self.topics:
            raise ValueError("choose at least one interest")
        elif not self.source_ids:
            self.source_ids = [s["id"] for s in SOURCES if s["topic"] in self.topics]
        return self


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class ProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    birth_date: date | None = None
    country: str | None = Field(default=None, min_length=2, max_length=2)
    language: Language | None = None
    topics: list[Topic] | None = Field(default=None, min_length=1)
    source_ids: list[str] | None = None

    @field_validator("birth_date")
    @classmethod
    def _birth(cls, v):
        return None if v is None else _check_birth(v)

    @field_validator("source_ids")
    @classmethod
    def _known(cls, v):
        if v is not None and any(s not in SOURCE_BY_ID for s in v):
            raise ValueError("unknown source id")
        return v


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    name: str
    birth_date: date
    country: str
    language: str
    topics: list[str]
    source_ids: list[str]

    @computed_field
    @property
    def age(self) -> int:
        return age_on(self.birth_date, date.today())

    @computed_field
    @property
    def zodiac(self) -> str:
        return zodiac_of(self.birth_date)

    @computed_field
    @property
    def access(self) -> str:
        """'ok' | 'age_restricted' | 'birth_date_required': whether news and entertainment are available."""
        return access_status(self.birth_date)

    @computed_field
    @property
    def min_age(self) -> int:
        return MIN_AGE


class TokenOut(BaseModel):
    access_token: str
    user: UserOut


# ---------- events ----------
class EventBase(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    notes: str = Field(default="", max_length=1000)
    color: str = Field(default="#0E7C73", pattern=HEX)
    all_day: bool = True
    start_time: str | None = Field(default=None, pattern=TIME)
    end_time: str | None = Field(default=None, pattern=TIME)
    freq: Literal["none", "daily", "weekly", "monthly", "yearly"] = "none"
    interval: int = Field(default=1, ge=1, le=365)
    byweekday: list[int] | None = None
    until: date | None = None
    count: int | None = Field(default=None, ge=1, le=1000)

    @field_validator("byweekday")
    @classmethod
    def _weekdays(cls, v):
        if v is not None and (not v or any(d < 0 or d > 6 for d in v)):
            raise ValueError("byweekday must contain numbers 0..6")
        return sorted(set(v)) if v else v

    @model_validator(mode="after")
    def _consistency(self):
        if self.count and self.until:
            raise ValueError("use either count or until")
        if self.all_day:
            self.start_time = self.end_time = None
        return self


class EventCreate(EventBase):
    start_date: date | None = None
    dates: list[date] | None = Field(default=None, max_length=62)  # multi-date: one event per date

    @model_validator(mode="after")
    def _dates(self):
        if not self.start_date and not self.dates:
            raise ValueError("start_date or dates is required")
        if self.dates and len(set(self.dates)) > 1 and self.freq != "none":
            raise ValueError("repeat is only available for a single date")
        return self


class EventUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    notes: str | None = Field(default=None, max_length=1000)
    color: str | None = Field(default=None, pattern=HEX)
    all_day: bool | None = None
    start_time: str | None = Field(default=None, pattern=TIME)
    end_time: str | None = Field(default=None, pattern=TIME)
    start_date: date | None = None
    freq: Literal["none", "daily", "weekly", "monthly", "yearly"] | None = None
    interval: int | None = Field(default=None, ge=1, le=365)
    byweekday: list[int] | None = None
    until: date | None = None
    count: int | None = Field(default=None, ge=1, le=1000)


class EventOut(EventBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    start_date: date
    group_id: str | None = None


class DeleteOut(BaseModel):
    deleted: Literal["occurrence", "following", "series"]


class OccurrenceOut(BaseModel):
    event_id: int
    date: date
    title: str
    notes: str
    color: str
    all_day: bool
    start_time: str | None
    end_time: str | None
    recurring: bool
    group_id: str | None


class HolidayOut(BaseModel):
    date: date
    name: str


class BirthdayOut(BaseModel):
    date: date
    age: int


class CalendarOut(BaseModel):
    occurrences: list[OccurrenceOut]
    holidays: list[HolidayOut]
    birthdays: list[BirthdayOut]


class ClearDaysIn(BaseModel):
    dates: list[date] = Field(min_length=1, max_length=62)


# ---------- habits ----------
class HabitIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    color: str = Field(default="#0E7C73", pattern=HEX)


class HabitOut(BaseModel):
    id: int
    name: str
    color: str
    streak: int
    total_done: int
    done_dates: list[date]  # last 120 days


class ToggleIn(BaseModel):
    day: date | None = None


# ---------- news ----------
_TG_NAME = r"[A-Za-z][A-Za-z0-9_]{4,31}"
_TG_LINK = re.compile(rf"^(?:https?://)?(?:www\.)?(?:t|telegram)\.me/(?:s/)?({_TG_NAME})(?:/\d+)?/?(?:[?#].*)?$", re.IGNORECASE)
_TG_PLAIN = re.compile(rf"^@?({_TG_NAME})$")


_TG_RESERVED = {"joinchat", "addstickers", "addemoji", "addtheme", "setlanguage", "share", "proxy", "socks", "confirmphone", "login", "boost", "giftcode", "contact", "invoice"}


def parse_channel(raw: str) -> str | None:
    """Channel name from '@name', 'name', 't.me/name', 'https://t.me/s/name'. Invite links (t.me/+..., joinchat) are not public channels."""
    raw = raw.strip()
    m = _TG_PLAIN.match(raw) or _TG_LINK.match(raw)
    name = m.group(1) if m else None
    return None if name and name.lower() in _TG_RESERVED else name


class TelegramIn(BaseModel):
    username: str = Field(min_length=1, max_length=200)  # accepts a name or a link
    topic: Topic

    @field_validator("username")
    @classmethod
    def _normalise(cls, v: str) -> str:
        name = parse_channel(v)
        if not name:
            raise ValueError("not a public Telegram channel name or link")
        return name


class TelegramOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    topic: str


class ArticleOut(BaseModel):
    id: str
    title: str
    url: str
    summary: str
    published: datetime
    source_id: str
    source_name: str
    topic: str
    score: float
    topic_weight: float
    source_weight: float
    freshness: float
    language_factor: float
    demo: bool = False


class NewsOut(BaseModel):
    items: list[ArticleOut]
    errors: list[str]
    sample_sources: list[str]
    next_cursor: str | None = None  # pass back as ?cursor= to get the next page
    has_more: bool = False
    server_time: datetime  # pass back as ?since= to /news/updates


class FeedbackIn(BaseModel):
    action: Literal["click", "interesting", "not_interesting"]
    article_id: str = Field(min_length=1, max_length=32)
    title: str = Field(max_length=300)
    topic: Topic
    source_id: str = Field(max_length=64)


# ---------- entertainment ----------
class TarotDrawIn(BaseModel):
    day: date
    slot: int = Field(ge=0, le=6)


class DiceIn(BaseModel):
    sides: Literal[4, 6, 8, 10, 12, 20] = 6
