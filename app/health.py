"""
Health records: vaccinations, illnesses with their temperature readings,
medicines with every dose given, doctor's appointments, allergies, the first
foods, and the tooth chart.

All of them are rows of one table (models.HealthRecord). What is specific to a
kind lives in `data` and is checked by the model for that kind below. Doses
belong to a medicine and temperatures to an illness through `parent_uid`; a
medicine may also belong to an illness.

Nothing here suggests a dose: how often a medicine may be given is what the
parents entered from its label or their doctor. The typical ages for
vaccinations come from the country's official calendar (app/vaccine_schedules).
"""
from datetime import date as date_type
from datetime import datetime, time, timedelta, timezone
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api import _get_profile_dict, _profile_timezone, _set_setting
from app import media as media_store
from app.children import child_key, current_child, find_setting
from app.db import get_db
from app.models import Child, HealthRecord, Media, Person, Setting, as_utc, utcnow
from app.vaccine_schedules import SCHEDULES, doses_for
from app.vaccine_schedules.matching import suggest

router = APIRouter(prefix="/api/health")

TEETH_SOURCE = {
    "label": "Cleveland Clinic",
    "url": "https://my.clevelandclinic.org/health/articles/11179-teething-teething-syndrome",
}

# position from the middle -> (comes in, falls out) as (from, to); baby teeth
# in months / years, permanent ones in years
_BABY = {
    "upper": [((8, 12), (6, 7)), ((9, 13), (7, 8)), ((16, 22), (10, 12)), ((13, 19), (9, 11)), ((25, 33), (10, 12))],
    "lower": [((6, 10), (6, 7)), ((10, 16), (7, 8)), ((17, 23), (9, 12)), ((14, 18), (9, 11)), ((23, 31), (10, 12))],
}
_PERMANENT = {
    "upper": [(7, 8), (8, 9), (11, 12), (10, 11), (10, 12), (6, 7), (12, 13), (17, 21)],
    "lower": [(6, 7), (7, 8), (9, 10), (10, 12), (11, 12), (6, 7), (11, 13), (17, 21)],
}


def _teeth() -> dict[int, dict]:
    """Every tooth by its FDI number: first digit the quarter of the mouth
    (1 upper right, 2 upper left, 3 lower left, 4 lower right, as the child
    sees it; 5-8 the same for baby teeth), second the position from the middle."""
    out = {}
    for quarter in range(1, 5):
        jaw = "upper" if quarter <= 2 else "lower"
        side = "right" if quarter in (1, 4) else "left"
        for i, (erupts, sheds) in enumerate(_BABY[jaw], 1):
            code = (quarter + 4) * 10 + i
            out[code] = {
                "code": code, "set": "baby", "jaw": jaw, "side": side, "position": i,
                "from_m": erupts[0], "to_m": erupts[1], "sheds_y": sheds,
            }
        for i, (a, b) in enumerate(_PERMANENT[jaw], 1):
            code = quarter * 10 + i
            out[code] = {
                "code": code, "set": "permanent", "jaw": jaw, "side": side, "position": i,
                "from_m": a * 12, "to_m": b * 12, "sheds_y": None,
            }
    return out


TEETH = _teeth()


# ---------- what each kind stores ----------


class _Data(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, str_max_length=300)


class VaccineData(_Data):
    dose_no: Optional[int] = Field(default=None, ge=1, le=20)
    product: Optional[str] = None
    batch: Optional[str] = None
    place: Optional[str] = None
    planned: bool = False
    schedule_key: Optional[str] = None  # which dose of the official calendar this is
    no_match: Optional[bool] = None  # the parents said it is none of them: don't ask again


class IllnessData(_Data):
    symptoms: list[str] = Field(default=[], max_length=30)
    doctor: Optional[str] = None


