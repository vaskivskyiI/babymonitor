"""
Milestones, memories and the look-back views built from them - and from the
everyday tracking data, so years of logged feeds and naps become part of the
story too (monthly chapters, automatic "firsts", the calendar).
"""
import re
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from datetime import date as date_type  # the models below have a field called `date`
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import health
from app import media as media_store
from app.api import _effective_chore_types, _get_profile_dict, _profile_timezone, _set_setting
from app.db import get_db
from app.milestones import BY_KEY, CATALOG, CATEGORIES, CATEGORY_KEYS, SOURCES
from app.models import Event, Media, Moment, Person, Setting, as_utc, utcnow

router = APIRouter(prefix="/api")

KINDS = ("milestone", "memory", "quote", "health", "trip", "creation", "celebration", "letter")
HIDDEN_KEY = "milestones_hidden"
KEEP_DELETED_DAYS = 30
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class MomentIn(BaseModel):
    kind: str = "memory"
    catalog_key: Optional[str] = None
    category: Optional[str] = None
    title: Optional[str] = None
    story: Optional[str] = None
    place: Optional[str] = None
    date: Optional[date_type] = None  # default: today, in the child's timezone
    time: Optional[str] = None
    date_precision: str = "day"
    favorite: bool = False
    person_id: Optional[int] = None
    media: list[str] = []  # media uids, in display order


class MomentPatch(BaseModel):
    """Only the fields that are sent change."""

    kind: Optional[str] = None
    category: Optional[str] = None
    title: Optional[str] = None
    story: Optional[str] = None
    place: Optional[str] = None
    date: Optional[date_type] = None
    time: Optional[str] = None
    date_precision: Optional[str] = None
    favorite: Optional[bool] = None
    person_id: Optional[int] = None
    media: Optional[list[str]] = None


class HiddenIn(BaseModel):
    hidden: bool


def _today(db: Session) -> date:
    return utcnow().astimezone(_profile_timezone(_get_profile_dict(db))).date()


def _birth(db: Session) -> date | None:
    raw = _get_profile_dict(db).get("birth_date")
    return date.fromisoformat(raw) if raw else None


def add_months(d: date, months: int) -> date:
    """Same day N months on; the 31st becomes the last day of a short month."""
    y, m = divmod(d.year * 12 + d.month - 1 + months, 12)
    first_next = date(y + (m == 11), (m + 1) % 12 + 1, 1)
    return date(y, m + 1, min(d.day, (first_next - timedelta(days=1)).day))


def age_in_months(birth: date, on: date) -> int:
    """Completed months; negative before birth."""
    months = (on.year - birth.year) * 12 + on.month - birth.month
    return months if add_months(birth, months) <= on else months - 1


def _outs(db: Session, rows: list[Moment]) -> list[dict]:
    """Serialize many moments with two lookups in total, not two per moment."""
    files: dict[int, list[dict]] = defaultdict(list)
    wanted = {m.id for m in rows}
    for f in db.execute(select(Media).where(Media.moment_id.is_not(None)).order_by(Media.sort_order, Media.id)).scalars():
        if f.moment_id in wanted:
            files[f.moment_id].append(media_store.media_out(f))
    names = {p.id: p.name for p in db.execute(select(Person)).scalars()}
    return [
        {
            "id": m.id,
            "uid": m.uid,
            "kind": m.kind,
            "catalog_key": m.catalog_key,
            "category": m.category,
            "title": m.title,
            "story": m.story,
            "place": m.place,
            "date": m.date.isoformat(),
            "time": m.time,
            "date_precision": m.date_precision,
            "favorite": m.favorite,
            "person_id": m.person_id,
            "person_name": names.get(m.person_id),
            "created_at": as_utc(m.created_at),
            "updated_at": as_utc(m.updated_at),
            "deleted_at": as_utc(m.deleted_at),
            "media": files[m.id],
        }
        for m in rows
    ]


def _clean(value: str | None, limit: int | None = None) -> str | None:
    value = (value or "").strip()
    return (value[:limit] if limit else value) or None


