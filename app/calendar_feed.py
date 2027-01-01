"""
Planned vaccinations, visits and special days (birthdays, first holidays,
traditions) for the phone's own calendar, as iCalendar
(RFC 5545): one at a time, or all of them at a secret address that a calendar
app subscribes to and refreshes by itself.

Calendar apps can't sign in, so the address itself is the credential: a token
like an API key, stored only as a hash and revocable, but good for nothing
except this list. Many people's calendars are kept by Google or Apple;
therefore only what, when and where is in it, not the questions or notes.
"""
from datetime import datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api import _get_profile_dict, _profile_timezone
from app.auth import identify
from app.db import get_db
from app.models import Child, HealthRecord, as_utc, utcnow
from app.traditions import special_days

router = APIRouter()

KEEP_DAYS = 365  # past visits stay in the calendar that long
AHEAD_DAYS = 2 * 366  # special days; the app fetches the later ones in time
DOSE = {"en": "dose", "uk": "доза"}


def _text(value: str) -> str:
    value = value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    return value.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\\n")


def _fold(line: str) -> str:
    """At most 75 bytes per line, never splitting a character."""
    parts, part = [], ""
    for ch in line:
        if len((part + ch).encode()) > 74:
            parts.append(part)
            part = ""
        part += ch
    return "\r\n ".join([*parts, part])


def _utc(at: datetime) -> str:
    return as_utc(at).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _event(r: HealthRecord, child: str | None, tz, lang: str) -> list[str]:
    data = r.data or {}
    title = r.name or ""
    if r.kind == "vaccine" and data.get("dose_no"):
        title += f" · {DOSE.get(lang, DOSE['en'])} {data['dose_no']}"
    title = f"{'💉' if r.kind == 'vaccine' else '🩺'} {f'{child}: ' if child else ''}{title}"
    if data.get("time"):
        start = datetime.combine(r.date, time.fromisoformat(data["time"]), tzinfo=tz)
        when = [f"DTSTART:{_utc(start)}", f"DTEND:{_utc(start + timedelta(hours=1))}"]
        alarm = "-PT2H"
    else:
        when = [f"DTSTART;VALUE=DATE:{r.date:%Y%m%d}", f"DTEND;VALUE=DATE:{r.date + timedelta(days=1):%Y%m%d}", "TRANSP:TRANSPARENT"]
        alarm = "-PT6H"  # 18:00 the day before
    return [
        "BEGIN:VEVENT",
        f"UID:{r.uid}@mychild",
        f"DTSTAMP:{_utc(r.updated_at)}",
        f"LAST-MODIFIED:{_utc(r.updated_at)}",
        *when,
        f"SUMMARY:{_text(title)}",
        *([f"LOCATION:{_text(data['place'])}"] if data.get("place") else []),
        *([f"DESCRIPTION:{_text(data['doctor'])}"] if data.get("doctor") else []),
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        f"DESCRIPTION:{_text(title)}",
        f"TRIGGER:{alarm}",
        "END:VALARM",
        "END:VEVENT",
    ]


def _special(x: dict, lang: str) -> list[str]:
    title = f"{x['icon']} {x['child'] + ': ' if x['child'] else ''}{x['uk' if lang == 'uk' else 'en']}"
    return [
        "BEGIN:VEVENT",
        f"UID:{x['uid']}@mychild",
        f"DTSTAMP:{_utc(x['stamp'])}",
        f"DTSTART;VALUE=DATE:{x['date']:%Y%m%d}",
        f"DTEND;VALUE=DATE:{x['date'] + timedelta(days=1):%Y%m%d}",
        "TRANSP:TRANSPARENT",
        f"SUMMARY:{_text(title)}",
        "END:VEVENT",
    ]


def _calendar(db: Session, records: list[HealthRecord], lang: str, filename: str, special: list[dict] = []) -> Response:
    tz = _profile_timezone(_get_profile_dict(db))
    children = {c.id: c.name for c in db.execute(select(Child)).scalars()}
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//MyChild//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:MyChild",
        "REFRESH-INTERVAL;VALUE=DURATION:PT6H",
        "X-PUBLISHED-TTL:PT6H",
    ]
    for r in records:
        lines += _event(r, children.get(r.child_id), tz, lang)
    for x in special:
        lines += _special(x, lang)
    lines.append("END:VCALENDAR")
    return Response(
        "".join(f"{_fold(line)}\r\n" for line in lines).encode(),
        media_type="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": f'inline; filename="{filename}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


def _belongs(r: HealthRecord) -> bool:
    return bool(r.date) and (r.kind == "appointment" or (r.kind == "vaccine" and bool((r.data or {}).get("planned"))))


@router.get("/api/calendar/{record_id}.ics")
def one(record_id: int, lang: str = "en", db: Session = Depends(get_db)):
    r = db.get(HealthRecord, record_id)
    if r is None or r.deleted_at is not None or not _belongs(r):
        raise HTTPException(404, "Not found")
    return _calendar(db, [r], lang, "mychild.ics")


@router.get("/calendar/{token}.ics")
def feed(token: str, lang: str = "en", only: str | None = None, db: Session = Depends(get_db)):
    """Public as far as AuthMiddleware is concerned: the token is checked here.
    `only=health` leaves out the special days."""
    if identify(token, "calendar") is None:
        raise HTTPException(404, "Not found")
    today = utcnow().date()
    since = today - timedelta(days=KEEP_DAYS)
    special = [] if only == "health" else special_days(db, since, today + timedelta(days=AHEAD_DAYS))
    rows = db.execute(
        select(HealthRecord)
        .where(
            HealthRecord.kind.in_(("appointment", "vaccine")),
            HealthRecord.deleted_at.is_(None),
            HealthRecord.date >= since,
        )
        .order_by(HealthRecord.date, HealthRecord.id)
    ).scalars()
    return _calendar(db, [r for r in rows if _belongs(r)], lang, "mychild.ics", special)
