"""
Looking back: the weekly summary, the memories of this day in earlier years,
and siblings next to each other at the same age.
"""
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import media as media_store
from app.api import GROWTH_FIELDS, _age_on, _effective_chore_types, _get_profile_dict, _profile_timezone, _type_use, stats
from app.children import all_children, as_child, child_events, current_child
from app.db import get_db
from app.milestones import BY_KEY
from app.models import Event, HealthRecord, Moment, as_utc, utcnow
from app.traditions import week_ahead
from app.reference_ranges import growth_field, growth_z, z_to_percentile

router = APIRouter(prefix="/api")

WEEK_AT = time(9)  # Mondays
MEMORY_AT = time(10)
AHEAD_AT = time(11)


def _today(db: Session) -> date:
    return utcnow().astimezone(_profile_timezone(_get_profile_dict(db))).date()


# ---------- the week ----------


def _mean(days: list[dict], name: str) -> float | None:
    """Per day, over the days on which it was logged: a day nobody logged
    anything says nothing about the child."""
    values = [d[name] for d in days if d.get(name)]
    return round(sum(values) / len(values), 1) if values else None


def week_summary(db: Session, monday: date) -> dict:
    """Monday to Sunday, compared with the week before."""
    today = _today(db)
    last, before = monday + timedelta(days=6), monday - timedelta(days=7)
    a, z, b = monday.isoformat(), last.isoformat(), before.isoformat()
    span = (today - before).days + 1
    growth_keys = dict(GROWTH_FIELDS)
    tracked = []
    use = _type_use(db)
    for ct in _effective_chore_types(db, enabled_only=False):  # also what was paused since
        if ct.key not in use or use[ct.key]["last"].date() < monday - timedelta(days=1):
            continue
        if ct.key in growth_keys or any(f.stat_agg == "last" for f in ct.numeric_fields()):
            continue
        days = stats(ct.key, days=span, all_time=False, forecast_days=0, db=db)["days"]
        week = [d for d in days if a <= d["date"] <= z and not d.get("partial")]
        earlier = [d for d in days if b <= d["date"] < a]
        logged = [d for d in week if d["count"]]
        if not logged:
            continue
        metrics = []
        for f in ct.numeric_fields():
            value = _mean(week, f.name)
            if value is not None and f.type == "number":
                metrics.append({"name": f.name, "value": value, "before": _mean(earlier, f.name)})
        tracked.append(
            {
                "key": ct.key, "label": ct.label, "icon": ct.icon,
                "total": sum(d["count"] for d in week), "days_logged": len(logged),
                "per_day": _mean(week, "count"), "per_day_before": _mean(earlier, "count"),
                "metrics": metrics,
            }
        )

    child = current_child(db)
    moments = db.execute(
        select(Moment)
        .where(
            Moment.child_id == child.id, Moment.deleted_at.is_(None), Moment.date_precision == "day",
            Moment.date >= monday, Moment.date <= last,
        )
        .order_by(Moment.date)
    ).scalars().all()
    milestones = []
    for m in moments:
        if m.kind == "milestone":
            typical = BY_KEY.get(m.catalog_key) or {}
            milestones.append({"en": m.title or typical.get("en"), "uk": m.title or typical.get("uk")})
    health = [
        {"kind": r.kind, "name": r.name}
        for r in db.execute(
            select(HealthRecord)
            .where(
                HealthRecord.child_id == child.id, HealthRecord.deleted_at.is_(None),
                HealthRecord.kind.in_(("vaccine", "illness")), HealthRecord.date >= monday, HealthRecord.date <= last,
            )
            .order_by(HealthRecord.date)
        ).scalars()
        if not (r.data or {}).get("planned")
    ]
    return {
        "from": a, "to": z, "complete": last < today,
        "tracked": tracked, "growth": _week_growth(db, monday, last),
        "moments": len(moments), "milestones": milestones, "health": health,
    }


def _readings(db: Session, key: str, field: str, tz) -> list[tuple[date, float]]:
    """One per day, the last of the day."""
    rows = db.execute(
        select(Event.timestamp, Event.data).where(Event.chore_type == key, child_events(db)).order_by(Event.timestamp)
    )
    out = {}
    for ts, data in rows:
        v = (data or {}).get(field)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
            out[as_utc(ts).astimezone(tz).date()] = v
    return sorted(out.items())