def _validate(m: Moment) -> None:
    if m.kind not in KINDS:
        raise HTTPException(400, f"kind must be one of: {', '.join(KINDS)}")
    if m.catalog_key and m.catalog_key not in BY_KEY:
        raise HTTPException(400, f"Unknown milestone '{m.catalog_key}'")
    if m.category and m.category not in CATEGORY_KEYS:
        raise HTTPException(400, f"Unknown category '{m.category}'")
    if m.date_precision not in ("day", "month", "year"):
        raise HTTPException(400, "date_precision must be day, month or year")
    if m.time and not TIME_RE.match(m.time):
        raise HTTPException(400, "time must be HH:MM")
    if m.kind == "milestone" and not m.catalog_key and not m.title:
        raise HTTPException(400, "A custom milestone needs a name")


def _get(db: Session, moment_id: int) -> Moment:
    m = db.get(Moment, moment_id)
    if m is None:
        raise HTTPException(404, "Moment not found")
    return m


def _recorded(db: Session, key: str, other_than: int | None = None) -> Moment | None:
    stmt = select(Moment).where(Moment.catalog_key == key, Moment.deleted_at.is_(None))
    if other_than is not None:
        stmt = stmt.where(Moment.id != other_than)
    return db.execute(stmt).scalars().first()


@router.get("/moments")
def list_moments(
    kind: str | None = None,
    since: date | None = None,
    until: date | None = None,
    deleted: bool = Query(False, description="the recently deleted ones instead"),
    db: Session = Depends(get_db),
):
    stmt = select(Moment).where(Moment.deleted_at.is_not(None) if deleted else Moment.deleted_at.is_(None))
    if kind:
        stmt = stmt.where(Moment.kind == kind)
    if since:
        stmt = stmt.where(Moment.date >= since)
    if until:
        stmt = stmt.where(Moment.date <= until)
    rows = db.execute(stmt.order_by(Moment.date.desc(), Moment.time.desc(), Moment.id.desc())).scalars().all()
    return _outs(db, rows)


@router.post("/moments")
def create_moment(body: MomentIn, db: Session = Depends(get_db)):
    m = Moment(
        kind="milestone" if body.catalog_key else body.kind,
        catalog_key=body.catalog_key,
        category=BY_KEY[body.catalog_key]["category"] if body.catalog_key in BY_KEY else body.category,
        title=_clean(body.title, 300),
        story=_clean(body.story),
        place=_clean(body.place, 300),
        date=body.date or _today(db),
        time=body.time or None,
        date_precision=body.date_precision,
        favorite=body.favorite,
        person_id=body.person_id,
    )
    _validate(m)
    if not (m.catalog_key or m.title or m.story or body.media):
        raise HTTPException(400, "Write something or add a photo first")
    if m.catalog_key and _recorded(db, m.catalog_key):
        raise HTTPException(409, "This milestone is already recorded")
    db.add(m)
    db.flush()
    media_store.sync_attached(db, m.id, body.media)
    db.commit()
    return _outs(db, [m])[0]


@router.get("/moments/{moment_id}")
def get_moment(moment_id: int, db: Session = Depends(get_db)):
    return _outs(db, [_get(db, moment_id)])[0]


@router.put("/moments/{moment_id}")
def update_moment(moment_id: int, body: MomentPatch, db: Session = Depends(get_db)):
    m = _get(db, moment_id)
    sent = body.model_fields_set
    for field, limit in (("title", 300), ("story", None), ("place", 300)):
        if field in sent:
            setattr(m, field, _clean(getattr(body, field), limit))
    for field in ("time", "person_id"):
        if field in sent:
            setattr(m, field, getattr(body, field) or None)
    for field in ("date", "date_precision", "favorite"):
        if getattr(body, field) is not None:
            setattr(m, field, getattr(body, field))
    if not m.catalog_key:  # a built-in milestone stays what it is
        if body.kind is not None:
            m.kind = body.kind
        if "category" in sent:
            m.category = body.category or None
    _validate(m)
    if body.media is not None:
        media_store.sync_attached(db, m.id, body.media)
    db.commit()
    return _outs(db, [m])[0]


