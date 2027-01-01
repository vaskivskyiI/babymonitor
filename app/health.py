"""
Health records: vaccinations, illnesses with their temperature readings,
medicines with every dose given, and the tooth chart.

All of them are rows of one table (models.HealthRecord). What is specific to a
kind lives in `data` and is checked by the model for that kind below. Doses
belong to a medicine and temperatures to an illness through `parent_uid`; a
medicine may also belong to an illness.

Nothing here suggests a dose or a vaccination date: how often a medicine may
be given is what the parents entered from its label or their doctor.
"""
from datetime import date as date_type
from datetime import datetime, timedelta, timezone
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api import _get_profile_dict, _profile_timezone
from app.db import get_db
from app.models import HealthRecord, Person, as_utc, utcnow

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


class IllnessData(_Data):
    symptoms: list[str] = Field(default=[], max_length=30)
    doctor: Optional[str] = None


class MedicineData(_Data):
    dose: Optional[str] = None
    every_hours: Optional[float] = Field(default=None, gt=0, le=720)
    max_24h: Optional[int] = Field(default=None, ge=1, le=48)


class DoseData(_Data):
    amount: Optional[str] = None


class TemperatureData(_Data):
    celsius: float = Field(ge=30, le=45)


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
}
PARENT_KIND = {"dose": "medicine", "temperature": "illness", "medicine": "illness"}
TIMED = ("dose", "temperature")  # an instant (`at`) instead of a calendar day
NAMED = ("vaccine", "illness", "medicine")

KindName = Literal["vaccine", "illness", "medicine", "dose", "temperature", "tooth"]


class RecordIn(BaseModel):
    kind: KindName
    name: Optional[str] = Field(default=None, max_length=300)
    date: Optional[date_type] = None
    end_date: Optional[date_type] = None
    at: Optional[datetime] = None
    parent_uid: Optional[str] = Field(default=None, max_length=32)
    data: dict[str, Any] = {}
    notes: Optional[str] = None
    person_id: Optional[int] = None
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


def _today(db: Session) -> date_type:
    return utcnow().astimezone(_profile_timezone(_get_profile_dict(db))).date()


def _outs(db: Session, rows: list[HealthRecord]) -> list[dict]:
    names = {p.id: p.name for p in db.execute(select(Person)).scalars()}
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
        }
        for r in rows
    ]


def _live(db: Session, uid: str | None, kind: str) -> HealthRecord | None:
    return db.execute(
        select(HealthRecord).where(
            HealthRecord.uid == uid, HealthRecord.kind == kind, HealthRecord.deleted_at.is_(None)
        )
    ).scalars().first()


def _check_tooth_free(db: Session, r: HealthRecord) -> None:
    for other in db.execute(
        select(HealthRecord).where(HealthRecord.kind == "tooth", HealthRecord.deleted_at.is_(None))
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
    if r.parent_uid and (wanted is None or _live(db, r.parent_uid, wanted) is None):
        raise HTTPException(400, f"parent_uid must be an existing {wanted or 'record'}")
    if r.kind in TIMED:
        if not r.parent_uid:
            raise HTTPException(400, f"A {r.kind} belongs to a {wanted}")
        r.at = r.at or utcnow()
        if r.at.tzinfo is None:
            raise HTTPException(400, "at needs a timezone")
        r.at = r.at.astimezone(timezone.utc)  # SQLite keeps the digits but not the offset
        if r.at > utcnow() + timedelta(minutes=5):
            raise HTTPException(400, "The time is in the future")
        r.date = r.at.astimezone(_profile_timezone(_get_profile_dict(db))).date()
        r.end_date = None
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
    if r.kind in ("vaccine", "tooth", "illness") and not r.data.get("planned") and r.date and r.date > today:
        raise HTTPException(400, "The date is in the future")
    if r.kind in ("tooth", "illness") and r.end_date and r.end_date > today:
        raise HTTPException(400, "The date is in the future")
    if r.date and r.end_date and r.end_date < r.date:
        raise HTTPException(400, "The end is before the start")
    if r.kind == "vaccine":
        r.end_date = None


def _check_dose_timing(db: Session, dose: HealthRecord) -> None:
    """Two parents must not both give the same medicine: looked up here, at the
    moment of saving, as the other phone's screen may be minutes old."""
    med = _live(db, dose.parent_uid, "medicine")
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
            .where(HealthRecord.deleted_at.is_not(None) if deleted else HealthRecord.deleted_at.is_(None))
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
        "teeth": list(TEETH.values()),
        "teeth_source": TEETH_SOURCE,
    }


@router.post("/records")
def create_record(body: RecordIn, db: Session = Depends(get_db)):
    r = HealthRecord(**body.model_dump(exclude={"confirm"}))
    _validate(db, r)
    if r.kind == "tooth":
        _check_tooth_free(db, r)
    if r.kind == "dose" and not body.confirm:
        _check_dose_timing(db, r)
    db.add(r)
    db.commit()
    return _outs(db, [r])[0]


@router.put("/records/{record_id}")
def update_record(record_id: int, body: RecordPatch, db: Session = Depends(get_db)):
    r = _get(db, record_id)
    for field in body.model_fields_set:
        setattr(r, field, getattr(body, field))
    r.at = as_utc(r.at) if r.at and "at" not in body.model_fields_set else r.at
    _validate(db, r)
    if r.kind == "tooth":
        _check_tooth_free(db, r)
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


def purge_expired(db: Session, cutoff: datetime) -> None:
    """Really delete what was deleted before `cutoff`, with its doses/readings."""
    for r in db.execute(select(HealthRecord).where(HealthRecord.deleted_at < cutoff)).scalars().all():
        for child in db.execute(select(HealthRecord).where(HealthRecord.parent_uid == r.uid)).scalars().all():
            if child.kind in TIMED:
                db.delete(child)
            else:
                child.parent_uid = None  # a medicine outlives the illness it was for
        db.delete(r)
    db.commit()
