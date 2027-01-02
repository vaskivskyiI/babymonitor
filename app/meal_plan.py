"""
The meals planned for the coming days, one setting per child and day. Recording
a planned meal adds an ordinary feeding whose entry says which plan it came
from (`plan`: "2027-01-05:lunch"); whether a meal was eaten is read from there,
so an undone or deleted entry is open again and nothing has to be kept in step.
"""
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import Text, cast, or_, select
from sqlalchemy.orm import Session

from app.api import _get_profile_dict, _profile_timezone, _set_setting
from app.children import child_events, child_key, find_setting
from app.chore_types.feeding import split_foods
from app.db import get_db
from app.foods import allergy_finder
from app.models import Event, Setting, utcnow

router = APIRouter(prefix="/api/meal-plan")

SLOTS = ("breakfast", "lunch", "dinner", "snack")
Slot = Literal["breakfast", "lunch", "dinner", "snack"]
KEEP_DAYS = 60
AHEAD_DAYS = 90


def _today(db: Session) -> date:
    return utcnow().astimezone(_profile_timezone(_get_profile_dict(db))).date()


def _key(db: Session, day: date) -> str:
    return child_key(db, f"meal_plan:{day.isoformat()}")


def _planned(db: Session, day: date) -> dict[str, str]:
    row = find_setting(db, _key(db, day))
    return dict(row.value or {}) if row else {}


def _eaten(db: Session, days: list[date]) -> dict[str, int]:
    """"2027-01-05:lunch" -> the entry it was recorded with"""
    text = cast(Event.data, Text)
    rows = db.execute(
        select(Event.id, Event.data).where(
            Event.chore_type == "feeding", child_events(db), or_(*(text.like(f'%"plan": "{d.isoformat()}:%') for d in days))
        )
    )
    return {e["plan"]: event_id for event_id, data in rows for e in data.get("entries") or [] if isinstance(e, dict) and e.get("plan")}


def _tidy(db: Session, today: date) -> None:
    prefix = child_key(db, "meal_plan:")
    oldest = prefix + (today - timedelta(days=KEEP_DAYS)).isoformat()
    for row in db.execute(select(Setting).where(Setting.key >= prefix, Setting.key < oldest)).scalars():
        db.delete(row)


def _check(db: Session, day: date) -> date:
    today = _today(db)
    if not today - timedelta(days=KEEP_DAYS) <= day <= today + timedelta(days=AHEAD_DAYS):
        raise HTTPException(400, "This day is too far away")
    return today


@router.get("")
def get_plan(since: date | None = None, days: int = 1, db: Session = Depends(get_db)):
    """From `since` (default: today), for each day and meal what is planned,
    the entry it was recorded with, and an allergy noted to any of it."""
    if not 1 <= days <= 31:
        raise HTTPException(400, "1 to 31 days")
    first = since or _today(db)
    span = [first + timedelta(days=n) for n in range(days)]
    planned = {d: _planned(db, d) for d in span}
    eaten = _eaten(db, span) if any(planned.values()) else {}
    allergy = allergy_finder(db)
    return [
        {
            "date": d,
            "meals": {
                slot: {
                    "food": food, "event_id": eaten.get(f"{d.isoformat()}:{slot}"),
                    "allergy": next((a for f in split_foods(food) if (a := allergy(f))), None),
                }
                for slot in SLOTS
                if (food := planned[d].get(slot))
            },
        }
        for d in span
    ]


class MealIn(BaseModel):
    food: str = Field(max_length=300)


@router.put("/{day}/{slot}")
def plan_meal(day: date, slot: Slot, body: MealIn, db: Session = Depends(get_db)):
    """An empty `food` takes it off the plan."""
    today = _check(db, day)
    meals = _planned(db, day)
    meals.pop(slot, None)
    if food := ", ".join(split_foods(body.food)):
        meals[slot] = food
    _set_setting(db, _key(db, day), meals)
    _tidy(db, today)
    db.commit()
    return {"food": food}


class CopyIn(BaseModel):
    since: date


@router.post("/copy")
def copy_week(body: CopyIn, db: Session = Depends(get_db)):
    """Fills what is still empty in the seven days from `since` with the same weekday of the week before."""
    _check(db, body.since)
    _check(db, body.since + timedelta(days=6))
    filled = 0
    for n in range(7):
        day = body.since + timedelta(days=n)
        meals = _planned(db, day)
        before = _planned(db, day - timedelta(days=7))
        new = {slot: food for slot, food in before.items() if slot not in meals}
        if new:
            _set_setting(db, _key(db, day), {**meals, **new})
            filled += len(new)
    db.commit()
    return {"filled": filled}