@router.delete("/moments/{moment_id}")
def delete_moment(moment_id: int, db: Session = Depends(get_db)):
    """Moves it to "recently deleted"; gone for good after KEEP_DELETED_DAYS."""
    m = _get(db, moment_id)
    if m.deleted_at is None:
        m.deleted_at = utcnow()
    db.commit()
    return {"ok": True, "kept_days": KEEP_DELETED_DAYS}


@router.post("/moments/{moment_id}/restore")
def restore_moment(moment_id: int, db: Session = Depends(get_db)):
    m = _get(db, moment_id)
    if m.catalog_key and _recorded(db, m.catalog_key, other_than=m.id):
        raise HTTPException(409, "This milestone has been recorded again since")
    m.deleted_at = None
    db.commit()
    return _outs(db, [m])[0]


def purge_expired(db: Session) -> None:
    """Really delete what was deleted (or uploaded and never used) long ago."""
    cutoff = utcnow() - timedelta(days=KEEP_DELETED_DAYS)
    for m in db.execute(select(Moment).where(Moment.deleted_at < cutoff)).scalars().all():
        for f in db.execute(select(Media).where(Media.moment_id == m.id)).scalars():
            f.moment_id, f.detached_at = None, m.deleted_at
        db.delete(m)
    db.commit()
    health.purge_expired(db, cutoff)
    media_store.purge_detached(db, cutoff)


# ---------- milestones ----------


def _hidden(db: Session) -> list[str]:
    s = db.get(Setting, HIDDEN_KEY)
    return list((s.value or {}).get("keys", [])) if s else []


@router.get("/milestones")
def milestones(db: Session = Depends(get_db)):
    """The typical milestones, which of them are recorded, and the custom ones."""
    rows = db.execute(
        select(Moment).where(Moment.kind == "milestone", Moment.deleted_at.is_(None)).order_by(Moment.date, Moment.id)
    ).scalars().all()
    outs = _outs(db, rows)
    by_key = {o["catalog_key"]: o for o in outs if o["catalog_key"]}
    hidden = set(_hidden(db))
    birth = _birth(db)
    return {
        "birth_date": birth,
        "today": _today(db),
        "categories": CATEGORIES,
        "sources": SOURCES,
        "typical": [{**m, "hidden": m["key"] in hidden, "moment": by_key.get(m["key"])} for m in CATALOG],
        "custom": [o for o in outs if not o["catalog_key"]],
    }


@router.put("/milestones/{key}/hidden")
def hide_milestone(key: str, body: HiddenIn, db: Session = Depends(get_db)):
    """"Not for us" - stop suggesting a typical milestone (for the whole household)."""
    if key not in BY_KEY:
        raise HTTPException(404, "Unknown milestone")
    keys = [k for k in _hidden(db) if k != key] + ([key] if body.hidden else [])
    _set_setting(db, HIDDEN_KEY, {"keys": keys})
    db.commit()
    return {"ok": True}


# ---------- looking back over the tracking data ----------

MAX_SANE_SLEEP_MIN = 16 * 60  # longer means someone forgot to tap "End sleep"
ROUND_COUNTS = (100, 500, 1000, 2000, 3000, 5000, 10000, 15000, 20000)


