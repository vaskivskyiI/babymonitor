"""
The child's rhythm: at what times of the day sleep and feeds usually begin (for
"Likely next" on Today and the notification shortly before), and how the nights
and naps change over the months.
"""
import statistics
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api import _effective_chore_types, _get_chore_type, _get_profile_dict, _profile_timezone
from app.chore_types.sleep import _parse_ts
from app.children import child_events
from app.db import get_db
from app.models import Event, as_utc, utcnow

router = APIRouter(prefix="/api")

LIKELY = ("feeding", "sleep")
DAYS = 14  # a rhythm older than that is no longer the rhythm
SLOT = 15  # minutes
SLOTS = 1440 // SLOT
NEAR = 2  # slots: a feed counts for the half hour around it
SLEEP_BEFORE = timedelta(hours=16)  # a sleep that began the evening before
DONE_BEFORE = timedelta(minutes=45)  # an entry this close before its usual time was that one
LATE = timedelta(minutes=30)


def _recent(db: Session, tz, now: datetime) -> list[tuple[str, datetime, datetime | None]]:
    """(kind, start, end) of everything since DAYS days before today."""
    first = datetime.combine(now.astimezone(tz).date() - timedelta(days=DAYS), time.min, tzinfo=tz)
    rows = db.execute(
        select(Event.chore_type, Event.timestamp, Event.data)
        .where(child_events(db), Event.timestamp >= first - SLEEP_BEFORE, Event.timestamp <= now)
        .order_by(Event.timestamp)
    )
    return [(kind, as_utc(ts), as_utc(end) if (end := _parse_ts((data or {}).get("ended_at"))) else None) for kind, ts, data in rows]


def _sleep_starts(slots: list[int], days: int) -> list[int]:
    """Where a time begins at which the child sleeps on at least half of the days."""
    on = [n * 2 >= days for n in slots]
    for i in range(1, SLOTS - 1):
        on[i] = on[i] or (on[i - 1] and on[i + 1])  # a short break
    if all(on):
        return []
    return [i * SLOT for i in range(SLOTS) if on[i] and on[(i + 1) % SLOTS] and not on[i - 1]]


