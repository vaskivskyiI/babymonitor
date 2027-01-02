"""Everything ever recorded, added up: all the milk, diapers, hours asleep."""
from datetime import date, datetime, time, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api import _get_chore_type, _get_profile_dict, _profile_timezone
from app.children import child_events, current_child
from app.db import get_db
from app.models import Event, as_utc
from app.moments import age_in_months

router = APIRouter(prefix="/api")


def _summed(ct) -> list[str] | None:
    """What of a kind can be added up. The last weight can't: then None."""
    names = [f.name for f in ct.numeric_fields() if f.stat_agg != "last"]
    return None if not names and ct.numeric_fields() else names


@router.get("/totals")
def totals(start: date | None = None, end: date | None = None, db: Session = Depends(get_db)):
    """Since the beginning, or from one day to another (both included)."""
    tz = _profile_timezone(_get_profile_dict(db))
    span = [child_events(db)]
    if start:
        span.append(Event.timestamp >= datetime.combine(start, time(), tz))
    if end and end < date.max:
        span.append(Event.timestamp < datetime.combine(end + timedelta(days=1), time(), tz))
    out = []
    for key in db.execute(select(Event.chore_type).where(*span).distinct()).scalars().all():
        ct = _get_chore_type(key, db)
        names = _summed(ct)
        if names is None:
            continue
        sums = [func.sum(func.json_extract(Event.data, f'$."{n}"')) for n in names]
        count, first, last, *values = db.execute(
            select(func.count(Event.id), func.min(Event.timestamp), func.max(Event.timestamp), *sums).where(
                Event.chore_type == key, *span
            )
        ).one()
        out.append(
            {
                "key": key,
                "count": count,
                "first": as_utc(first),
                "last": as_utc(last),
                "sums": {n: round(v, 1) for n, v in zip(names, values) if isinstance(v, (int, float)) and v},
            }
        )
    return out


@router.get("/totals/months")
def by_month(key: str, by: Literal["month", "age"] = "month", db: Session = Depends(get_db)):
    """One kind, added up per calendar month ("2026-03") or per month of age
    (0 is the first one). Months without an entry are left out."""
    names = _summed(_get_chore_type(key, db))
    if names is None:
        raise HTTPException(400, "This cannot be added up")
    birth = current_child(db).birth_date
    if by == "age" and birth is None:
        return []
    tz = _profile_timezone(_get_profile_dict(db))
    values = [func.json_extract(Event.data, f'$."{n}"') for n in names]
    out: dict = {}
    for at, *row in db.execute(select(Event.timestamp, *values).where(Event.chore_type == key, child_events(db))):
        day = as_utc(at).astimezone(tz).date()
        if by == "month":
            bucket = f"{day:%Y-%m}"
        elif day < birth:
            continue
        else:
            bucket = age_in_months(birth, day)
        m = out.setdefault(bucket, {"month": bucket, "count": 0, "sums": {}})
        m["count"] += 1
        for name, v in zip(names, row):
            if isinstance(v, (int, float)) and v:
                m["sums"][name] = round(m["sums"].get(name, 0) + v, 1)
    return [out[k] for k in sorted(out)]