def _tracking_digest(db: Session) -> dict:
    """One pass over every event: totals per month of age, and the highlights.
    The result is cached until an event, a type or the profile changes."""
    types = {ct.key: ct for ct in _effective_chore_types(db, enabled_only=False)}
    profile = _get_profile_dict(db)
    stamp = (
        str(db.get_bind().url),
        db.execute(select(func.count(Event.id), func.max(Event.updated_at), func.max(Event.id))).one()._tuple(),
        tuple((k, ct.label, ct.icon) for k, ct in types.items()),
        tuple(sorted((k, str(v)) for k, v in profile.items())),
    )
    if _digest_cache.get("stamp") == stamp:
        return _digest_cache["value"]

    tz = _profile_timezone(profile)
    birth = _birth(db)
    birth_weight = profile.get("birth_weight_g")
    sum_fields = {
        k: [f for f in ct.fields if f.numeric_stat and f.type == "number" and f.stat_agg == "sum"]
        for k, ct in types.items()
    }
    last_fields = {
        k: [f for f in ct.fields if f.numeric_stat and f.type == "number" and f.stat_agg == "last"]
        for k, ct in types.items()
    }
    months: dict[int, dict] = {}
    counts: dict[str, int] = defaultdict(int)
    highlights: list[dict] = []
    longest: dict | None = None
    weight_marks = [2, 3, 4] if birth_weight else []

    rows = db.execute(select(Event.chore_type, Event.timestamp, Event.data).order_by(Event.timestamp, Event.id))
    for key, ts, data in rows:
        ct = types.get(key)
        if ct is None:
            continue
        data = data or {}
        day = as_utc(ts).astimezone(tz).date()
        base = {"date": day.isoformat(), "icon": ct.icon, "label": ct.label, "chore_type": key}

        counts[key] += 1
        if counts[key] == 1:
            highlights.append({**base, "type": "first"})
        elif counts[key] in ROUND_COUNTS:
            highlights.append({**base, "type": "count", "n": counts[key]})
        if key == "sleep":
            minutes = data.get("duration_minutes") or 0
            if minutes <= MAX_SANE_SLEEP_MIN and (longest is None or minutes > longest["minutes"]) and minutes >= 60:
                longest = {**base, "type": "longest_sleep", "minutes": round(minutes)}
        if key == "weight" and weight_marks and (data.get("weight_g") or 0) >= weight_marks[0] * birth_weight:
            times = weight_marks.pop(0)
            highlights.append({**base, "type": "weight_times", "n": times, "weight_g": data["weight_g"]})

        if birth is None or day < birth:
            continue
        month = months.setdefault(age_in_months(birth, day), {"counts": {}, "sums": {}, "last": {}})
        month["counts"][key] = month["counts"].get(key, 0) + 1
        for f in sum_fields[key]:
            value = data.get(f.name)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                name = f"{key}.{f.name}"
                month["sums"][name] = round(month["sums"].get(name, 0) + value, 1)
        for f in last_fields[key]:
            if isinstance(data.get(f.name), (int, float)):
                month["last"][f"{key}.{f.name}"] = data[f.name]
    if longest:
        highlights.append(longest)
    highlights.sort(key=lambda h: h["date"])
    value = {"months": months, "highlights": highlights}
    _digest_cache.update(stamp=stamp, value=value)
    return value


_digest_cache: dict = {}


@router.get("/story")
def story(db: Session = Depends(get_db)):
    """What the Story page needs besides the moments themselves: one chapter
    per month of age with its tracking totals, and the automatic highlights."""
    birth, today = _birth(db), _today(db)
    digest = _tracking_digest(db)
    chapters = []
    if birth and birth <= today:
        for n in range(age_in_months(birth, today) + 1):
            chapters.append(
                {
                    "month": n,
                    "start": add_months(birth, n).isoformat(),
                    "end": (add_months(birth, n + 1) - timedelta(days=1)).isoformat(),
                    "tracking": digest["months"].get(n),
                }
            )
    profile = _get_profile_dict(db)
    return {
        "birth_date": birth,
        "birth_weight_g": profile.get("birth_weight_g"),
        "name": profile.get("name"),
        "today": today,
        "chapters": chapters,
        "highlights": digest["highlights"],
    }


@router.get("/calendar")
def calendar(year: int = Query(ge=1900, le=2200), month: int = Query(ge=1, le=12), db: Session = Depends(get_db)):
    """Number of logged events per type for each day of a month."""
    tz = _profile_timezone(_get_profile_dict(db))
    first = datetime(year, month, 1, tzinfo=tz)
    nxt = add_months(first.date(), 1)
    start = first.astimezone(timezone.utc)
    end = datetime(nxt.year, nxt.month, 1, tzinfo=tz).astimezone(timezone.utc)
    days: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for key, ts in db.execute(
        select(Event.chore_type, Event.timestamp).where(Event.timestamp >= start, Event.timestamp < end)
    ):
        days[as_utc(ts).astimezone(tz).date().isoformat()][key] += 1
    return {"days": days}
