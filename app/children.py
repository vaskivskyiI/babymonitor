"""
The children, and which one a request is about.

Every request concerns one child: the one named by the `X-Child` header (the
web page) or a `child_id` query parameter (scripts, Home Assistant), else the
first child. `ChildMiddleware` notes the choice and `current_child()` looks it
up, so the code in between doesn't have to pass it along.

What belongs to a child: its events, moments, health records, which chore
types it uses and their schedules. What belongs to the household: people and
logins, the definition of custom types, the timezone, the competition - and
events of types that aren't about one child (pumping), which have no child_id
and show up for all of them.
"""
import os
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, datetime
from typing import Optional
from urllib.parse import parse_qs

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app import media as media_store
from app.chore_types.base import REGISTRY
from app.db import get_db
from app.vaccine_schedules import SCHEDULES
from app import relevance
from app.models import Child, CustomChoreType, Event, HealthRecord, Moment, Setting, Tradition, new_uid, utcnow

router = APIRouter(prefix="/api/children")

_requested: ContextVar[Optional[int]] = ContextVar("requested_child", default=None)


class ChildMiddleware:
    """Plain ASGI, like AuthMiddleware: a context variable set here reaches
    the endpoint, also when that runs in a worker thread."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        raw = dict(scope["headers"]).get(b"x-child", b"").decode("latin-1")
        raw = raw or parse_qs(scope.get("query_string", b"").decode("latin-1")).get("child_id", [""])[0]
        token = _requested.set(int(raw) if raw.isascii() and raw.isdigit() and len(raw) < 10 else -1 if raw else None)
        try:
            await self.app(scope, receive, send)
        finally:
            _requested.reset(token)


@contextmanager
def as_child(child_id: int):
    """For code outside a request (the reminder loop)."""
    token = _requested.set(child_id)
    try:
        yield
    finally:
        _requested.reset(token)


def all_children(db: Session) -> list[Child]:
    return list(db.execute(select(Child).order_by(Child.sort_order, Child.id)).scalars())


def current_child(db: Session) -> Child:
    wanted = _requested.get()
    child = db.remembered(
        ("child", wanted),
        lambda: db.get(Child, wanted) if wanted is not None else next(iter(all_children(db)), None),
    )
    if child is None:
        raise HTTPException(404, "Unknown child")
    return child


def get_child(db: Session, child_id: int) -> Child:
    child = db.get(Child, child_id)
    if child is None:
        raise HTTPException(404, "Unknown child")
    return child


def is_shared(chore_type: str) -> bool:
    ct = REGISTRY.get(chore_type)
    return ct is not None and not ct.per_child


def child_events(db: Session):
    """Condition: events of the current child, or of the whole household."""
    return or_(Event.child_id == current_child(db).id, Event.child_id.is_(None))


def child_key(db: Session, name: str, chore_type: str | None = None) -> str:
    """Key in `settings` for something that differs per child; for a shared
    chore type it is one for the household."""
    key = f"{name}:{chore_type}" if chore_type else name
    return key if chore_type and is_shared(chore_type) else f"child:{current_child(db).id}:{key}"


# kept for every reminder sent: too many to read them all each time
MANY_SETTINGS = ("push_ack:", "push_notified:")


def find_setting(db: Session, key: str) -> Setting | None:
    """A page asks for dozens of settings, most of which were never set, so
    they are read once per request instead of one by one."""
    if key.startswith(MANY_SETTINGS):
        return db.get(Setting, key)
    rows = db.remembered(
        "settings",
        lambda: {
            s.key: s
            for s in db.execute(select(Setting).where(*(Setting.key.not_like(f"{x}%") for x in MANY_SETTINGS))).scalars()
        },
    )
    return rows.get(key)


def own_types(db: Session) -> set[str]:
    """Keys of the family's own types. One made before a built-in type of the
    same name existed stays what it was."""
    return db.remembered("own_types", lambda: set(db.execute(select(CustomChoreType.key)).scalars()))


def _optional_types(db: Session) -> set[str]:
    return {k for k, ct in REGISTRY.items() if ct.optional} - own_types(db)


def disabled_types(db: Session, child_id: int) -> set[str]:
    """The paused ones. Optional types are, until they are started."""
    row = find_setting(db, f"child:{child_id}:disabled_types")
    value = (row.value or {}) if row else {}
    off = set(value.get("keys", [])) | (_optional_types(db) - set(value.get("on", [])))
    return {k for k in off if not pause_over(db, child_id, k)}


def pause_key(child_id: int, key: str) -> str:
    return f"paused_until:{key}" if is_shared(key) else f"child:{child_id}:paused_until:{key}"


def pause_end(db: Session, child_id: int, key: str) -> tuple[datetime, str] | None:
    """The moment and the day on which a pause ends by itself, if it has one."""
    row = find_setting(db, pause_key(child_id, key))
    return (datetime.fromisoformat(row.value["at"]), row.value["date"]) if row and row.value else None


def pause_over(db: Session, child_id: int, key: str) -> bool:
    """Nothing has to run on that day: it is looked up whenever it matters."""
    end = pause_end(db, child_id, key)
    return end is not None and end[0] <= utcnow()


def types_chosen(db: Session, child_id: int) -> bool:
    """Whether anything was started or paused yet (a new database has an empty list)."""
    row = find_setting(db, f"child:{child_id}:disabled_types")
    value = (row.value or {}) if row else {}
    return bool(value.get("keys")) or "on" in value


def set_disabled_types(db: Session, child_id: int, keys: set[str]) -> None:
    key = f"child:{child_id}:disabled_types"
    row = find_setting(db, key)
    if row is None:
        row = Setting(key=key, value={})
        db.add(row)
    row.value = {"keys": sorted(keys), "on": sorted(_optional_types(db) - keys)}


def choose_types_by_age(db: Session, child: Child) -> None:
    """For a child nothing was recorded for yet."""
    months = relevance.months_old(child.birth_date, utcnow().date())
    types = [ct for k, ct in REGISTRY.items() if ct.per_child and k not in own_types(db)]
    set_disabled_types(db, child.id, {ct.key for ct in types} - relevance.for_new_child(types, months))


# ---------- API ----------

class ChildIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    birth_date: Optional[date] = None
    birth_time: Optional[str] = Field(default=None, pattern=r"^(([01]\d|2[0-3]):[0-5]\d)?$")
    birth_weight_g: Optional[float] = Field(default=None, gt=0, lt=10000)
    birth_length_cm: Optional[float] = Field(default=None, gt=0, le=100)
    sex: Optional[str] = Field(default=None, pattern="^(boy|girl)?$")
    country: Optional[str] = None


def child_out(c: Child, db: Session) -> dict:
    photo = _photo_uid(db, c.id)
    return {
        "id": c.id,
        "name": c.name,
        "birth_date": c.birth_date,
        "birth_time": c.birth_time,
        "birth_weight_g": c.birth_weight_g,
        "birth_length_cm": c.birth_length_cm,
        "sex": c.sex,
        "country": c.country,
        "photo_url": f"/api/children/{c.id}/photo?v={photo}" if photo else None,
    }


# ---------- the child's own picture ----------
# A small square cut from a photo. It is stored like a preview in the media
# folder (so backups contain it) and its name in the settings.

PHOTO_SIZE = 480


def _photo_key(child_id: int) -> str:
    return f"child:{child_id}:photo"


def _photo_uid(db: Session, child_id: int) -> str | None:
    row = find_setting(db, _photo_key(child_id))
    return (row.value or {}).get("uid") if row else None


def _drop_photo(uid: str | None) -> None:
    if uid and os.path.exists(media_store.thumb_path(uid)):
        os.remove(media_store.thumb_path(uid))


class PhotoIn(BaseModel):
    """Which part of an uploaded photo: a square, given by its top left corner
    (shares of width and height) and its side (share of the shorter side)."""

    media: str
    left: float = Field(default=0, ge=0, le=1)
    top: float = Field(default=0, ge=0, le=1)
    size: float = Field(default=1, ge=0.05, le=1)


@router.get("/{child_id}/photo")
def child_photo(child_id: int, db: Session = Depends(get_db)):
    uid = _photo_uid(db, get_child(db, child_id).id)
    path = media_store.thumb_path(uid) if uid else ""
    if not uid or not os.path.exists(path):
        raise HTTPException(404, "No photo")
    return FileResponse(path, media_type="image/jpeg", headers=media_store.HEADERS)


@router.put("/{child_id}/photo")
def set_child_photo(child_id: int, body: PhotoIn, db: Session = Depends(get_db)):
    child = get_child(db, child_id)
    source = media_store.get_media(body.media, db)
    path = media_store.view_path(source.uid) if source.has_view else media_store.thumb_path(source.uid)
    if not (source.has_view or source.has_thumb) or not os.path.exists(path):
        raise HTTPException(415, "This file has no preview to make a picture of")
    uid = new_uid()
    with Image.open(path) as img:
        side = max(1, round(min(img.size) * body.size))
        x = min(round(img.width * body.left), img.width - side)
        y = min(round(img.height * body.top), img.height - side)
        img.convert("RGB").resize((PHOTO_SIZE, PHOTO_SIZE), Image.LANCZOS, box=(x, y, x + side, y + side)).save(
            media_store.thumb_path(uid), "JPEG", quality=88, optimize=True
        )
    old = _photo_uid(db, child_id)
    row = find_setting(db, _photo_key(child_id))
    if row is None:
        row = Setting(key=_photo_key(child_id))
        db.add(row)
    row.value = {"uid": uid}
    db.commit()
    _drop_photo(old)
    return {"photo_url": f"/api/children/{child.id}/photo?v={uid}"}


@router.delete("/{child_id}/photo")
def remove_child_photo(child_id: int, db: Session = Depends(get_db)):
    get_child(db, child_id)
    old = _photo_uid(db, child_id)
    if old:
        db.delete(find_setting(db, _photo_key(child_id)))
        db.commit()
        _drop_photo(old)
    return {"photo_url": None}


@router.get("")
def list_children(db: Session = Depends(get_db)):
    return [child_out(c, db) for c in all_children(db)]


@router.post("")
def create_child(body: ChildIn, db: Session = Depends(get_db)):
    name = body.name.strip()
    if not name:
        raise HTTPException(400, "Enter a name")
    last = db.execute(select(func.max(Child.sort_order))).scalar()
    child = Child(
        name=name,
        birth_date=body.birth_date,
        birth_time=body.birth_time or None,
        birth_weight_g=body.birth_weight_g,
        birth_length_cm=body.birth_length_cm,
        sex=body.sex or None,
        country=body.country if body.country in SCHEDULES else None,
        sort_order=0 if last is None else last + 1,
    )
    db.add(child)
    db.flush()
    choose_types_by_age(db, child)  # the others can be started in Settings
    db.commit()
    return child_out(child, db)


@router.delete("/{child_id}")
def delete_child(child_id: int, db: Session = Depends(get_db)):
    """Only one without any records - added by mistake. There is no way to
    delete a child's whole history with one button."""
    child = get_child(db, child_id)
    if len(all_children(db)) == 1:
        raise HTTPException(409, "There must be at least one child")
    for model in (Event, Moment, HealthRecord):
        if db.execute(select(model.id).where(model.child_id == child_id).limit(1)).first():
            raise HTTPException(409, "This child already has records, so it can't be removed")
    photo = _photo_uid(db, child_id)
    for s in db.execute(select(Setting).where(Setting.key.startswith(f"child:{child_id}:", autoescape=True))).scalars().all():
        db.delete(s)
    for x in db.execute(select(Tradition).where(Tradition.child_id == child_id)).scalars().all():
        db.delete(x)
    db.flush()
    db.delete(child)
    db.commit()
    _drop_photo(photo)
    return {"ok": True}
