"""
The family's own yearly days (a name day, the day we moved in), the years of
one occasion next to each other, and what of all this belongs in the phone's
calendar and in a notice a week ahead.
"""
import functools
from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.children import all_children, as_child, current_child, get_child
from app.db import get_db
from app.milestones import BY_KEY
from app.models import Moment, Tradition
from app.moments import _birth, _clean, _hidden, _today
from app.occasions import BY_MILESTONE, OCCASIONS, WIDE, days_of, first_holidays, day_in
from app.vaccine_schedules import add_months

router = APIRouter(prefix="/api")

BEFORE, AFTER = 3, 10  # days around a tradition in which it is suggested
NOTICE_DAYS = 7


class TraditionIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    icon: str = Field(default="🎉", min_length=1, max_length=16)
    day: str = Field(pattern=r"^[a-z0-9+-]{5,10}$")  # a rule, see occasions.day_in
    photo_idea: Optional[str] = Field(default=None, max_length=300)
    child_id: Optional[int] = None  # empty: the whole family


def _apply(db: Session, row: Tradition, body: TraditionIn) -> None:
    name = _clean(body.name)
    if not name:
        raise HTTPException(400, "Enter a name")
    try:
        day_in(body.day, 2024)
    except ValueError:
        raise HTTPException(400, "There is no such day")
    if body.child_id is not None:
        get_child(db, body.child_id)
    row.name, row.icon, row.day, row.child_id = name, body.icon, body.day, body.child_id
    row.photo_idea = _clean(body.photo_idea)


def _get(db: Session, tradition_id: int) -> Tradition:
    row = db.get(Tradition, tradition_id)
    if row is None:
        raise HTTPException(404, "Tradition not found")
    return row


def _traditions(db: Session) -> list[Tradition]:
    """Of the current child and of the whole family."""
    mine = or_(Tradition.child_id.is_(None), Tradition.child_id == current_child(db).id)
    return list(db.execute(select(Tradition).where(mine).order_by(Tradition.day, Tradition.id)).scalars())


def _nearest_year(day: date, main_day) -> int:
    """Which year's occasion a moment belongs to: a New Year's party on
    30 December is next year's."""
    return min((day.year - 1, day.year, day.year + 1), key=lambda y: abs((main_day(y) - day).days))


def _moments(db: Session) -> list[Moment]:
    return list(
        db.execute(
            select(Moment)
            .where(Moment.child_id == current_child(db).id, Moment.deleted_at.is_(None), Moment.date_precision != "unknown")
            .order_by(Moment.date, Moment.time, Moment.id)
        ).scalars()
    )


def _year_of(m: Moment, main_day) -> int:
    return m.date.year if m.date_precision == "year" else _nearest_year(m.date, main_day)


def _out(row: Tradition, moments: list[Moment], today: date, birth: date | None) -> dict:
    """With its next time: this year's until it is recorded or over."""
    main = lambda y: day_in(row.day, y, birth)  # noqa: E731
    out = {
        "id": row.id, "occasion": f"t:{row.uid}", "name": row.name, "icon": row.icon, "day": row.day,
        "child_id": row.child_id, "photo_idea": row.photo_idea,
    }
    if main(today.year) is None:
        return {**out, "date": None, "start": None, "end": None}
    done = {_year_of(m, main) for m in moments if m.occasion == f"t:{row.uid}"}
    year = today.year - 1 if row.day != "birthday" else max(today.year - 1, birth.year + 1)
    while year in done or main(year) + timedelta(days=AFTER) < today:
        year += 1
    day = main(year)
    return {**out, "date": day, "start": day - timedelta(days=BEFORE), "end": day + timedelta(days=AFTER)}


@router.get("/traditions")
def list_traditions(db: Session = Depends(get_db)):
    moments, today, birth = _moments(db), _today(db), _birth(db)
    return {
        "traditions": [_out(x, moments, today, birth) for x in _traditions(db)],
        "occasions": [{"key": key, "icon": icon, "en": en, "uk": uk} for key, _, icon, en, uk in OCCASIONS],
    }


@router.post("/traditions")
def create_tradition(body: TraditionIn, db: Session = Depends(get_db)):
    row = Tradition()
    _apply(db, row, body)
    db.add(row)
    db.commit()
    return _out(row, _moments(db), _today(db), _birth(db))


