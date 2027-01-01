"""
Official childhood vaccination calendars, one JSON file per country.

Adding a country means adding a file; nothing else refers to it. Every file
names the year and the official page it was taken from, and only holds what
that page says. Ages:

  from_months / to_months   since birth; no `to` = the calendar gives a single age
  school_years [7, 8]       1 September of birth year + 7 to 30 June of birth year + 8
  after {dose, from, to}    months after that dose was actually given
  protects                  the diseases, in the words of matching.py
  born_from / born_before   only for children born in that period (vaccine or dose)

Which dose a record stands for is kept in the record (`data.schedule_key`,
e.g. "SI:hexa:1"), so a dose's keys must not change once published.
"""
import json
from datetime import date, timedelta
from pathlib import Path


def _load() -> dict[str, dict]:
    out = {}
    for path in sorted(Path(__file__).parent.glob("*.json")):
        out[path.stem] = json.loads(path.read_text(encoding="utf-8"))
    return out


SCHEDULES = _load()


def add_months(d: date, months: int) -> date:
    """Same day N months on; the 31st becomes the last day of a short month."""
    y, m = divmod(d.year * 12 + d.month - 1 + months, 12)
    first_next = date(y + (m == 11), (m + 1) % 12 + 1, 1)
    return date(y, m + 1, min(d.day, (first_next - timedelta(days=1)).day))


def _applies(item: dict, birth: date | None) -> bool:
    if birth is None:
        return True
    iso = birth.isoformat()
    return item.get("born_from", "") <= iso and not (item.get("born_before") and iso >= item["born_before"])


def _window(dose: dict, birth: date | None, previous: date | None) -> tuple[date | None, date | None]:
    after = dose.get("after")
    start, span = (previous, after) if after else (birth, dose)
    if start is None:
        return None, None
    if "school_years" in dose:
        first, last = dose["school_years"]
        return date(birth.year + first, 9, 1), date(birth.year + last, 6, 30)
    to = span.get("to_months")
    return add_months(start, span["from_months"]), add_months(start, to) if to is not None else None


def doses_for(country: str | None, birth: date | None, given: dict[str, date]) -> list[dict]:
    """The calendar's doses for a child, in order of age. `given` holds the
    dates of recorded (or planned) doses by schedule key."""
    out = []
    for v in SCHEDULES.get(country, {}).get("vaccines", []):
        if not _applies(v, birth):
            continue
        for d in v["doses"]:
            if not _applies(d, birth):
                continue
            after = d.get("after")
            previous = given.get(f"{country}:{v['key']}:{after['dose']}") if after else None
            start, end = _window(d, birth, previous)
            out.append(
                {
                    "key": f"{country}:{v['key']}:{d['key']}",
                    "name": v["name"],
                    "protects": v["protects"],
                    "dose_no": d.get("dose_no"),
                    "mandatory": v["mandatory"],
                    "notes": [n for n in (v.get("note"), d.get("note")) if n],
                    "from": start,
                    "to": end,
                    "from_months": d.get("from_months"),
                    "to_months": d.get("to_months"),
                    "after": after,
                    "after_dose_no": next((x.get("dose_no") for x in v["doses"] if after and x["key"] == after["dose"]), None),
                }
            )
    # doses without a date yet stay behind the dose they follow
    at, last = {}, date.max
    for d in out:
        last = d["from"] or (last if d["after"] else date.max)
        at[d["key"]] = last
    return sorted(out, key=lambda d: at[d["key"]])
