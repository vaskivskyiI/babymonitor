"""
The electronic book: the whole story, one volume per year, with its videos.
The same answer fills the book in the app and the page behind a private link
(app/share.py), which may leave things out.
"""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app import media as media_store
from app.children import child_key, current_child, find_setting
from app.db import get_db
from app.looking_back import _anniversary, _month_after, _today
from app.milestones import BY_KEY
from app.models import Moment
from app.totals import totals

router = APIRouter(prefix="/api")

# a year of life ("life-2", the third one), a calendar year or a month
PART = r"^(life-\d{1,3}|\d{4}|\d{4}-(0[1-9]|1[0-2]))$"


def is_month(part: str | None) -> bool:
    return bool(part) and len(part) == 7 and not part.startswith("life-")


def part_days(birth: date | None, part: str) -> tuple[date, date]:
    """First day, and the day after the last one. What came before the birth
    opens the first volume."""
    if part.startswith("life-"):
        n = int(part[5:])
        if birth is None or n > 150:
            raise HTTPException(404, "Unknown date")
        return (_anniversary(birth, n) if n else date.min), _anniversary(birth, n + 1)
    if part < "1900":
        raise HTTPException(404, "Unknown date")
    if len(part) == 4:
        return date(int(part), 1, 1), date(int(part) + 1, 1, 1)
    first = date.fromisoformat(f"{part}-01")
    return first, _month_after(first)


def in_part(birth: date | None, part: str | None) -> list:
    """Conditions for the moments that belong to it (None: all of them)."""
    shown = [Moment.child_id.is_not(None), Moment.deleted_at.is_(None), Moment.kind != "health"]
    if part is None:
        return shown
    first, after = part_days(birth, part)
    return [*shown, Moment.date_precision != "unknown", Moment.date >= first, Moment.date < after]


def choices(db: Session) -> dict:
    """What was decided for the photo book (see /api/book)."""
    row = find_setting(db, child_key(db, "book"))
    return {"hidden": [], "photos": [], "captions": {}, "dedications": {}, "covers": {}, **(row.value if row else {})}


def _volumes(db: Session, only: str | None) -> list[dict]:
    """The years that have something in them, oldest first. Undated moments go
    into the last one."""
    child = current_child(db)
    birth = child.birth_date
    if is_month(only):
        return [{"part": only, "count": 1}]
    count: dict[str, int] = {}
    for day, precision in db.execute(
        select(Moment.date, Moment.date_precision).where(*in_part(birth, only), Moment.child_id == child.id)
    ):
        if precision == "unknown":
            continue
        if birth:
            n = day.year - birth.year
            part = f"life-{max(0, n - (day < _anniversary(birth, n)) if n > 0 else 0)}"
        else:
            part = str(day.year)
        if only and not only.startswith("life-"):
            part = only  # a calendar year stays one volume
        count[part] = count.get(part, 0) + 1
    order = sorted(count, key=lambda p: int(p.removeprefix("life-")))
    return [{"part": p, "count": count[p]} for p in order]


def _numbers(db: Session, first: date, last: date) -> dict:
    by = {x["key"]: x for x in totals(start=first, end=last, db=db)}
    wanted = {
        "milk": ("feeding", "total_amount_ml"), "feeds": ("feeding", None), "sleep": ("sleep", "duration_minutes"),
        "diapers": ("diaper", None), "baths": ("bath", None),
    }
    found = {k: (by[key]["sums"].get(name) if name else by[key]["count"]) for k, (key, name) in wanted.items() if key in by}
    return {k: v for k, v in found.items() if v}