@router.put("/traditions/{tradition_id}")
def update_tradition(tradition_id: int, body: TraditionIn, db: Session = Depends(get_db)):
    row = _get(db, tradition_id)
    _apply(db, row, body)
    db.commit()
    return _out(row, _moments(db), _today(db), _birth(db))


@router.delete("/traditions/{tradition_id}")
def delete_tradition(tradition_id: int, db: Session = Depends(get_db)):
    """What was recorded on those days stays."""
    db.delete(_get(db, tradition_id))
    db.commit()
    return {"ok": True}


# ---------- year by year ----------


@router.get("/years")
def years(db: Session = Depends(get_db)):
    """For every occasion the years so far, and the moments of each: those
    that say so, and those dated on its days. In a yearly photo (`idea`) only
    the former."""
    return [{**x, "years": [{k: v for k, v in y.items() if k != "spans"} for y in x["years"]]} for x in all_years(db)]


def all_years(db: Session) -> list[dict]:
    """Also with the `spans` of days that belong to each year."""
    birth, today = _birth(db), _today(db)
    moments = [m for m in _moments(db) if m.kind != "health"]
    told = {m.id: m.occasion or BY_MILESTONE.get(m.catalog_key) for m in moments}
    since = birth or (moments[0].date if moments else today)
    recorded = {m.catalog_key for m in moments if m.catalog_key}
    kinds = [
        {"key": key, "milestone": milestone, "icon": icon, "en": en, "uk": uk, "idea": None, "days": lambda y, key=key: days_of(key, y, birth)}
        for key, milestone, icon, en, uk in OCCASIONS
        if key != "birthday" or birth
    ] + [
        {"key": f"t:{x.uid}", "milestone": None, "icon": x.icon, "en": x.name, "uk": x.name, "idea": x.photo_idea,
         "days": lambda y, x=x: [(day_in(x.day, y, birth), 1, 1)]}
        for x in _traditions(db)
        if birth or x.day != "birthday"
    ]
    out = []
    for kind in kinds:
        key, days = kind["key"], functools.lru_cache(maxsize=None)(kind.pop("days"))
        party = key == "birthday" or key.startswith("t:")
        found: dict[int, list[int]] = {}
        spans_of = {}
        for year in range(since.year - 1, today.year + 1):
            spans = [(d - timedelta(days=a), d + timedelta(days=z)) for d, a, z in days(year)]
            if any(a <= today and z >= since for a, z in spans):
                found[year] = []
                spans_of[year] = [(max(a, since), min(z, today)) for a, z in spans if a <= today and z >= since]

        @functools.lru_cache(maxsize=None)  # many moments share a day
        def year_of_day(day: date, wide: int) -> int | None:
            # the years around it: a window may reach across New Year
            for year in (day.year - 1, day.year, day.year + 1):
                if any(-max(a, wide) <= (day - d).days <= max(z, wide) for d, a, z in days(year)):
                    return year
            return None

        for m in moments:
            if told[m.id] == key:
                found.setdefault(_year_of(m, lambda y: days(y)[0][0]), []).append(m.id)
            elif kind["idea"] or m.date_precision != "day":
                continue
            elif not told[m.id] or (told[m.id].startswith("t:") and not key.startswith("t:")):
                wide = WIDE if party and m.kind == "celebration" and not told[m.id] else 0
                if (year := year_of_day(m.date, wide)) is not None:
                    found.setdefault(year, []).append(m.id)
        first = kind["milestone"]
        if first in recorded or not birth:
            kind["milestone"] = None
        elif found and first:
            # only the very first time can still be recorded as a milestone
            kind["milestone_year"] = birth.year + 1 if key == "birthday" else min(found)
        out.append({**kind, "years": [{"year": y, "date": days(y)[0][0], "moments": ids, "spans": spans_of.get(y, [])} for y, ids in sorted(found.items())]})
    return out


# ---------- ahead: for the calendar link and the notices ----------


def _firsts(db: Session, birth: date | None) -> list[dict]:
    """First holidays the family wants to hear about."""
    hidden = set(_hidden(db))
    out = []
    for x in first_holidays(birth) if birth else []:
        if x["milestone"] in hidden:
            continue
        names = BY_KEY[x["milestone"]]
        en, uk = x["which"] or ("", "")
        out.append({**x, "en": names["en"] + (f" ({en})" if en else ""), "uk": names["uk"] + (f" ({uk})" if uk else "")})
    return out


