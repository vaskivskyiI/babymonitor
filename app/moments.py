"""
Milestones, memories and the look-back views built from them - and from the
everyday tracking data, so years of logged feeds and naps become part of the
story too (monthly chapters, automatic "firsts", the calendar).
"""
import copy
import re
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from datetime import date as date_type  # the models below have a field called `date`
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import health
from app import media as media_store
from app.api import _effective_chore_types, _get_profile_dict, _profile_timezone, _set_setting, local_days, past_stamp, recent_start
from app.children import child_events, child_key, current_child, find_setting, get_child
from app.db import get_db
from app.milestones import BY_KEY, CATALOG, CATEGORIES, CATEGORY_KEYS, SOURCES, season
from app.occasions import OCCASION_PATTERN
from app.vaccine_schedules import add_months
from app.models import Event, Media, Moment, Person, Setting, as_utc, utcnow

router = APIRouter(prefix="/api")

KINDS = ("milestone", "memory", "quote", "health", "trip", "creation", "celebration", "letter")
HIDDEN_KEY = "milestones_hidden"
KEEP_DELETED_DAYS = 30
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class MomentIn(BaseModel):
    # made up by the sender: sending the same one again adds nothing
    uid: Optional[str] = Field(default=None, pattern="^[0-9a-f]{32}$")
    kind: str = "memory"
    catalog_key: Optional[str] = None
    category: Optional[str] = None
    occasion: Optional[str] = Field(default=None, pattern=OCCASION_PATTERN)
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
    occasion: Optional[str] = Field(default=None, pattern=OCCASION_PATTERN)
    title: Optional[str] = None
    story: Optional[str] = None
    place: Optional[str] = None
    date: Optional[date_type] = None
    time: Optional[str] = None
    date_precision: Optional[str] = None
    favorite: Optional[bool] = None
    person_id: Optional[int] = None
    media: Optional[list[str]] = None
    child_id: Optional[int] = None


class HiddenIn(BaseModel):
    hidden: bool


def _today(db: Session) -> date:
    return utcnow().astimezone(_profile_timezone(_get_profile_dict(db))).date()


def _birth(db: Session) -> date | None:
    raw = _get_profile_dict(db).get("birth_date")
    return date.fromisoformat(raw) if raw else None


def age_in_months(birth: date, on: date) -> int:
    """Completed months; negative before birth."""
    months = (on.year - birth.year) * 12 + on.month - birth.month
    return months if add_months(birth, months) <= on else months - 1