class MedicineData(_Data):
    dose: Optional[str] = None
    every_hours: Optional[float] = Field(default=None, gt=0, le=720)
    max_24h: Optional[int] = Field(default=None, ge=1, le=48)
    # push when the next dose may be given. Off unless asked for: `every_hours`
    # is the shortest allowed gap, and medicine "as needed" must not nag
    remind: bool = False


class DoseData(_Data):
    amount: Optional[str] = None


class TemperatureData(_Data):
    celsius: float = Field(ge=30, le=45)


class AppointmentData(_Data):
    time: Optional[str] = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")  # local, "HH:MM"
    place: Optional[str] = None
    doctor: Optional[str] = None
    questions: Optional[str] = Field(default=None, max_length=5000)  # to ask, one per line
    answers: Optional[str] = Field(default=None, max_length=5000)  # what the doctor said
    done: bool = False


class AllergyData(_Data):
    severity: Optional[Literal["mild", "moderate", "severe"]] = None
    reaction: Optional[str] = None
    what_to_do: Optional[str] = Field(default=None, max_length=2000)
    confirmed: bool = False  # by a doctor


class FoodData(_Data):
    allergen: Optional[
        Literal["milk", "egg", "peanut", "nuts", "wheat", "soy", "fish", "shellfish", "sesame"]
    ] = None
    liked: Optional[Literal["yes", "so-so", "no"]] = None
    reaction: Optional[str] = None  # empty = none noticed


class ToothData(_Data):
    code: int
    lost: bool = False


DATA_MODELS: dict[str, type[_Data]] = {
    "vaccine": VaccineData,
    "illness": IllnessData,
    "medicine": MedicineData,
    "dose": DoseData,
    "temperature": TemperatureData,
    "tooth": ToothData,
    "appointment": AppointmentData,
    "allergy": AllergyData,
    "food": FoodData,
}
PARENT_KIND = {"dose": "medicine", "temperature": "illness", "medicine": "illness"}
TIMED = ("dose", "temperature")  # an instant (`at`) instead of a calendar day
NAMED = ("vaccine", "illness", "medicine", "appointment", "allergy", "food")
IN_THE_PAST = ("vaccine", "tooth", "illness", "allergy", "food")  # unless planned

KindName = Literal["vaccine", "illness", "medicine", "dose", "temperature", "tooth", "appointment", "allergy", "food"]


class RecordIn(BaseModel):
    kind: KindName
    name: Optional[str] = Field(default=None, max_length=300)
    date: Optional[date_type] = None
    end_date: Optional[date_type] = None
    at: Optional[datetime] = None
    parent_uid: Optional[str] = Field(default=None, max_length=32)
    # made up by the sender; sending the same one again doesn't add a second record
    uid: Optional[str] = Field(default=None, pattern="^[0-9a-f]{32}$")
    data: dict[str, Any] = {}
    notes: Optional[str] = None
    person_id: Optional[int] = None
    media: list[str] = []  # media uids, in display order
    # a dose that comes too early is refused unless this says "yes, really"
    confirm: bool = False


class RecordPatch(BaseModel):
    """Only the fields that are sent change; `data` is replaced as a whole."""

    name: Optional[str] = Field(default=None, max_length=300)
    date: Optional[date_type] = None
    end_date: Optional[date_type] = None
    at: Optional[datetime] = None
    parent_uid: Optional[str] = Field(default=None, max_length=32)
    data: Optional[dict[str, Any]] = None
    notes: Optional[str] = None
    person_id: Optional[int] = None
    media: Optional[list[str]] = None


def _today(db: Session) -> date_type:
    return utcnow().astimezone(_profile_timezone(_get_profile_dict(db))).date()


def _outs(db: Session, rows: list[HealthRecord]) -> list[dict]:
    names = {p.id: p.name for p in db.execute(select(Person)).scalars()}
    files = media_store.attached(db, "health_id", [r.id for r in rows])
    return [
        {
            "id": r.id,
            "uid": r.uid,
            "kind": r.kind,
            "parent_uid": r.parent_uid,
            "name": r.name,
            "date": r.date,
            "end_date": r.end_date,
            "at": as_utc(r.at),
            "data": r.data or {},
            "notes": r.notes,
            "person_id": r.person_id,
            "person_name": names.get(r.person_id),
            "created_at": as_utc(r.created_at),
            "updated_at": as_utc(r.updated_at),
            "deleted_at": as_utc(r.deleted_at),
            "media": files.get(r.id, []),
        }
        for r in rows
    ]