def count_uk(n: int, one: str, few: str, many: str) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return f"{n} {one}"
    return f"{n} {few if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else many}"


def special_days(db: Session, since: date, until: date) -> list[dict]:
    """Birthdays, the months of the first year, first holidays and traditions
    of all children, as entries for a calendar."""
    out = []

    def add(uid: str, day: date, stamp, icon: str, en: str, uk: str, child: str | None) -> None:
        if since <= day <= until:
            out.append({"uid": uid, "date": day, "stamp": stamp, "icon": icon, "en": en, "uk": uk, "child": child})

    children = {c.id: c for c in all_children(db)}
    for child in children.values():
        birth = child.birth_date
        if birth is None:
            continue
        for n in range(1, 12):
            add(f"{child.uid}-month-{n}", add_months(birth, n), child.created_at, "👶",
                f"{n} month{'s' if n > 1 else ''} old", count_uk(n, "місяць", "місяці", "місяців"), child.name)
        for n in range(max(1, since.year - birth.year), until.year - birth.year + 1):
            add(f"{child.uid}-year-{n}", add_months(birth, 12 * n), child.created_at, "🎂",
                f"{n} year{'s' if n > 1 else ''} old", count_uk(n, "рік", "роки", "років"), child.name)
        with as_child(child.id):
            for x in _firsts(db, birth):
                add(f"{child.uid}-{x['milestone']}-{x['date']}", x["date"], child.created_at, x["icon"], x["en"], x["uk"], child.name)
    for x in db.execute(select(Tradition)).scalars():
        # on the birthday: of each child, unless it is one child's
        whose = [children.get(x.child_id)] if x.child_id or x.day != "birthday" else list(children.values())
        for child in whose:
            birth = child.birth_date if child else None
            for year in range(max(since, x.created_at.date()).year, until.year + 1):
                day = day_in(x.day, year, birth)
                if day and day >= x.created_at.date() and (x.day != "birthday" or day > birth):
                    uid = f"{x.uid}-{year}" + (f"-{child.uid}" if child and not x.child_id else "")
                    add(uid, day, x.updated_at, x.icon, x.name, x.name, child.name if child else None)
    return sorted(out, key=lambda x: (x["date"], x["uid"]))


_MONTHS_UK = "січня лютого березня квітня травня червня липня серпня вересня жовтня листопада грудня".split()
_DAYS_UK = ["понеділок", "вівторок", "середа", "четвер", "п'ятниця", "субота", "неділя"]


def week_ahead(db: Session, child, today: date) -> list[dict]:
    """What to announce: [{"family": bool, "text": lang -> (title, body)}].
    Nothing is said about a first that is already recorded."""
    day = today + timedelta(days=NOTICE_DAYS)
    with as_child(child.id):
        recorded = {m.catalog_key for m in _moments(db) if m.catalog_key}
        mine = [x for x in _firsts(db, child.birth_date) if x["date"] == day and x["milestone"] not in recorded]
    family = []
    for x in db.execute(select(Tradition).order_by(Tradition.id)).scalars():
        if x.child_id not in (None, child.id) or day_in(x.day, day.year, child.birth_date) != day:
            continue
        item = {"icon": x.icon, "en": x.name, "uk": x.name, "idea": x.photo_idea}
        if x.day != "birthday":
            (family if x.child_id is None else mine).append(item)
        elif day > child.birth_date:
            mine.append(item)

    def text_of(items: list[dict]):
        def text(lang: str) -> tuple[str, str]:
            uk = lang == "uk"
            names = ", ".join(x["uk" if uk else "en"] for x in items)
            when = f"{_DAYS_UK[day.weekday()]}, {day.day} {_MONTHS_UK[day.month - 1]}" if uk else f"{day:%A}, {day:%B} {day.day}"
            ideas = "".join(f" · 📸 {x['idea']}" for x in items if x.get("idea"))
            return f"{items[0]['icon']} {names}", f"{'За тиждень' if uk else 'In a week'}: {when}{ideas}"

        return text

    return [{"family": items is family, "text": text_of(items)} for items in (mine, family) if items]
