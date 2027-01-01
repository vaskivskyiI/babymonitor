"""
Days that come round every year: the birthday, a few holidays, and the
family's own traditions (app/traditions.py). Only dates here, no database.

A moment can name the occasion it belongs to (`Moment.occasion`): a key from
OCCASIONS, or "t:<uid>" for a tradition.
"""
from datetime import date, timedelta

from app.milestones import _easters, season
from app.vaccine_schedules import add_months

# key, the milestone that records its first time, icon, EN, UK
OCCASIONS = [
    ("birthday", "first_birthday", "🎂", "Birthday", "День народження"),
    ("new_year", "first_new_year", "🎆", "New Year", "Новий рік"),
    ("christmas", "first_christmas", "🎄", "Christmas", "Різдво"),
    ("st_nicholas", "first_st_nicholas", "🎅", "St Nicholas Day", "День святого Миколая"),
    ("carnival", "first_carnival", "🎭", "Carnival", "Карнавал"),
    ("easter", "first_easter", "🐣", "Easter", "Великдень"),
    ("halloween", "first_halloween", "🎃", "Halloween", "Гелловін"),
]
OCCASION_PATTERN = f"^({'|'.join(k for k, *_ in OCCASIONS)}|t:[0-9a-f]{{32}})$"
BY_MILESTONE = {milestone: key for key, milestone, *_ in OCCASIONS}
WIDE = 7  # a party is often on the weekend before or after


def yearly(month_day: str, year: int) -> date:
    """29 February is the 28th in other years."""
    month, day = (int(x) for x in month_day.split("-"))
    try:
        return date(year, month, day)
    except ValueError:
        return date(year, month, 28)


def days_of(key: str, year: int, birth: date | None = None) -> list[tuple[date, int, int]]:
    """The main day first, each with how many days before and after it belong
    to it. Two days where the churches' calendars differ."""
    if key == "birthday":
        return [(add_months(birth, 12 * (year - birth.year)), 1, 1)] if birth else []
    if key == "easter":
        return [(d, 1, 1) for d in sorted(set(_easters(year)))]
    return {
        "new_year": [(date(year, 1, 1), 1, 1)],
        "christmas": [(date(year, 12, 25), 1, 1), (date(year + 1, 1, 7), 1, 0)],
        "st_nicholas": [(date(year, 12, 6), 1, 0), (date(year, 12, 19), 1, 0)],
        "carnival": [(_easters(year)[0] - timedelta(days=47), 5, 0)],  # Shrove Tuesday
        "halloween": [(date(year, 10, 31), 1, 1)],
    }[key]


def first_holidays(birth: date) -> list[dict]:
    """The first time of each holiday in the child's life, on its day."""
    out = []
    for key, milestone, icon, en, uk in OCCASIONS:
        if key == "birthday":
            continue
        s = season(milestone, birth, birth)
        for year in range(s["start"].year - 1, s["end"].year + 1):
            days = days_of(key, year)
            for i, (day, _, _) in enumerate(days if key == "easter" else days[:1]):
                if s["start"] <= day <= s["end"]:
                    which = (("Western", "західний"), ("Orthodox", "православний"))[i] if len(days) > 1 and key == "easter" else None
                    out.append({"milestone": milestone, "icon": icon, "date": day, "which": which})
    return out
