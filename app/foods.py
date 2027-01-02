"""
What the child eats, read from the feeding entries: every food ever written
down, whether it was liked, and how milk gives way to meals.

Nothing is stored here. A food shows up in Health because it was eaten, and a
typo corrected in the entry is gone there as well. Only what the parents say
about a food (a reaction, an allergen) is a health record of its own. Guessing
an allergen from a name only ever asks them; it is never taken for a fact.
"""
import re
from collections import Counter, defaultdict
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import Text, cast, select
from sqlalchemy.orm import Session

from app import food_names, relevance
from app.api import _get_profile_dict, _profile_timezone, _set_setting
from app.children import child_events, current_child
from app.chore_types.feeding import FOOD, MEALS, MILK, split_foods
from app.db import get_db
from app.models import Event, HealthRecord, as_utc, utcnow

router = APIRouter(prefix="/api/foods")

SCORE = {"none": 0.0, "taste": 0.1, "little": 0.25, "half": 0.5, "most": 0.8, "all": 1.0}
LIKED_FROM, LEFT_UP_TO, MIN_RATED = 0.7, 0.3, 2
RECENT_DAYS = 60
NEW_DAYS = 30
WEEKS = 12
MONTHS = 24
LONG_AGO_DAYS, LONG_AGO_TIMES = 21, 3  # eaten often enough to be missed
AGAIN_AFTER_DAYS, AGAIN_UP_TO = 5, 10  # a refused food is worth offering about ten times
AGAIN_EACH = 4
MIN_DAYS = 3  # a month with fewer days logged says nothing

# beginnings of words, English and Ukrainian
ALLERGEN_WORDS = {
    "peanut": "peanut арахіс",
    "nuts": "almond walnut hazelnut cashew pistachio pecan nut nuts мигдал горіх фундук кешʼю кеш'ю фісташк",
    "milk": "milk yogurt yoghurt cheese butter cream kefir milkshake pudding молок йогурт сир кефір вершк масло сметан творог",
    "egg": "egg omelette omelet pancake яйц яєч яйк омлет млин",
    "wheat": "bread pasta noodle wheat semolina spaghetti macaroni couscous toast хліб макарон пшени манка манн спагет локшин батон",
    "soy": "soy tofu edamame соя соє тофу",
    "fish": "fish salmon tuna cod trout риб лосос тунец тунц тріск форел хек",
    "shellfish": "shrimp prawn crab mussel lobster кревет краб міді",
    "sesame": "sesame tahini hummus кунжут тахін хумус",
}
WHOLE_WORDS = {"cream", "butter", "nut", "nuts", "сир", "cod", "crab", "egg", "хек", "міді"}


def guess_allergen(name: str) -> str | None:
    words = re.findall(r"[\w'ʼ]+", name.lower())
    for allergen, known in ALLERGEN_WORDS.items():
        for w in words:
            if any(w in (k, k + "s") if k in WHOLE_WORDS else w.startswith(k) for k in known.split()):
                return allergen
    return None


def _same(a: str, b: str) -> bool:
    """One contains the other as whole words."""
    a, b = f" {a.lower()} ", f" {b.lower()} "
    return a in b or b in a


def _tz(db: Session):
    return _profile_timezone(_get_profile_dict(db))


def _eaten(db: Session):
    """(event id, local day, food, how much, as written) in order of time."""
    tz = _tz(db)
    called = food_names.namer(db)
    rows = db.execute(
        select(Event.id, Event.timestamp, Event.data)
        .where(Event.chore_type == "feeding", child_events(db), cast(Event.data, Text).like('%"food": "%'))
        .order_by(Event.timestamp, Event.id)
    )
    for event_id, at, data in rows:
        day = as_utc(at).astimezone(tz).date()
        for e in data.get("entries") or []:
            if isinstance(e, dict) and e.get("method") in FOOD:
                for food in split_foods(e.get("food")):
                    yield event_id, day, called(food), e.get("eaten") or None, food


def allergy_finder(db: Session):
    """A function from a food to the allergy noted to it, if there is one."""
    names = list(db.execute(
        select(HealthRecord.name).where(
            HealthRecord.child_id == current_child(db).id, HealthRecord.deleted_at.is_(None),
            HealthRecord.kind == "allergy", HealthRecord.end_date.is_(None),
        )
    ).scalars())

    def find(food: str, allergen: str | None = None) -> str | None:
        allergen = allergen or guess_allergen(food)
        return next((a for a in names if _same(a, food) or (allergen and guess_allergen(a) == allergen)), None)

    return find