def _live(db: Session, child_id: int, uid: str | None, kind: str) -> HealthRecord | None:
    return db.execute(
        select(HealthRecord).where(
            HealthRecord.child_id == child_id,
            HealthRecord.uid == uid,
            HealthRecord.kind == kind,
            HealthRecord.deleted_at.is_(None),
        )
    ).scalars().first()


def _check_tooth_free(db: Session, r: HealthRecord) -> None:
    for other in db.execute(
        select(HealthRecord).where(
            HealthRecord.child_id == r.child_id, HealthRecord.kind == "tooth", HealthRecord.deleted_at.is_(None)
        )
    ).scalars():
        if other.id != r.id and (other.data or {}).get("code") == r.data["code"]:
            raise HTTPException(409, "This tooth is already recorded")


def _validate(db: Session, r: HealthRecord) -> None:
    """Checks and tidies a record that is about to be stored."""
    r.name = (r.name or "").strip() or None
    r.notes = (r.notes or "").strip() or None
    try:
        r.data = DATA_MODELS[r.kind](**(r.data or {})).model_dump(exclude_none=True)
    except ValidationError as err:
        first = err.errors()[0]
        where = ".".join(str(x) for x in first["loc"])
        raise HTTPException(400, f"{where}: {first['msg']}") from err
    if r.kind in NAMED and not r.name:
        raise HTTPException(400, "Enter a name")
    wanted = PARENT_KIND.get(r.kind)
    if r.parent_uid and (wanted is None or _live(db, r.child_id, r.parent_uid, wanted) is None):
        raise HTTPException(400, f"parent_uid must be an existing {wanted or 'record'}")
    birth = db.get(Child, r.child_id).birth_date
    if r.kind in TIMED:
        if not r.parent_uid:
            raise HTTPException(400, f"A {r.kind} belongs to a {wanted}")
        r.at = r.at or utcnow()
        if r.at.tzinfo is None:
            raise HTTPException(400, "at needs a timezone")
        if r.at > utcnow() + timedelta(minutes=5):
            raise HTTPException(400, "The time is in the future")
        r.date = r.at.astimezone(_profile_timezone(_get_profile_dict(db))).date()
        r.end_date = None
        if birth and r.date < birth:
            raise HTTPException(400, "The date is before the birth")
        return
    r.at = None
    today = _today(db)
    if r.kind == "tooth":
        if r.data["code"] not in TEETH:
            raise HTTPException(400, "Unknown tooth")
        if r.end_date:
            r.data = {**r.data, "lost": True}
        # without a date: it is there, but nobody remembers since when
    elif r.date is None:
        r.date = today
    if birth and r.date and r.date < birth:
        raise HTTPException(400, "The date is before the birth")
    if r.kind in IN_THE_PAST and not r.data.get("planned") and r.date and r.date > today:
        raise HTTPException(400, "The date is in the future")
    if r.kind in ("tooth", "illness", "allergy") and r.end_date and r.end_date > today:
        raise HTTPException(400, "The date is in the future")
    if r.date and r.end_date and r.end_date < r.date:
        raise HTTPException(400, "The end is before the start")
    if r.kind in ("vaccine", "appointment", "food"):
        r.end_date = None


