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

from fastapi import APIRouter, Depends
from sqlalchemy import Text, cast, select
from sqlalchemy.orm import Session

from app import relevance
from app.api import _get_profile_dict, _profile_timezone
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
    """(event id, local day, food, how much) in order of time."""
    tz = _tz(db)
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
                    yield event_id, day, food, e.get("eaten") or None


def all_foods(db: Session) -> list[dict]:
    foods: dict[str, dict] = {}
    for event_id, day, name, amount in _eaten(db):
        f = foods.setdefault(
            name.lower(), {"name": name, "times": 0, "refused": 0, "first": None, "last": None, "first_event_id": None, "last_event_id": None}
        )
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
            HealthRecord.kind.in_(("food", "allergy")),
        )
        .order_by(HealthRecord.date, HealthRecord.id)
    ).scalars().all()
    noted = {r.name.strip().lower(): r for r in records if r.kind == "food"}
    allergies = [r.name for r in records if r.kind == "allergy" and not r.end_date]
    for key, f in foods.items():
        r = noted.get(key)
        f["record_id"] = r.id if r else None
        f["reaction"] = (r.data or {}).get("reaction") if r else None
        f["allergen_guess"] = guess = None if r else guess_allergen(key)
        kind = guess or ((r.data or {}).get("allergen") if r else None)
        f["allergy"] = next((a for a in allergies if _same(a, key) or (kind and guess_allergen(a) == kind)), None)
    return sorted(foods.values(), key=lambda f: (-f["times"], f["name"].lower()))


@router.get("")
def list_foods(db: Session = Depends(get_db)):
    """Every food written down in a feeding, the most eaten first, with the
    health record about it if there is one."""
    months = relevance.months_old(current_child(db).birth_date, utcnow().astimezone(_tz(db)).date())
    return {"foods": all_foods(db), "age_months": months}


@router.get("/stats")
def food_stats(db: Session = Depends(get_db)):
    """Variety by week, favourites and what was left, and milk and meals per day by month."""
    eaten = list(_eaten(db))
    today = utcnow().astimezone(_tz(db)).date()
    if eaten and (today - eaten[-1][1]).days > 14:
        today = eaten[-1][1]  # written down earlier: as it was then
    return {"until": today, **_variety(eaten, today), "months": _months(db)}


def _variety(eaten: list[tuple], today: date) -> dict:
    first: dict[str, date] = {}
    names: dict[str, str] = {}
    by_week: dict[date, set] = defaultdict(set)
    times: Counter = Counter()
    scores: dict[str, list[float]] = defaultdict(list)
    monday = today - timedelta(days=today.weekday())
    for _, day, name, amount in eaten:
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
        return [{"name": names[k], "times": times[k], "offered": max(times[k], len(scores[k])), "eaten": round(rated[k], 2) if k in rated else None} for k in keys]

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