def all_foods(db: Session) -> list[dict]:
    foods: dict[str, dict] = {}
    for event_id, day, name, amount, written in _eaten(db):
        f = foods.setdefault(
            name.lower(), {"name": name, "times": 0, "refused": 0, "first": None, "last": None, "first_event_id": None, "last_event_id": None,
                           "offered_last": None, "also": set(), "scores": []}
        )
        if written.lower() != name.lower():
            f["also"].add(written)
        f["offered_last"] = day
        if amount in SCORE:
            f["scores"].append(SCORE[amount])
        f["name"] = name  # the latest spelling
        f["last_event_id"] = event_id
        if amount == "none":
            f["refused"] += 1
            continue
        f["times"] += 1
        f["last"] = day
        if f["first"] is None:
            f["first"], f["first_event_id"] = day, event_id

    records = db.execute(
        select(HealthRecord)
        .where(
            HealthRecord.child_id == current_child(db).id, HealthRecord.deleted_at.is_(None),
            HealthRecord.kind == "food",
        )
        .order_by(HealthRecord.date, HealthRecord.id)
    ).scalars().all()
    called = food_names.namer(db)
    noted: dict[str, HealthRecord] = {}
    for r in records:
        key = called(r.name.strip()).lower()
        if key not in noted or not (noted[key].data or {}).get("reaction"):  # one with a reaction is the one to know about
            noted[key] = r
    allergy = allergy_finder(db)
    for key, f in foods.items():
        r = noted.get(key)
        f["record_id"] = r.id if r else None
        f["reaction"] = (r.data or {}).get("reaction") if r else None
        f["allergen_guess"] = None if r else guess_allergen(key)
        f["also"] = sorted(f["also"])
        f["allergy"] = allergy(key, (r.data or {}).get("allergen") if r else None) or next((a for x in f["also"] if (a := allergy(x))), None)
        latest = f.pop("scores")[-5:]
        f["eaten"] = round(sum(latest) / len(latest), 2) if latest else None
    return sorted(foods.values(), key=lambda f: (-f["times"], f["name"].lower()))


@router.get("")
def list_foods(db: Session = Depends(get_db)):
    """Every food written down in a feeding, the most eaten first, with the
    health record about it if there is one."""
    months = relevance.months_old(current_child(db).birth_date, utcnow().astimezone(_tz(db)).date())
    foods = all_foods(db)
    return {
        "foods": foods, "age_months": months,
        "same": food_names.probably_same(db, [f["name"] for f in foods]), "merged": food_names.merged(db),
    }


class NameIn(BaseModel):
    name: str = Field(min_length=1, max_length=300)
    same_as: str | None = Field(default=None, min_length=1, max_length=300)
    different: bool = False


@router.put("/names")
def set_name(body: NameIn, db: Session = Depends(get_db)):
    """`name` is the same food as `same_as` (null: on its own again), or with
    `different: true` it isn't, and that is not suggested again."""
    name, same_as = body.name.strip(), (body.same_as or "").strip()
    if body.different and same_as:
        value = food_names.keep_apart(db, name, same_as)
    elif same_as:
        value = food_names.merge(db, name, same_as)
    else:
        value = food_names.split(db, name)
    if value is None:
        raise HTTPException(400, "These are the same name already")
    _set_setting(db, food_names.SETTING, value)
    db.commit()
    return {"ok": True}


def worth_trying(foods: list[dict], today: date) -> list[dict]:
    """Liked but not eaten for weeks, and refused but not offered often yet.
    Never one with a reaction or an allergy."""
    safe = [f for f in foods if not f["allergy"] and not f["reaction"]]
    offered = {f["name"]: f["times"] + f["refused"] for f in safe}
    long_ago = [
        f for f in safe
        if f["times"] >= LONG_AGO_TIMES and (today - f["last"]).days >= LONG_AGO_DAYS and (f["eaten"] is None or f["eaten"] >= 0.5)
    ]
    again = [
        f for f in safe
        if offered[f["name"]] < AGAIN_UP_TO and (today - f["offered_last"]).days >= AGAIN_AFTER_DAYS
        and f["eaten"] is not None and f["eaten"] <= LEFT_UP_TO
    ]
    again.sort(key=lambda f: f["offered_last"], reverse=True)
    return [
        {"name": f["name"], "why": why, "offered": offered[f["name"]], "last": f["offered_last"]}
        for why, some in (("refused", again), ("long", long_ago))
        for f in some[:AGAIN_EACH]
    ]