def _check_dose_timing(db: Session, dose: HealthRecord) -> None:
    """Two parents must not both give the same medicine: looked up here, at the
    moment of saving, as the other phone's screen may be minutes old."""
    med = _live(db, dose.child_id, dose.parent_uid, "medicine")
    data = med.data or {}
    gap = timedelta(hours=data.get("every_hours") or 0.5)
    at = as_utc(dose.at)
    others = [
        (as_utc(o.at), o)
        for o in db.execute(
            select(HealthRecord).where(
                HealthRecord.kind == "dose",
                HealthRecord.parent_uid == dose.parent_uid,
                HealthRecord.deleted_at.is_(None),
            )
        ).scalars()
    ]
    near = [(when, o) for when, o in others if abs(when - at) < gap]
    if near:
        when, other = min(near, key=lambda x: abs(x[0] - at))
        person = db.get(Person, other.person_id) if other.person_id else None
        raise HTTPException(
            409,
            {
                "code": "dose_too_soon",
                "at": when.isoformat(),
                "person": person.name if person else None,
                "every_hours": data.get("every_hours"),
            },
        )
    limit = data.get("max_24h")
    if limit:
        # any 24 hours that include this dose, so back-filled ones count as well
        day = timedelta(hours=24)
        times = sorted([when for when, _ in others if abs(when - at) < day] + [at])
        most = max(sum(1 for x in times if start <= x < start + day) for start in times if start <= at < start + day)
        if most > limit:
            raise HTTPException(409, {"code": "dose_over_limit", "given": most - 1, "max_24h": limit})


def _get(db: Session, record_id: int) -> HealthRecord:
    r = db.get(HealthRecord, record_id)
    if r is None:
        raise HTTPException(404, "Not found")
    return r


@router.get("")
def health(
    deleted: bool = Query(False, description="the recently deleted ones instead"), db: Session = Depends(get_db)
):
    """Everything the Health page shows, newest first."""
    rows = list(
        db.execute(
            select(HealthRecord)
            .where(
                HealthRecord.child_id == current_child(db).id,
                HealthRecord.deleted_at.is_not(None) if deleted else HealthRecord.deleted_at.is_(None),
            )
            .order_by(HealthRecord.date.desc(), HealthRecord.at.desc(), HealthRecord.id.desc())
        ).scalars()
    )
    if deleted:
        return {"records": _outs(db, rows)}
    # the doses of a deleted medicine are kept for its restore, but not shown
    uids = {r.uid for r in rows}
    rows = [r for r in rows if r.kind not in TIMED or r.parent_uid in uids]
    return {
        "today": _today(db),
        "birth_date": _get_profile_dict(db).get("birth_date"),
        "records": _outs(db, rows),
        "schedule": _schedule(db, rows),
        "countries": [{"code": code, "name": s["name"]} for code, s in SCHEDULES.items()],
        "teeth": list(TEETH.values()),
        "teeth_source": TEETH_SOURCE,
    }


# ---------- the country's vaccination calendar ----------

SKIPPED_KEY = "vaccines_skipped"


class CountryIn(BaseModel):
    country: Optional[str] = None


class SkipIn(BaseModel):
    skipped: bool


def _skipped(db: Session) -> list[str]:
    s = find_setting(db, child_key(db, SKIPPED_KEY))
    return list((s.value or {}).get("keys", [])) if s else []


def _schedule(db: Session, rows: list[HealthRecord]) -> dict | None:
    """The calendar's doses for this child: when each is due, which are
    recorded or planned, and which the parents crossed out."""
    child = current_child(db)
    if child.country not in SCHEDULES:
        return None
    calendar = SCHEDULES[child.country]
    # a planned dose counts too: what follows it is calculated from that date
    linked = {}
    for r in sorted((r for r in rows if r.kind == "vaccine"), key=lambda r: bool(r.data.get("planned"))):
        linked.setdefault(r.data.get("schedule_key"), r)
    doses = doses_for(child.country, child.birth_date, {k: r.date for k, r in linked.items() if k})
    skipped = set(_skipped(db))
    for d in doses:
        d["skipped"] = d["key"] in skipped
        d["record_id"] = linked[d["key"]].id if d["key"] in linked else None
    return {
        "country": child.country,
        "name": calendar["name"],
        "year": calendar["year"],
        "source": calendar["source"],
        "doses": doses,
        "suggestions": [{"record_id": i, "key": key} for i, key in _suggestions(rows, doses).items()],
    }


