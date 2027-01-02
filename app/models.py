import uuid
from datetime import date as date_type
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(dt: datetime | None) -> datetime | None:
    """SQLite drops tzinfo on round-trip; reattach UTC (values are always
    stored as UTC instants) so comparisons/serialization stay correct."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class UTCDateTime(TypeDecorator):
    """SQLite keeps the digits of a datetime but not its offset, so 10:00+02:00
    would come back as 10:00 UTC. Convert before storing; attach UTC on reading."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else as_utc(value).replace(tzinfo=None)

    def process_result_value(self, value, dialect):
        return as_utc(value)


class Child(Base):
    __tablename__ = "children"

    id: Mapped[int] = mapped_column(primary_key=True)
    uid: Mapped[str] = mapped_column(String(32), unique=True, default=lambda: new_uid())
    name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    birth_date: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    birth_time: Mapped[str | None] = mapped_column(String(5), nullable=True)  # HH:MM where the child was born
    birth_weight_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    birth_length_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    sex: Mapped[str | None] = mapped_column(String(8), nullable=True)  # boy | girl
    # whose vaccination calendar applies (app/vaccine_schedules); empty = none
    country: Mapped[str | None] = mapped_column(String(2), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Person(Base):
    """A household member events can be attributed to: a name and a color for
    UI badges. A person who uses the app has an Account; one who doesn't (a
    nanny, a past entry) can still be picked as the author."""

    __tablename__ = "people"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64))
    color: Mapped[str | None] = mapped_column(String(16), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Account(Base):
    """A login, always belonging to a person (see app/auth.py for the roles)."""

    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(40), unique=True)  # lower case
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16), default="member")  # admin | member | viewer
    person_id: Mapped[int | None] = mapped_column(ForeignKey("people.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class AuthToken(Base):
    """A signed-in browser ("session") or an API key ("key"). Only the hash of
    the token is stored, so the database doesn't contain usable credentials."""

    __tablename__ = "auth_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(16))
    name: Mapped[str] = mapped_column(String(120))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    last_used_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Event(Base):
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(primary_key=True)
    # empty for types that concern the whole household (see app/children.py)
    child_id: Mapped[int | None] = mapped_column(ForeignKey("children.id"), nullable=True, index=True)
    chore_type: Mapped[str] = mapped_column(String(64), index=True)
    timestamp: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, default=utcnow, onupdate=utcnow
    )
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    person_id: Mapped[int | None] = mapped_column(
        ForeignKey("people.id", ondelete="SET NULL"), nullable=True, index=True
    )
    client_uid: Mapped[str | None] = mapped_column(String(32), nullable=True, unique=True)


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON, default=dict)


class PushSubscription(Base):
    """A browser/device registered for Web Push (one row per push endpoint).
    Which categories notify is per device: `muted_types` lists chore-type
    keys this device does NOT want pushes for - a blacklist, so chore types
    added later notify by default instead of silently staying off."""

    __tablename__ = "push_subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True)
    endpoint: Mapped[str] = mapped_column(Text, unique=True)
    p256dh: Mapped[str] = mapped_column(String(255))
    auth: Mapped[str] = mapped_column(String(255))
    lang: Mapped[str] = mapped_column(String(8), default="en")
    muted_types: Mapped[list] = mapped_column(JSON, default=list)
    # the signed-in browser it belongs to; signing that out removes it. Empty
    # for devices registered before logins existed, until they next sign in.
    token_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class ChoreTypeMeta(Base):
    """Per-chore-type display/ordering overrides - applies to both builtin
    (Python-defined) and custom (user-defined) chore types."""

    __tablename__ = "chore_type_meta"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    label_override: Mapped[str | None] = mapped_column(String(128), nullable=True)
    icon_override: Mapped[str | None] = mapped_column(String(16), nullable=True)


class CustomChoreType(Base):
    """A user-defined chore type created from the app's Settings tab. Simple
    declarative fields only (text/number/boolean/select/textarea) - no
    sessions/start-end/derived-stats behavior, which remain Python plugins
    under app/chore_types/."""

    __tablename__ = "custom_chore_types"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    label: Mapped[str] = mapped_column(String(128))
    icon: Mapped[str] = mapped_column(String(16))
    fields_json: Mapped[list] = mapped_column(JSON, default=list)
    interval_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # logged as a start (event time) and an end (`ended_at`), with a computed duration - like sleep
    has_start_end: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class QuickActionDef(Base):
    """A user-configured dashboard quick-action button for an `entries`-type
    field, e.g. "Formula +10ml" (increment) or "Formula 100ml" (absolute).
    Applied to the last matching entry of the chore type's open/last event,
    or starts a new one-entry event if none is open - see
    app/static/app.js's runFieldQuickAction()."""

    __tablename__ = "quick_action_defs"

    id: Mapped[int] = mapped_column(primary_key=True)
    chore_type_key: Mapped[str] = mapped_column(String(64), index=True)
    label: Mapped[str] = mapped_column(String(64))
    mode: Mapped[str] = mapped_column(String(16))  # "increment" | "absolute"
    entries_field: Mapped[str] = mapped_column(String(64), default="entries")
    match_field: Mapped[str] = mapped_column(String(64))
    match_value: Mapped[str] = mapped_column(String(64))
    target_field: Mapped[str] = mapped_column(String(64))
    value: Mapped[float] = mapped_column(Float)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