def _week_growth(db: Session, monday: date, last: date) -> list[dict]:
    profile = _get_profile_dict(db)
    tz = _profile_timezone(profile)
    out = []
    for key, field in GROWTH_FIELDS:
        rows = _readings(db, key, field, tz)
        mine = [r for r in rows if monday <= r[0] <= last]
        if not mine:
            continue
        day, value = mine[-1]
        before = next((r for r in reversed(rows) if r[0] < monday), None)
        item = {"key": key, "value": value, "date": day.isoformat(), "percentile": None, "change": None}
        if before:
            item |= {"change": round(value - before[1], 1), "since": before[0].isoformat()}
        metric, factor, _ = growth_field(key, field)
        age = _age_on(profile, day)
        z = growth_z(metric, age, profile.get("sex"), value / factor) if age is not None and age >= 0 else None
        if z is not None:
            item["percentile"] = round(z_to_percentile(z), 1)
        out.append(item)
    return out


def this_monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


@router.get("/week")
def week(monday: date | None = None, db: Session = Depends(get_db)):
    """`monday` may be any day of the week meant; default: the last full week."""
    today = _today(db)
    start = this_monday(monday) if monday else this_monday(today) - timedelta(days=7)
    if start > today or start.year < 1990:
        raise HTTPException(400, "The date is in the future" if start > today else "Unknown date")
    return week_summary(db, start)


def _duration(minutes: float, uk: bool) -> str:
    h, m = divmod(round(minutes), 60)
    return f"{h} {'год' if uk else 'h'} {m} {'хв' if uk else 'min'}"


_GROWTH_NAMES = {"weight": ("Weight", "Вага"), "height": ("Height", "Зріст"), "head": ("Head", "Обвід голови")}


def week_text(s: dict, lang: str) -> tuple[str, str]:
    """For the notification: sleep, feeding, growth, and what was new."""
    uk = lang == "uk"
    parts = []
    by = {x["key"]: x for x in s["tracked"]}
    day = "на день" if uk else "a day"
    if "sleep" in by:
        m = next((m for m in by["sleep"]["metrics"] if m["name"] == "duration_minutes"), None)
        if m:
            parts.append(f"😴 {_duration(m['value'], uk)} {day}")
    if "feeding" in by:
        text = f"🍼 {by['feeding']['per_day']:g}× {day}"
        m = next((m for m in by["feeding"]["metrics"] if m["name"] == "total_amount_ml"), None)
        parts.append(text + (f", {round(m['value'])} {'мл' if uk else 'ml'}" if m else ""))
    for g in s["growth"]:
        grams = g["key"] == "weight"
        unit = ("кг" if uk else "kg") if grams else ("см" if uk else "cm")
        value = f"{g['value'] / 1000:.2f}" if grams else f"{g['value']:g}"
        change = ""
        if g["change"]:
            change = f" ({g['change']:+.0f} {'г' if uk else 'g'})" if grams else f" ({g['change']:+g})"
        parts.append(f"{_GROWTH_NAMES[g['key']][uk]} {value} {unit}{change}")
    parts += [f"⭐ {m['uk' if uk else 'en']}" for m in s["milestones"][:3]]
    if s["moments"]:
        parts.append(f"{'моментів' if uk else 'moments'}: {s['moments']}")
    if not parts:
        parts = [f"{x['icon']} {x['total']}×" for x in s["tracked"][:4]]
    return ("📊 Минулий тиждень" if uk else "📊 Last week"), " · ".join(parts)


# ---------- this day in earlier years ----------


def memories(db: Session, today: date) -> list[Moment]:
    days = [today.strftime("%m-%d")]
    if days == ["02-28"] and (today + timedelta(days=1)).month == 3:
        days.append("02-29")  # has its turn every year
    rows = db.execute(
        select(Moment).where(
            Moment.child_id == current_child(db).id, Moment.deleted_at.is_(None), Moment.date_precision == "day",
            Moment.kind != "health", Moment.date < date(today.year, 1, 1), func.strftime("%m-%d", Moment.date).in_(days),
        )
    ).scalars().all()
    return list(rows)