def _suggestions(rows: list[HealthRecord], doses: list[dict]) -> dict[int, str]:
    """Vaccinations not linked to the calendar that look like one of its doses."""
    keys = {d["key"] for d in doses}
    records = []
    for r in rows:
        key = r.data.get("schedule_key")
        if r.kind == "vaccine" and r.date and not r.data.get("no_match") and (not key or key in keys):
            text = f"{r.name} {r.data.get('product') or ''}"
            records.append({"id": r.id, "text": text, "date": r.date, "dose_no": r.data.get("dose_no"), "key": key})
    return suggest(records, [d for d in doses if not d["skipped"]])


class LinksIn(BaseModel):
    links: dict[int, Optional[str]]  # record id -> dose key, null = none of them


@router.post("/schedule/links")
def link_doses(body: LinksIn, db: Session = Depends(get_db)):
    """The answer to the suggestions, for several vaccinations at once."""
    rows = [_get(db, i) for i in body.links]
    doses = {d["key"]: d for d in (_schedule(db, _vaccines(db)) or {"doses": []})["doses"]}
    chosen = [k for k in body.links.values() if k]
    if any(r.kind != "vaccine" for r in rows) or any(k not in doses for k in chosen):
        raise HTTPException(400, "Unknown dose")
    if len(chosen) != len(set(chosen)) or any(doses[k]["record_id"] not in (None, *body.links) for k in chosen):
        raise HTTPException(409, "This dose is already recorded")
    for r in rows:
        key = body.links[r.id]
        data = {**r.data, "schedule_key": key, "no_match": True if key is None else None}
        if key and not data.get("dose_no"):
            data["dose_no"] = doses[key]["dose_no"]
        r.data = data
    db.commit()
    return {"ok": True}


def _vaccines(db: Session) -> list[HealthRecord]:
    return list(
        db.execute(
            select(HealthRecord).where(
                HealthRecord.child_id == current_child(db).id, HealthRecord.kind == "vaccine", HealthRecord.deleted_at.is_(None)
            )
        ).scalars()
    )


@router.put("/schedule")
def set_country(body: CountryIn, db: Session = Depends(get_db)):
    if body.country and body.country not in SCHEDULES:
        raise HTTPException(400, "There is no calendar for this country yet")
    current_child(db).country = body.country or None
    db.commit()
    return {"ok": True}


@router.put("/schedule/{key}")
def skip_dose(key: str, body: SkipIn, db: Session = Depends(get_db)):
    """Cross a dose of the calendar out for this child, or bring it back."""
    if key.split(":")[0] not in SCHEDULES:
        raise HTTPException(404, "Unknown dose")
    keys = [k for k in _skipped(db) if k != key] + ([key] if body.skipped else [])
    _set_setting(db, child_key(db, SKIPPED_KEY), {"keys": keys})
    db.commit()
    return {"ok": True}


# ---------- records ----------


@router.post("/records")
def create_record(body: RecordIn, db: Session = Depends(get_db)):
    if body.uid:
        known = db.execute(select(HealthRecord).where(HealthRecord.uid == body.uid)).scalars().first()
        if known:
            return _outs(db, [known])[0]
    r = HealthRecord(
        child_id=current_child(db).id, **body.model_dump(exclude={"confirm", "media"} | (set() if body.uid else {"uid"}))
    )
    _validate(db, r)
    if r.kind == "tooth":
        _check_tooth_free(db, r)
    if r.kind == "dose" and not body.confirm:
        _check_dose_timing(db, r)
    db.add(r)
    db.flush()
    media_store.sync_attached(db, "health_id", r.id, body.media)
    db.commit()
    return _outs(db, [r])[0]


