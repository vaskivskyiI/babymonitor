"""
What is worth showing at the moment.

A kind of entry is either recorded now or paused. Paused means: no card on
Today, no reminder, not offered first when adding something - while everything
recorded stays in the history, on the days, in the statistics and in the
competition. Which ones are on is the family's choice (app/children.py); this
module only works out what to suggest, from the child's age and from use:

- a kind usual at this age that was never recorded -> start it?
- one that is on, but wasn't used for weeks (or ever) -> pause it?

The buttons of a kind follow use by themselves (`adaptive_actions`): one that
wasn't needed for three weeks disappears, one that was used once through the
form comes back. They can also be kept or hidden by hand.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Optional

from app.chore_types.base import ChoreType

BUTTON_IDLE = timedelta(days=21)  # before the newest entry, so a holiday hides nothing
SETTLED_ENTRIES = 10  # with fewer, or in the first week, the buttons usual at this age are shown
SETTLED_AFTER = timedelta(days=7)
NEVER_USED_AFTER = timedelta(days=14)
ASK_AGAIN_AFTER = timedelta(days=60)
MAX_START_HINTS = 2


def months_old(birth: Optional[date], today: date) -> Optional[float]:
    return (today - birth).days / 30.44 if birth else None


def within(ages, months: float) -> bool:
    lo, hi = ages
    return months >= lo and (hi is None or months < hi)


def fits(ct: ChoreType, months: Optional[float]) -> bool:
    return months is None or within(ct.ages, max(0.0, months))


def for_new_child(types: list[ChoreType], months: Optional[float]) -> set[str]:
    """What is recorded from the start."""
    return {
        ct.key
        for ct in types
        if (fits(ct, months) if not ct.optional else months is not None and ct.starter_ages and within(ct.starter_ages, months))
    }


# ---------- buttons ----------


def action_key(action: dict) -> str:
    if action.get("key"):
        return action["key"]
    if action.get("id") is not None:
        return f"own:{action['id']}"
    return "data:" + ",".join(f"{k}={v}" for k, v in sorted((action.get("data") or {}).items()))


def _matches(action: dict, data: dict, values) -> bool:
    if action.get("match_field"):
        entries = data.get(action.get("entries_field") or "entries") or []
        return any(isinstance(e, dict) and e.get(action["match_field"]) in values for e in entries)
    return all((data.get(k) or None) == (v or None) for k, v in (action.get("data") or {}).items())


def mark_buttons(ct: ChoreType, actions: list[dict], choices: dict, use: Optional[dict], recent: list[dict], months: Optional[float]) -> list[dict]:
    """Adds to each button its `key`, the family's choice (`show`: auto,
    always or never) and whether it is `shown` now. `recent`: the data of the
    entries of the last weeks before the newest one."""
    age = max(0.0, months or 0.0)
    settled = bool(use) and use["n"] >= SETTLED_ENTRIES and use["last"] - use["first"] >= SETTLED_AFTER
    by_method = {a["match_value"]: a for a in ct.quick_actions() if a.get("match_field")}
    out = []
    for a in actions:
        usual = by_method.get(a.get("match_value"), {})  # a button of one's own follows its method
        ages, introduce = usual.get("ages") or (0, None), usual.get("introduce")
        key = action_key(a)
        show = choices.get(key, "auto")
        if show == "auto" and ct.adaptive_actions:
            shown = (
                any(_matches(a, d, usual.get("covers") or [a.get("match_value")]) for d in recent)
                or (not settled and within(ages, age))
                or bool(introduce and months is not None and within(introduce, age))
            )
        else:
            shown = show != "never"
        out.append({**{k: v for k, v in a.items() if k not in ("ages", "introduce", "covers")}, "key": key, "show": show, "shown": shown})
    return out


# ---------- suggestions ----------


def hints(types: list[ChoreType], off: set[str], use: dict[str, dict], months: Optional[float], dismissed: dict, resumed: dict, now: datetime) -> dict[str, dict]:
    """key -> {"do": "pause" | "start", "why": "idle" | "never" | "age", "days"?}"""

    def waved_off(key: str, do: str) -> bool:
        d = dismissed.get(key)
        if not d or d.get("do") != do:
            return False
        return do == "start" or now - datetime.fromisoformat(d["at"]) < ASK_AGAIN_AFTER

    out: dict[str, dict] = {}
    begun = min((u["first"] for u in use.values()), default=None)
    start = []
    for ct in types:
        u = use.get(ct.key)
        if ct.key in off:
            if u is None and ct.suggest_ages and months is not None and within(ct.suggest_ages, months) and not waved_off(ct.key, "start"):
                start.append(ct)
            continue
        if waved_off(ct.key, "pause"):
            continue
        since = resumed.get(ct.key)
        if u is not None:
            idle = now - max(u["last"], since or u["last"])
            if idle > timedelta(days=ct.idle_days):
                out[ct.key] = {"do": "pause", "why": "idle", "days": idle.days}
        elif begun and now - max(begun, since or begun) > NEVER_USED_AFTER:
            out[ct.key] = {"do": "pause", "why": "never"}
    # the ones whose time has just come first
    start.sort(key=lambda ct: -ct.suggest_ages[0])
    for ct in start[:MAX_START_HINTS]:
        out[ct.key] = {"do": "start", "why": "age"}
    return out


# ---------- sets for a stage of life ----------

EARLY = ["tummy_time", "crying", "head"]
PRESETS = [
    {
        "key": "newborn", "label": "Newborn", "icon": "👶", "about": "Feeds, diapers, sleep and growth", "ages": (0, 5),
        "start": ["feeding", "diaper", "sleep", "bath", "weight", "height", "head", "vitamin_d", "tummy_time"], "pause": ["water"],
    },
    {
        "key": "solids", "label": "Starting solids", "icon": "🥣", "about": "First foods, water and the first teeth", "ages": (5, 12),
        "start": ["feeding", "diaper", "sleep", "water", "teeth"], "pause": ["tummy_time", "crying"],
    },
    {
        "key": "toddler", "label": "Toddler", "icon": "🧸", "about": "Meals, one nap, lots of outdoors", "ages": (12, 24),
        "start": ["feeding", "diaper", "sleep", "teeth", "outdoors", "reading", "shoe_size"], "pause": EARLY,
    },
    {
        "key": "potty", "label": "Potty training", "icon": "🚽", "about": "Successes, accidents and dry nights", "ages": (20, 42),
        "start": ["potty", "dry_night"], "pause": EARLY,
    },
    {
        "key": "preschool", "label": "Preschool", "icon": "🎨", "about": "No more diapers or feeds to count", "ages": (36, 72),
        "start": ["teeth", "reading", "outdoors", "mood", "height", "weight", "shoe_size"],
        "pause": [*EARLY, "feeding", "diaper", "bath", "water"],
    },
    {
        "key": "school", "label": "School", "icon": "🎒", "about": "Homework, sport and growing", "ages": (72, None),
        "start": ["homework", "sport", "reading", "screen_time", "helping", "height", "weight", "shoe_size"],
        "pause": [*EARLY, "feeding", "diaper", "bath", "water", "potty", "dry_night", "sleep"],
    },
    {
        "key": "break", "label": "Holiday", "icon": "🏖️", "about": "Only the essentials, the rest comes back on a day you choose", "ages": (0, None),
        "start": [], "keep": ["feeding", "diaper", "sleep"], "until": True,
    },
]


STAGE_MONTHS = 4  # how long after it began a stage still counts as new


def stage_reached(months: Optional[float], seen: list[str]) -> Optional[dict]:
    """The stage that began lately, unless the family has seen its set already."""
    if months is None:
        return None
    for p in reversed(PRESETS):
        if p["ages"][0] and p["ages"][0] <= months < p["ages"][0] + STAGE_MONTHS:
            return None if p["key"] in seen else p
    return None


def preset_out(preset: dict, types: list[ChoreType], off: set[str], months: Optional[float]) -> dict:
    keys = [ct.key for ct in types]
    keep = preset.get("keep")
    pause = [ct.key for ct in types if ct.per_child and ct.key not in keep] if keep else preset["pause"]
    return {
        **{k: preset[k] for k in ("key", "label", "icon", "about")},
        "fits_age": months is not None and not keep and within(preset["ages"], max(0.0, months)),
        "until": bool(preset.get("until")),  # asks for the day on which they come back
        "start": [k for k in preset["start"] if k in keys and k in off],
        "pause": [k for k in pause if k in keys and k not in off],
    }
