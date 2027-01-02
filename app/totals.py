"""Everything ever recorded, added up: all the milk, diapers, hours asleep."""
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api import _get_chore_type, _get_profile_dict, _profile_timezone
from app.children import child_events
from app.db import get_db
from app.models import Event, as_utc

router = APIRouter(prefix="/api")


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
        # the last weight is not something to add up
        names = [f.name for f in ct.numeric_fields() if f.stat_agg != "last"]
        if not names and ct.numeric_fields():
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