def _peaks(slots: list[int], days: int, minutes: list[int]) -> list[int]:
    """The times something happens around on most days."""
    enough = days * (0.75 if days < 10 else 0.6)  # few days agree by chance more easily
    left = {i: n for i, n in enumerate(slots) if n >= enough}
    found = []
    while left:
        top = max(left.values())
        best = sorted(i for i, n in left.items() if n == top)
        middle = best[len(best) // 2]
        around = sorted(m for m in minutes if abs(m / SLOT - middle - 0.5) <= NEAR + 0.5)
        found.append(5 * round(around[len(around) // 2] / 5))
        left = {i: n for i, n in left.items() if abs(i - middle) > NEAR * 2}
    return sorted(found)


def usual_times(events: list, tz, today: date) -> dict[str, list[int]]:
    """Minutes of the day at which the kinds of LIKELY usually begin, from the
    full days before `today`. The same rules as the typical day in days.js."""
    days = [today - timedelta(days=n) for n in range(DAYS, 0, -1)]
    logged = {start.astimezone(tz).date() for _, start, _ in events} & set(days)
    out = {}
    for kind in LIKELY:
        mine = [(a.astimezone(tz), b and b.astimezone(tz)) for k, a, b in events if k == kind]
        per_day: dict[date, set[int]] = defaultdict(set)
        minutes = []
        for start, end in mine:
            if kind == "sleep":
                if end is None:
                    continue  # still going on, or never ended
                for d in {start.date(), end.date()} & set(days):
                    a = start.hour * 60 + start.minute if start.date() == d else 0
                    b = end.hour * 60 + end.minute if end.date() == d else 1440
                    per_day[d].update(range(round(a / SLOT), round(b / SLOT)))
            elif start.date() in days:
                minute = start.hour * 60 + start.minute
                minutes.append(minute)
                slot = minute // SLOT
                per_day[start.date()].update(range(max(0, slot - NEAR), min(SLOTS, slot + NEAR + 1)))
        if len(per_day) < 3 or len(per_day) * 2 < len(logged):
            continue
        slots = [sum(i in s for s in per_day.values()) for i in range(SLOTS)]
        out[kind] = _sleep_starts(slots, len(per_day)) if kind == "sleep" else _peaks(slots, len(per_day), minutes)
    return out


def asleep(events: list, now: datetime) -> bool:
    return any(k == "sleep" and end is None and now - start < timedelta(days=1) for k, start, end in events)


def likely_next(events: list, usual: dict[str, list[int]], tz, now: datetime) -> dict[str, datetime]:
    """When each kind is to be expected: its first usual time that is not long
    past and that the last entry has not already taken care of."""
    today = now.astimezone(tz).date()
    out = {}
    for kind, minutes in usual.items():
        if kind == "sleep" and asleep(events, now):
            continue
        last = max((end or start for k, start, end in events if k == kind), default=None)
        for day in (today, today + timedelta(days=1)):
            for m in minutes:
                at = datetime.combine(day, time(*divmod(m % 1440, 60)), tzinfo=tz)
                if kind not in out and at > now - LATE and (last is None or last < at - DONE_BEFORE) and at - now < timedelta(hours=12):
                    out[kind] = at
    return out


def expected(db: Session, tz, now: datetime) -> dict[str, datetime]:
    events = _recent(db, tz, now)
    return likely_next(events, usual_times(events, tz, now.astimezone(tz).date()), tz, now)


@router.get("/likely-next")
def get_likely_next(db: Session = Depends(get_db)):
    tz = _profile_timezone(_get_profile_dict(db))
    on = {ct.key for ct in _effective_chore_types(db, enabled_only=True)}
    return {kind: at for kind, at in expected(db, tz, utcnow()).items() if kind in on}


# ---------- over the months ----------

MIN_DAYS = 5  # fewer say nothing about a month


def _mid(values: list) -> float | None:
    return round(statistics.median(values)) if len(values) >= MIN_DAYS else None


def _mean(values: list, digits: int = 0) -> float | None:
    return round(statistics.fmean(values), digits or None) if len(values) >= MIN_DAYS else None


@router.get("/rhythm")
def rhythm(months: int = Query(12, ge=1, le=240), db: Session = Depends(get_db)):
    """Nights, naps and feeds month by month, the current one until yesterday.
    `bedtime` goes past 1440 after midnight, so that it can be drawn."""
    profile = _get_profile_dict(db)
    tz = _profile_timezone(profile)
    today = utcnow().astimezone(tz).date()
    n = today.year * 12 + today.month - months
    first = datetime(n // 12, n % 12 + 1, 1, tzinfo=tz)
    rows = db.execute(
        select(Event).where(child_events(db), Event.chore_type.in_(LIKELY), Event.timestamp >= first - SLEEP_BEFORE).order_by(Event.timestamp)
    ).scalars().all()
    sleep = _get_chore_type("sleep", db).stats_extra([e for e in rows if e.chore_type == "sleep"], tz, profile).get("sleep_analysis", {})
    feeds: dict[str, int] = defaultdict(int)
    for e in rows:
        if e.chore_type == "feeding":
            feeds[as_utc(e.timestamp).astimezone(tz).date().isoformat()] += 1

    by: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    start, end = first.date().isoformat(), today.isoformat()
    for d in sleep.get("per_day", []):
        if start <= d["date"] < end and d["total_min"]:
            m = by[d["date"][:7]]
            m["sleep"].append(d["total_min"])
            m["night"].append(d["night_min"])
            m["naps"].append(d["naps"])
    for x in sleep.get("nights", []):
        if start <= x["date"] < end:
            m = by[x["date"][:7]]
            m["bedtime"].append(x["bedtime_min"] + (1440 if x["bedtime_min"] < 720 else 0))
            m["wake"].append(x["wake_min"])
            m["wakeups"].append(x["wakeups"])
    for day, count in feeds.items():
        if start <= day < end:
            by[day[:7]]["feeds"].append(count)
    out = []
    for month in sorted(by):
        m = by[month]
        row = {
            "month": month,
            "bedtime": _mid(m["bedtime"]), "wake": _mid(m["wake"]), "night": _mean(m["night"]), "sleep": _mean(m["sleep"]),
            "naps": _mean(m["naps"], 1), "wakeups": _mean(m["wakeups"], 1), "feeds": _mean(m["feeds"], 1),
        }
        if any(v is not None for k, v in row.items() if k != "month"):
            out.append(row)
    return {"months": out}