def volume(db: Session, part: str | None, only: str | None = None, guest: bool = False, leave_out: bool = False) -> dict:
    """`only`: nothing outside of it. `guest`: without the tracking and without
    documents. `leave_out`: nor what was left out of the photo book."""
    child = current_child(db)
    birth, today = child.birth_date, _today(db)
    picks = choices(db)
    hidden = set(picks["hidden"]) if leave_out else set()
    volumes = _volumes(db, only)
    parts = [v["part"] for v in volumes]
    if is_month(part) and not only:  # one month, by itself
        return volume(db, None, only=part, guest=guest, leave_out=leave_out)
    if part and part not in parts:
        raise HTTPException(404, "Nothing here")
    part = part or (parts[-1] if parts else None)
    out = {
        "name": child.name, "birth": birth, "today": today, "volumes": volumes, "part": part, "moments": [], "words": [],
        "dedication": "", "cover": None, "numbers": {}, "born": None,
    }
    if part is None:
        return out
    first, after = part_days(birth, part)
    where = in_part(birth, part)
    if part == parts[-1] and not only:
        where = [*where[:3], or_(Moment.date_precision == "unknown", (Moment.date >= first) & (Moment.date < after))]
    rows = db.execute(
        select(Moment).where(*where, Moment.child_id == child.id).order_by(Moment.date, Moment.time, Moment.id)
    ).scalars().all()
    files = media_store.attached(db, "moment_id", [m.id for m in rows])
    rank = {uid: n for n, uid in enumerate(picks["photos"])}
    for m in rows:
        if m.uid in hidden:
            continue
        everything = files.get(m.id, [])
        mine = [
            f for f in everything
            if f["uid"] not in hidden and (f["thumb_url"] if f["kind"] == "image" else f["kind"] == "video" or not guest)
        ]
        typical = BY_KEY.get(m.catalog_key) or {}
        if not mine and not m.story and (everything or not (m.title or typical)):
            continue
        if any(f["uid"] in rank for f in mine):  # as arranged for the photo book
            mine.sort(key=lambda f: rank.get(f["uid"], len(rank)))
        out["moments"].append(
            {
                "uid": m.uid, "kind": m.kind, "icon": typical.get("icon") or "", "title": m.title or "",
                "en": typical.get("en") or "", "uk": typical.get("uk") or "",
                "story": m.story or "", "place": m.place or "", "date": m.date.isoformat(), "time": m.time,
                "date_precision": m.date_precision, "favorite": m.favorite,
                "files": [
                    {
                        "uid": f["uid"], "kind": f["kind"], "width": f["width"], "height": f["height"], "size": f["size"],
                        "thumb": f["thumb_url"] is not None, "view": f["view_url"] != f["url"],
                        "name": f["filename"] if f["kind"] == "document" else None,
                        "caption": picks["captions"].get(f["uid"], ""),
                    }
                    for f in mine
                ],
            }
        )
    images = [(m, f) for m in out["moments"] for f in m["files"] if f["kind"] == "image"]
    if images:
        wanted = picks["covers"].get(part)
        out["cover"] = next((f for _, f in images if f["uid"] == wanted), None) or max(images, key=lambda x: x[0]["favorite"])[1]
    out["dedication"] = picks["dedications"].get(part, "")
    written = find_setting(db, child_key(db, "periods"))
    for key, x in sorted((written.value if written else {}).items()):
        if not x.get("words"):
            continue
        whole_year = key.startswith("life-")
        day = _anniversary(birth, int(key[5:]) + 1) if whole_year and birth else None if whole_year else _month_after(date.fromisoformat(f"{key}-01"))
        # a month belongs to the volume in which it ends, if that one is not over before it does
        last = min(day - timedelta(days=1), after - timedelta(days=1)) if day else None
        if last is None or (key != part if whole_year or is_month(part) else not first <= date.fromisoformat(f"{key}-15") < after):
            continue
        out["words"].append({"of": key, "words": x["words"], "date": last.isoformat()})
    if part == "life-0":
        out["born"] = {"date": birth, "time": child.birth_time, "weight_g": child.birth_weight_g, "length_cm": child.birth_length_cm}
    if not guest:
        start = max(first, birth) if birth else first
        out["numbers"] = _numbers(db, start, min(after - timedelta(days=1), today))
    return out


@router.get("/ebook")
def ebook(part: str | None = Query(default=None, pattern=PART), db: Session = Depends(get_db)):
    """One volume; default: the newest."""
    return volume(db, part)