def new_uid() -> str:
    return uuid.uuid4().hex


class Tradition(Base):
    """A day the family marks every year, see app/traditions.py."""

    __tablename__ = "traditions"

    id: Mapped[int] = mapped_column(primary_key=True)
    uid: Mapped[str] = mapped_column(String(32), unique=True, default=new_uid)
    # empty: the whole family's
    child_id: Mapped[int | None] = mapped_column(ForeignKey("children.id"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(100))
    icon: Mapped[str] = mapped_column(String(16))
    day: Mapped[str] = mapped_column(String(16))  # a rule, see occasions.day_in
    # a photo taken the same way every year: what it should show
    photo_idea: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)


class Moment(Base):
    """Something worth remembering: a milestone, a story, a funny quote, a
    doctor's visit... One table for all of them - `kind` says which, and a
    milestone from the built-in list (app/milestones.py) also carries its
    `catalog_key`.

    `date` is a plain calendar day (not an instant): "first steps on 3 May"
    must stay 3 May whatever timezone it's looked at from. `date_precision`
    allows for "sometime in May" when filling in the past."""

    __tablename__ = "moments"

    id: Mapped[int] = mapped_column(primary_key=True)
    # stable across servers, so importing the same backup twice adds nothing
    uid: Mapped[str] = mapped_column(String(32), unique=True, default=new_uid)
    child_id: Mapped[int | None] = mapped_column(ForeignKey("children.id"), nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(32), index=True)
    catalog_key: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    category: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # the yearly day it belongs to (app/occasions.py)
    occasion: Mapped[str | None] = mapped_column(String(40), nullable=True)
    title: Mapped[str | None] = mapped_column(String(300), nullable=True)
    story: Mapped[str | None] = mapped_column(Text, nullable=True)
    place: Mapped[str | None] = mapped_column(String(300), nullable=True)
    date: Mapped[date_type] = mapped_column(Date, index=True)
    time: Mapped[str | None] = mapped_column(String(5), nullable=True)  # "HH:MM"
    date_precision: Mapped[str] = mapped_column(String(8), default="day")  # day | month | year | unknown (then `date` says nothing)
    favorite: Mapped[bool] = mapped_column(Boolean, default=False)
    person_id: Mapped[int | None] = mapped_column(
        ForeignKey("people.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)
    # deleted moments stay restorable for a while (see moments.purge_expired)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class Media(Base):
    """A photo, video or PDF. The original file is kept untouched in
    MEDIA_DIR as `<uid>.<ext>`, next to a generated `<uid>.thumb.jpg` and, for
    photos, a screen-sized `<uid>.view.jpg`."""

    __tablename__ = "media"

    id: Mapped[int] = mapped_column(primary_key=True)
    uid: Mapped[str] = mapped_column(String(32), unique=True, default=new_uid)
    moment_id: Mapped[int | None] = mapped_column(
        ForeignKey("moments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # or to a health record (the vaccination card, a rash) - never to both
    health_id: Mapped[int | None] = mapped_column(
        ForeignKey("health_records.id", ondelete="SET NULL"), nullable=True, index=True
    )
    kind: Mapped[str] = mapped_column(String(16))  # image | video | document
    mime: Mapped[str] = mapped_column(String(64))
    ext: Mapped[str] = mapped_column(String(8))
    filename: Mapped[str | None] = mapped_column(String(300), nullable=True)
    size: Mapped[int] = mapped_column(Integer, default=0)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # local time the picture was taken, from EXIF: "YYYY-MM-DDTHH:MM"
    taken_at: Mapped[str | None] = mapped_column(String(16), nullable=True)
    has_thumb: Mapped[bool] = mapped_column(Boolean, default=False)
    has_view: Mapped[bool] = mapped_column(Boolean, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    # a photo that stays in Immich (app/immich.py): its id there, and the account
    # whose key opens it. Only the previews are stored here.
    immich_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    immich_account: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    # not attached to anything since then (upload never saved, or removed from
    # its entry); the file is cleaned up after a grace period
    detached_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True, default=utcnow)


class HealthRecord(Base):
    """A vaccination, illness, medicine, dose, temperature or tooth - see
    app/health.py for what `data` holds for each kind."""

    __tablename__ = "health_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    uid: Mapped[str] = mapped_column(String(32), unique=True, default=new_uid)  # as in Moment
    child_id: Mapped[int | None] = mapped_column(ForeignKey("children.id"), nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(16), index=True)
    parent_uid: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    # calendar days, like Moment.date; `at` is the exact time of doses and readings
    date: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    person_id: Mapped[int | None] = mapped_column(ForeignKey("people.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