def _outs(db: Session, rows: list[Moment]) -> list[dict]:
    """Serialize many moments with two lookups in total, not two per moment."""
    files = media_store.attached(db, "moment_id", [m.id for m in rows])
    names = {p.id: p.name for p in db.execute(select(Person)).scalars()}
    return [
        {
            "id": m.id,
            "uid": m.uid,
            "child_id": m.child_id,
            "kind": m.kind,
            "catalog_key": m.catalog_key,
            "category": m.category,
            "occasion": m.occasion,
            "title": m.title,
            "story": m.story,
            "place": m.place,
            "date": m.date.isoformat(),
            "time": m.time,
            "date_precision": m.date_precision,
            "favorite": m.favorite,
            "person_id": m.person_id,
            "person_name": names.get(m.person_id),
            "created_at": m.created_at.isoformat(),
            "updated_at": m.updated_at.isoformat(),
            "deleted_at": m.deleted_at.isoformat() if m.deleted_at else None,
            "media": files.get(m.id, []),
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
    if m.date_precision not in ("day", "month", "year", "unknown"):
        raise HTTPException(400, "date_precision must be day, month, year or unknown")
    if m.time and not TIME_RE.match(m.time):
        raise HTTPException(400, "time must be HH:MM")
    if m.kind == "milestone" and not m.catalog_key and not m.title:
        raise HTTPException(400, "A custom milestone needs a name")


def _get(db: Session, moment_id: int) -> Moment:
    m = db.get(Moment, moment_id)
    if m is None:
        raise HTTPException(404, "Moment not found")
    return m


def _recorded(db: Session, child_id: int, key: str, other_than: int | None = None) -> Moment | None:
    stmt = select(Moment).where(
        Moment.child_id == child_id, Moment.catalog_key == key, Moment.deleted_at.is_(None)
    )
    if other_than is not None:
        stmt = stmt.where(Moment.id != other_than)
    return db.execute(stmt).scalars().first()


def _sent_before(db: Session, uid: str) -> Moment | None:
    return db.execute(select(Moment).where(Moment.uid == uid)).scalars().first()


@router.get("/moments")
def list_moments(
    kind: str | None = None,
    since: date | None = None,
    until: date | None = None,
    deleted: bool = Query(False, description="the recently deleted ones instead"),
    limit: int | None = Query(None, ge=1, description="only the newest ones"),
    oldest: bool = Query(False, description="with a limit: the oldest ones instead"),
    db: Session = Depends(get_db),
):
    stmt = select(*Moment.__table__.c).where(
        Moment.child_id == current_child(db).id,
        Moment.deleted_at.is_not(None) if deleted else Moment.deleted_at.is_(None),
    )
    if kind:
        stmt = stmt.where(Moment.kind == kind)
    if since:
        stmt = stmt.where(Moment.date >= since)
    if until:
        stmt = stmt.where(Moment.date <= until)
    order = (Moment.date, Moment.time, Moment.id)
    rows = db.execute(stmt.order_by(*(x if oldest and limit else x.desc() for x in order)).limit(limit)).all()
    if oldest and limit:
        rows.reverse()
    # straight to JSON: there can be thousands, and nothing in them needs converting
    return JSONResponse(_outs(db, rows))


@router.post("/moments")
def create_moment(body: MomentIn, db: Session = Depends(get_db)):
    if body.uid and (known := _sent_before(db, body.uid)):
        return _outs(db, [known])[0]
    m = Moment(
        child_id=current_child(db).id,
        kind="milestone" if body.catalog_key else body.kind,
        catalog_key=body.catalog_key,
        category=BY_KEY[body.catalog_key]["category"] if body.catalog_key in BY_KEY else body.category,
        occasion=body.occasion,
        title=_clean(body.title, 300),
        story=_clean(body.story),
        place=_clean(body.place, 300),
        date=body.date or _today(db),
        time=body.time or None,
        date_precision=body.date_precision,
        favorite=body.favorite,
        person_id=body.person_id,
        **({"uid": body.uid} if body.uid else {}),
    )
    _validate(m)
    if not (m.catalog_key or m.title or m.story or body.media):
        raise HTTPException(400, "Write something or add a photo first")
    if m.catalog_key and _recorded(db, m.child_id, m.catalog_key):
        raise HTTPException(409, "This milestone is already recorded")
    db.add(m)
    try:
        db.flush()
    except IntegrityError:  # the same one, sent twice at the same moment
        db.rollback()
        if known := _sent_before(db, body.uid):
            return _outs(db, [known])[0]
        raise
    media_store.sync_attached(db, "moment_id", m.id, body.media)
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
    for field in ("time", "person_id", "occasion"):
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
    if body.child_id is not None and body.child_id != m.child_id:  # recorded for the wrong child
        m.child_id = get_child(db, body.child_id).id
        if m.catalog_key and _recorded(db, m.child_id, m.catalog_key, other_than=m.id):
            raise HTTPException(409, "This milestone is already recorded")
    _validate(m)
    if body.media is not None:
        media_store.sync_attached(db, "moment_id", m.id, body.media)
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
    if m.catalog_key and _recorded(db, m.child_id, m.catalog_key, other_than=m.id):
        raise HTTPException(409, "This milestone has been recorded again since")
    m.deleted_at = None
    db.commit()
    return _outs(db, [m])[0]


def purge_expired(db: Session) -> None:
    """Really delete what was deleted (or uploaded and never used) long ago."""
    cutoff = utcnow() - timedelta(days=KEEP_DELETED_DAYS)
    for m in db.execute(select(Moment).where(Moment.deleted_at < cutoff)).scalars().all():
        for f in db.execute(select(Media).where(Media.moment_id == m.id)).scalars():
            media_store.detach(f, m.deleted_at)
        db.delete(m)
    db.commit()
    health.purge_expired(db, cutoff)
    # what was sent and received for reminders long past
    for s in db.execute(
        select(Setting).where(or_(Setting.key.startswith("push_ack:"), Setting.key.startswith("push_notified:")))
    ).scalars().all():
        if (s.value.get("at") or s.value.get("due_at") or "") < cutoff.isoformat():
            db.delete(s)
    db.commit()
    media_store.purge_detached(db, cutoff)


# ---------- milestones ----------


def _hidden(db: Session) -> list[str]:
    s = find_setting(db, child_key(db, HIDDEN_KEY))
    return list((s.value or {}).get("keys", [])) if s else []


@router.get("/milestones")
def milestones(db: Session = Depends(get_db)):
    """The typical milestones, which of them are recorded, and the custom ones."""
    rows = db.execute(
        select(Moment)
        .where(Moment.child_id == current_child(db).id, Moment.kind == "milestone", Moment.deleted_at.is_(None))
        .order_by(Moment.date, Moment.id)
    ).scalars().all()
    outs = _outs(db, rows)
    by_key = {o["catalog_key"]: o for o in outs if o["catalog_key"]}
    hidden = set(_hidden(db))
    birth, today = _birth(db), _today(db)
    return {
        "birth_date": birth,
        "today": today,
        "categories": CATEGORIES,
        "sources": SOURCES,
        "typical": [{**m, "season": season(m["key"], today, birth), "hidden": m["key"] in hidden, "moment": by_key.get(m["key"])} for m in CATALOG],
        "custom": [o for o in outs if not o["catalog_key"]],
    }


@router.put("/milestones/{key}/hidden")
def hide_milestone(key: str, body: HiddenIn, db: Session = Depends(get_db)):
    """"Not for us" - stop suggesting a typical milestone (for the whole household)."""
    if key not in BY_KEY:
        raise HTTPException(404, "Unknown milestone")
    keys = [k for k in _hidden(db) if k != key] + ([key] if body.hidden else [])
    _set_setting(db, child_key(db, HIDDEN_KEY), {"keys": keys})
    db.commit()
    return {"ok": True}


# ---------- the photo book ----------

Uid = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")]
BookKey = Annotated[str, StringConstraints(pattern=r"^(life-)?\d{1,4}$")]


class BookIn(BaseModel):
    """What was decided by hand; everything else is in by date."""

    hidden: list[Uid] = Field(default=[], max_length=50000)  # photos and whole moments left out
    moments: list[Uid] = Field(default=[], max_length=50000)  # in this order, where it was changed
    photos: list[Uid] = Field(default=[], max_length=50000)  # the same within a moment
    covers: dict[BookKey, Uid] = {}  # year of the book -> photo
    whole: list[Uid] = Field(default=[], max_length=50000)  # photos with a page of their own
    captions: dict[Uid, Annotated[str, StringConstraints(max_length=300)]] = {}
    dedications: dict[BookKey, Annotated[str, StringConstraints(max_length=1500)]] = {}
    look: dict[Literal["paper", "font", "format"], Annotated[str, StringConstraints(pattern=r"^[a-z0-9]{1,12}$")]] = {}


@router.get("/book")
def book(db: Session = Depends(get_db)):
    s = find_setting(db, child_key(db, "book"))
    return BookIn(**(s.value if s else {}))


@router.put("/book")
def change_book(body: BookIn, db: Session = Depends(get_db)):
    _set_setting(db, child_key(db, "book"), body.model_dump())
    db.commit()
    return {"ok": True}


# ---------- looking back over the tracking data ----------

MAX_SANE_SLEEP_MIN = 16 * 60  # longer means someone forgot to tap "End sleep"
ROUND_COUNTS = (100, 500, 1000, 2000, 3000, 5000, 10000, 15000, 20000)


def _tracking_digest(db: Session) -> dict:
    """One pass over every event: totals per month of age, and the highlights.
    How far it got a month ago is kept until an older event, a type or the
    profile changes, so usually only the last weeks are read."""
    types = {ct.key: ct for ct in _effective_chore_types(db, enabled_only=False)}
    profile = _get_profile_dict(db)
    tz = _profile_timezone(profile)
    cutoff = recent_start(tz)
    stamp = (
        cutoff,
        past_stamp(db, cutoff, child_events(db)),
        tuple((k, ct.label, ct.icon) for k, ct in types.items()),
        tuple(sorted((k, str(v)) for k, v in profile.items())),
    )
    child_id = current_child(db).id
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
    known = _digest_cache.get(child_id)
    fresh = known is None or known[0] != stamp
    months: dict[int, dict]
    counts: dict[str, int]
    highlights: list[dict]
    longest: dict | None
    months, counts, highlights, longest, weight_marks = (
        ({}, defaultdict(int), [], None, [2, 3, 4] if birth_weight else []) if fresh else copy.deepcopy(known[1])
    )

    local = local_days(tz)
    of_day: dict[date, tuple[str, dict | None]] = {}  # its text, and the month of age it is in

    def about(day: date) -> tuple[str, dict | None]:
        month = None
        if birth is not None and day >= birth:
            month = months.setdefault(age_in_months(birth, day), {"counts": {}, "sums": {}, "last": {}})
        return day.isoformat(), month

    rows = db.execute(
        select(Event.chore_type, Event.timestamp, Event.data)
        .where(child_events(db), *([] if fresh else [Event.timestamp >= cutoff]))
        .order_by(Event.timestamp, Event.id)
    )
    for key, ts, data in rows:
        if fresh and ts >= cutoff:  # from here on it is read again each time
            _digest_cache[child_id] = (stamp, copy.deepcopy((months, counts, highlights, longest, weight_marks)))
            fresh = False
        ct = types.get(key)
        if ct is None:
            continue
        data = data or {}
        day = local(ts)
        if day not in of_day:
            of_day[day] = about(day)
        iso, month = of_day[day]
        base = {"date": iso, "icon": ct.icon, "label": ct.label, "chore_type": key}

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

        if month is None:
            continue
        month["counts"][key] = month["counts"].get(key, 0) + 1
        for f in sum_fields[key]:
            value = data.get(f.name)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                name = f"{key}.{f.name}"
                month["sums"][name] = round(month["sums"].get(name, 0) + value, 1)
        for f in last_fields[key]:
            if isinstance(data.get(f.name), (int, float)):
                month["last"][f"{key}.{f.name}"] = data[f.name]
    if fresh:  # nothing recent
        _digest_cache[child_id] = (stamp, copy.deepcopy((months, counts, highlights, longest, weight_marks)))
    if longest:
        highlights.append(longest)
    highlights.sort(key=lambda h: h["date"])
    return {"months": months, "highlights": highlights}


_digest_cache: dict[int, tuple] = {}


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
    shown = (Moment.child_id == current_child(db).id, Moment.deleted_at.is_(None))
    return {
        # the page shows the first moments before it has all of them
        "moments": db.execute(select(func.count(Moment.id)).where(*shown)).scalar(),
        "files": db.execute(select(func.count(Media.id)).join(Moment, Moment.id == Media.moment_id).where(*shown)).scalar(),
        "birth_date": birth,
        **{k: profile.get(k) for k in ("birth_time", "birth_weight_g", "birth_length_cm")},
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
        select(Event.chore_type, Event.timestamp).where(child_events(db), Event.timestamp >= start, Event.timestamp < end)
    ):
        days[as_utc(ts).astimezone(tz).date().isoformat()][key] += 1
    return {"days": days}