@router.get("/stats")
def food_stats(db: Session = Depends(get_db)):
    """Variety by week, favourites and what was left, and milk and meals per day by month."""
    eaten = list(_eaten(db))
    today = utcnow().astimezone(_tz(db)).date()
    known = all_foods(db)
    again = worth_trying(known, today)
    careful = {f["name"].lower() for f in known if f["allergy"] or f["reaction"]}
    if eaten and (today - eaten[-1][1]).days > 14:
        again = []
        today = eaten[-1][1]  # written down earlier: as it was then
    return {"until": today, "again": again, **_variety(eaten, today, careful), "months": _months(db)}


def _variety(eaten: list[tuple], today: date, careful: set[str]) -> dict:
    """`careful`: foods with an allergy or a reaction, marked with `warn`."""
    first: dict[str, date] = {}
    names: dict[str, str] = {}
    by_week: dict[date, set] = defaultdict(set)
    times: Counter = Counter()
    scores: dict[str, list[float]] = defaultdict(list)
    monday = today - timedelta(days=today.weekday())
    for _, day, name, amount, _ in eaten:
        key = name.lower()
        names[key] = name
        if amount != "none":
            first.setdefault(key, day)
            by_week[day - timedelta(days=day.weekday())].add(key)
        if day > today - timedelta(days=RECENT_DAYS):
            times[key] += amount != "none"
            if amount in SCORE:
                scores[key].append(SCORE[amount])
    start = max(monday - timedelta(weeks=WEEKS - 1), min(by_week, default=monday))
    weeks = []
    while start <= monday:
        weeks.append({
            "monday": start, "foods": len(by_week.get(start, ())),
            "new": sum(1 for d in first.values() if start <= d < start + timedelta(days=7)),
        })
        start += timedelta(days=7)
    rated = {k: sum(v) / len(v) for k, v in scores.items() if len(v) >= MIN_RATED}

    def out(keys) -> list[dict]:
        return [{"name": names[k], "times": times[k], "offered": max(times[k], len(scores[k])), "eaten": round(rated[k], 2) if k in rated else None, "warn": k in careful} for k in keys]

    usual = [k for k, n in times.most_common() if n]
    return {
        "total": len(first),
        "weeks": weeks,
        "often": out(usual[:10]),
        "favourites": out(sorted((k for k in rated if rated[k] >= LIKED_FROM), key=lambda k: (-times[k], -rated[k]))[:8]),
        "left": out(sorted((k for k in rated if rated[k] <= LEFT_UP_TO), key=lambda k: (rated[k], -len(scores[k])))[:8]),
        "new": [{"name": names[k], "first": d} for k, d in sorted(first.items(), key=lambda x: x[1], reverse=True) if d > today - timedelta(days=NEW_DAYS)],
    }


def _months(db: Session) -> list[dict]:
    """Per day on which feeding was logged: sittings with milk, meals, snacks and ml of milk."""
    tz = _tz(db)
    months: dict[str, dict] = {}
    for at, data in db.execute(
        select(Event.timestamp, Event.data).where(Event.chore_type == "feeding", child_events(db)).order_by(Event.timestamp)
    ):
        day = as_utc(at).astimezone(tz).date()
        m = months.setdefault(day.strftime("%Y-%m"), {"days": set(), "milk": 0, "meals": 0, "snacks": 0, "ml": 0, "ml_days": set()})
        m["days"].add(day)
        methods = {e.get("method") for e in data.get("entries") or [] if isinstance(e, dict) and e.get("eaten") != "none"}
        m["milk"] += bool(methods & set(MILK))
        m["meals"] += bool(methods & set(MEALS))
        m["snacks"] += "snack" in methods and not methods & set(MEALS)
        if data.get("total_amount_ml"):
            m["ml"] += data["total_amount_ml"]
            m["ml_days"].add(day)
    keys = sorted(months)
    with_food = [i for i, k in enumerate(keys) if months[k]["meals"] or months[k]["snacks"]]
    if not with_food:
        return []
    return [
        {
            "month": k, "days": n,
            **{name: round(m[name] / n, 1) for name in ("milk", "meals", "snacks")},
            "milk_ml": round(m["ml"] / len(m["ml_days"])) if m["ml_days"] else None,
        }
        for k in keys[max(0, with_food[0] - 3):][-MONTHS:]
        if (n := len((m := months[k])["days"])) >= MIN_DAYS
    ]