def _memory_notice(rows: list[Moment], db: Session, today: date) -> tuple:
    """The best one: with a photo, then a favorite, then the oldest."""
    files = media_store.attached(db, "moment_id", [m.id for m in rows])
    image = {m.id: next((f["thumb_url"] for f in files.get(m.id, []) if f["thumb_url"]), None) for m in rows}
    best = min(rows, key=lambda m: (image[m.id] is None, not m.favorite, m.date, m.id))
    typical = BY_KEY.get(best.catalog_key) or {}
    years, more = today.year - best.date.year, len(rows) - 1

    def text(lang: str) -> tuple[str, str]:
        uk = lang == "uk"
        if uk:
            word = "рік" if years % 10 == 1 and years % 100 != 11 else "роки" if years % 10 in (2, 3, 4) and years % 100 not in (12, 13, 14) else "років"
            title = f"💭 {years} {word} тому"
        else:
            title = f"💭 {years} year{'s' if years != 1 else ''} ago today"
        body = best.title or typical.get("uk" if uk else "en") or best.story or ("Погляньте на фото" if uk else "Have a look at the photo")
        body = body if len(body) <= 140 else body[:139] + "…"
        return title, body + ((f" · і ще {more}" if uk else f" · and {more} more") if more else "")

    return text, image[best.id]


def notices(db: Session, child, now: datetime) -> list[dict]:
    """What push.py should announce around `now` (local time) for this child.
    Looked up only in the hours it may still be sent: this runs all the time."""
    out = []
    today = now.date()

    def open_since(at: time, late: timedelta) -> datetime | None:
        start = datetime.combine(today, at, tzinfo=now.tzinfo)
        return start if start <= now <= start + late else None

    late = timedelta(hours=6)
    at = open_since(MEMORY_AT, late)
    if at and (rows := memories(db, today)):
        text, image = _memory_notice(rows, db, today)
        out.append({"kind": "memories", "at": at, "late": late, "text": text, "image": image, "page": ""})
    at = open_since(AHEAD_AT, late)
    for x in week_ahead(db, child, today) if at else []:
        out.append({"kind": "special_days", "at": at, "late": late, "text": x["text"], "page": "#milestones", "family": x["family"]})
    at = open_since(WEEK_AT, late) if today.weekday() == 0 else None
    if at:
        monday = today - timedelta(days=7)
        start, end = (datetime.combine(d, time(), tzinfo=now.tzinfo) for d in (monday, today))
        logged = db.execute(
            select(Event.id).where(Event.child_id == child.id, Event.timestamp >= start, Event.timestamp < end).limit(1)
        ).first()
        if logged:

            def week_notice(lang: str) -> tuple[str, str]:
                with as_child(child.id):
                    return week_text(week_summary(db, monday), lang)

            out.append({"kind": "weekly_summary", "at": at, "late": late, "text": week_notice, "page": "#stats"})
    return out


# ---------- siblings at the same age ----------


@router.get("/siblings")
def siblings(db: Session = Depends(get_db)):
    """Every child's readings, milestones and photos by age in days."""
    files = media_store.attached(db, "moment_id")
    out = []
    for child in all_children(db):
        if child.birth_date is None:
            continue
        with as_child(child.id):
            tz = _profile_timezone(_get_profile_dict(db))
            growth = {
                key: [{"age": (d - child.birth_date).days, "value": v} for d, v in _readings(db, key, field, tz) if d >= child.birth_date]
                for key, field in GROWTH_FIELDS
            }
        if child.birth_weight_g and not any(x["age"] == 0 for x in growth["weight"]):
            growth["weight"].insert(0, {"age": 0, "value": child.birth_weight_g})
        if child.birth_length_cm and not any(x["age"] == 0 for x in growth["height"]):
            growth["height"].insert(0, {"age": 0, "value": child.birth_length_cm})
        reached, photos = {}, []
        for m in db.execute(
            select(Moment)
            .where(Moment.child_id == child.id, Moment.deleted_at.is_(None), Moment.date_precision.in_(("day", "month")))
            .order_by(Moment.date, Moment.id)
        ).scalars():
            age = (m.date - child.birth_date).days
            if m.catalog_key:
                reached[m.catalog_key] = {"age": age, "date": m.date.isoformat(), "about": m.date_precision == "month"}
            picture = next((f for f in files.get(m.id, []) if f["thumb_url"]), None)
            if picture and age >= 0 and m.kind != "health":
                typical = BY_KEY.get(m.catalog_key) or {}
                photos.append(
                    {
                        "age": age, "date": m.date.isoformat(), "file": picture,
                        "title": {"en": m.title or typical.get("en") or "", "uk": m.title or typical.get("uk") or ""},
                    }
                )
        out.append(
            {
                "id": child.id, "name": child.name, "birth_date": child.birth_date.isoformat(),
                "age": (_today(db) - child.birth_date).days,
                "growth": growth, "milestones": reached, "photos": photos,
            }
        )
    return {
        "children": out,
        "milestones": [{k: m[k] for k in ("key", "icon", "en", "uk")} for m in BY_KEY.values()],
    }