@router.put("/records/{record_id}")
def update_record(record_id: int, body: RecordPatch, db: Session = Depends(get_db)):
    r = _get(db, record_id)
    for field in body.model_fields_set - {"media"}:
        setattr(r, field, getattr(body, field))
    _validate(db, r)
    if r.kind == "tooth":
        _check_tooth_free(db, r)
    if body.media is not None:
        media_store.sync_attached(db, "health_id", r.id, body.media)
    db.commit()
    return _outs(db, [r])[0]


@router.delete("/records/{record_id}")
def delete_record(record_id: int, db: Session = Depends(get_db)):
    """Restorable until purge_expired removes it."""
    r = _get(db, record_id)
    if r.deleted_at is None:
        r.deleted_at = utcnow()
    db.commit()
    return {"ok": True}


@router.post("/records/{record_id}/restore")
def restore_record(record_id: int, db: Session = Depends(get_db)):
    r = _get(db, record_id)
    if r.kind == "tooth":
        _check_tooth_free(db, r)
    r.deleted_at = None
    db.commit()
    return _outs(db, [r])[0]


# ---------- reminders (sent by app/push.py) ----------


def next_dose_at(med: HealthRecord, given: list[datetime]) -> datetime | None:
    """When the next dose may be given, by the gap and daily limit entered."""
    data = med.data or {}
    if not given or not data.get("every_hours"):
        return None
    given = sorted(given)
    due = given[-1] + timedelta(hours=data["every_hours"])
    limit = data.get("max_24h")
    if limit and len(given) >= limit:
        due = max(due, given[-limit] + timedelta(hours=24))
    return due


SOON = timedelta(hours=2)


def due_reminders(db: Session, tz) -> list[dict]:
    """For the current child: medicines with a reminder; planned vaccinations
    and appointments, announced at 18:00 the day before; and appointments with
    a time once more two hours ahead."""
    rows = list(
        db.execute(
            select(HealthRecord).where(
                HealthRecord.child_id == current_child(db).id,
                HealthRecord.deleted_at.is_(None),
                HealthRecord.kind.in_(("medicine", "dose", "vaccine", "appointment")),
            )
        ).scalars()
    )
    given: dict[str, list[datetime]] = {}
    for r in rows:
        if r.kind == "dose":
            given.setdefault(r.parent_uid, []).append(r.at)
    out = []
    for r in rows:
        if r.kind == "medicine" and r.data.get("remind"):
            due = next_dose_at(r, given.get(r.uid, []))
            if due and not (r.end_date and due.astimezone(tz).date() > r.end_date):
                out.append({"record": r, "due": due, "last": max(given[r.uid])})
        elif r.date and (r.data.get("planned") if r.kind == "vaccine" else r.kind == "appointment" and not r.data.get("done")):
            eve = datetime.combine(r.date - timedelta(days=1), time(18), tzinfo=tz).astimezone(timezone.utc)
            if r.updated_at < eve:  # planned or moved later than that: they know
                out.append({"record": r, "due": eve, "last": None})
            if r.data.get("time"):
                start = datetime.combine(r.date, time.fromisoformat(r.data["time"]), tzinfo=tz).astimezone(timezone.utc)
                if r.updated_at < start - SOON:
                    out.append({"record": r, "due": start - SOON, "last": None, "soon": True})
    return out


def purge_expired(db: Session, cutoff: datetime) -> None:
    """Really delete what was deleted before `cutoff`, with its doses/readings."""

    def remove(r: HealthRecord) -> None:
        for f in db.execute(select(Media).where(Media.health_id == r.id)).scalars():
            media_store.detach(f, cutoff - timedelta(days=1))  # its time was up with the record's
        db.delete(r)

    for r in db.execute(select(HealthRecord).where(HealthRecord.deleted_at < cutoff)).scalars().all():
        for child in db.execute(select(HealthRecord).where(HealthRecord.parent_uid == r.uid)).scalars().all():
            if child.kind in TIMED:
                remove(child)
            else:
                child.parent_uid = None  # a medicine outlives the illness it was for
        remove(r)
    db.commit()
