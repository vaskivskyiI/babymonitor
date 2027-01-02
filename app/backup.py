"""
Full backup (one zip: the database plus every photo and video) and import.

Import *merges* - it only ever adds. It takes either a backup zip or the
`babymonitor.db` file of any earlier Baby Monitor version, so a fresh MyChild
install can take over an old server's data. Importing the same file twice
changes nothing the second time. The current database is copied aside first.
"""
import json
import logging
import os
import re
import shutil
import sqlite3
import tempfile
import zipfile
from collections import Counter
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app import products
from app.api import PROFILE_KEY, _custom_chore_type, _get_chore_type, _set_setting, merged_kinds
from app.chore_types.base import REGISTRY
from app.children import all_children
from app.db import DB_PATH, MEDIA_DIR, get_db, migrate_to_children, snapshot_db
from app.health import DATA_MODELS
from app.merge_kinds import move_event
from app.media import TYPES, UID_RE, original_path, require_filename, stream_to_file, thumb_path, view_path
from app.models import (
    Child,
    ChoreTypeMeta,
    CustomChoreType,
    Event,
    HealthRecord,
    Media,
    Moment,
    Person,
    QuickActionDef,
    Setting,
    Tradition,
    as_utc,
    utcnow,
)

log = logging.getLogger("babymonitor.backup")
router = APIRouter(prefix="/api")

DB_NAME = "mychild.db"
MAX_IMPORT_BYTES = 500 * 1024**3
CHUNK = 1024 * 1024
MEDIA_NAME_RE = re.compile(r"^media/([0-9a-f]{32})\.(?:(thumb|view)\.jpg|([a-z0-9]{2,4}))$")
# belongs to the server it was made on, not to the child's data
SKIP_SETTINGS = ("vapid", "push_ack:", "push_notified:", "immich_", "nightly_", "share_")


class _Sink:
    """Write-only target for ZipFile: collects what was written so the
    generator can send it on, instead of building a second copy of the whole
    photo library on disk."""

    def __init__(self):
        self.parts: list[bytes] = []

    def write(self, data) -> int:
        self.parts.append(bytes(data))
        return len(data)

    def flush(self) -> None:
        pass

    def drain(self) -> bytes:
        out, self.parts = b"".join(self.parts), []
        return out


def _zip_stream(db_copy: str):
    try:
        sink = _Sink()
        with zipfile.ZipFile(sink, "w", zipfile.ZIP_STORED, allowZip64=True) as zf:
            files = [(db_copy, DB_NAME)]
            files += [
                (os.path.join(MEDIA_DIR, name), f"media/{name}")
                for name in sorted(os.listdir(MEDIA_DIR))
                if MEDIA_NAME_RE.match(f"media/{name}")
            ]
            for path, arcname in files:
                try:
                    src = open(path, "rb")
                except FileNotFoundError:  # deleted since the listing
                    continue
                with src, zf.open(zipfile.ZipInfo.from_file(path, arcname), "w", force_zip64=True) as dst:
                    while chunk := src.read(CHUNK):
                        dst.write(chunk)
                        yield sink.drain()
                yield sink.drain()
        yield sink.drain()
    finally:
        os.remove(db_copy)


def _strip_credentials(path: str) -> None:
    """A backup gets copied around: leave out logins, API keys and the push
    keys. They belong to this server - import ignores them anyway."""
    conn = sqlite3.connect(path)
    try:
        for table in ("auth_tokens", "accounts", "push_subscriptions"):
            conn.execute(f"DELETE FROM {table}")
        for key in SKIP_SETTINGS:
            conn.execute("DELETE FROM settings WHERE substr(key, 1, ?) = ?", (len(key), key))
        conn.commit()
        conn.execute("VACUUM")  # really gone, not just marked as free space
    finally:
        conn.close()


@router.get("/backup")
def backup(logins: bool = False):
    """`logins`: with accounts, devices and keys, to move a whole server."""
    fd, tmp = tempfile.mkstemp(suffix=".backup", dir=os.path.dirname(os.path.abspath(DB_PATH)))
    os.close(fd)
    snapshot_db(tmp)
    if not logins:
        _strip_credentials(tmp)
    name = f"mychild-{datetime.now():%Y-%m-%d}{'-with-logins' if logins else ''}.zip"
    return StreamingResponse(
        _zip_stream(tmp),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"},
    )


@router.get("/data-summary")
def data_summary(db: Session = Depends(get_db)):
    """What is stored here, for Settings -> Your data."""
    count = lambda stmt: db.execute(stmt).scalar() or 0  # noqa: E731
    return {
        "children": count(select(func.count(Child.id))),
        "events": count(select(func.count(Event.id))),
        "first_event": as_utc(db.execute(select(func.min(Event.timestamp))).scalar()),
        "last_event": as_utc(db.execute(select(func.max(Event.timestamp))).scalar()),
        "moments": count(select(func.count(Moment.id)).where(Moment.deleted_at.is_(None))),
        "health": count(select(func.count(HealthRecord.id)).where(HealthRecord.deleted_at.is_(None))),
        "deleted_moments": count(select(func.count(Moment.id)).where(Moment.deleted_at.is_not(None))),
        "files": count(select(func.count(Media.id)).where(or_(Media.moment_id.is_not(None), Media.health_id.is_not(None)))),
        "file_bytes": count(select(func.sum(Media.size)).where(Media.immich_id.is_(None))),
        "immich_files": count(select(func.count(Media.id)).where(Media.immich_id.is_not(None))),
        "free_bytes": shutil.disk_usage(MEDIA_DIR).free,
    }


# ---------- import ----------


def _rows(conn: sqlite3.Connection, table: str) -> list[dict]:
    """All rows of a table, or nothing if that (older) database lacks it."""
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
        return []
    return [dict(r) for r in conn.execute(f"SELECT * FROM {table}")]  # table names are ours, never input


def _dt(raw) -> datetime | None:
    return as_utc(datetime.fromisoformat(raw)) if raw else None


def _json(raw, default):
    return json.loads(raw) if raw else default


def _event_key(child_id: int | None, chore_type: str, ts: datetime, data: dict, notes: str | None) -> tuple:
    return child_id, chore_type, as_utc(ts), json.dumps(data, sort_keys=True), notes or ""


CHILD_FIELDS = ("name", "birth_date", "birth_time", "birth_weight_g", "birth_length_cm", "sex", "country")


def _merge_children(src, db: Session, added: Counter) -> dict[int, int]:
    """Imported child id -> the child here: the same one (by uid), else one
    whose name and birth date don't contradict, else a new one."""

    def same(mine, theirs) -> bool:
        return not mine or not theirs or str(mine).strip().lower() == str(theirs).strip().lower()

    out: dict[int, int] = {}
    rows = _rows(src, "children")
    by_uid = {c.uid: c for c in all_children(db)}
    free = [c for uid, c in by_uid.items() if uid not in {r["uid"] for r in rows}]
    for r in sorted(rows, key=lambda r: r["sort_order"] or 0):
        child = by_uid.get(r["uid"])
        if child is None:
            child = next(
                (c for c in free if same(c.name, r["name"]) and same(c.birth_date, r["birth_date"])), None
            )
            if child:
                free.remove(child)
                child.uid = r["uid"]  # recognized right away next time
            else:
                child = Child(uid=r["uid"], sort_order=len(by_uid) + len(out))
                db.add(child)
                added["children"] += 1
        for field in CHILD_FIELDS:
            if getattr(child, field) in (None, "") and r.get(field) not in (None, ""):
                setattr(child, field, date.fromisoformat(r[field]) if field == "birth_date" else r[field])
        db.flush()
        out[r["id"]] = child.id
    return out


def _merge(src: sqlite3.Connection, zf: zipfile.ZipFile | None, db: Session, new_files: list[str]) -> dict:
    added = Counter()
    # Untouched install: its settings are only the seeded defaults, so the
    # imported ones win. Otherwise existing choices are kept and gaps filled.
    fresh = not db.execute(select(Event.id).limit(1)).first() and not db.execute(select(Moment.id).limit(1)).first()

    child_map = _merge_children(src, db, added)
    people = {p.name.strip().lower(): p.id for p in db.execute(select(Person)).scalars()}
    person_map: dict[int, int] = {}
    for r in _rows(src, "people"):
        name = r["name"].strip()
        if name.lower() not in people:
            row = Person(name=name, color=r.get("color"), sort_order=r.get("sort_order") or 0)
            db.add(row)
            db.flush()
            people[name.lower()] = row.id
            added["people"] += 1
        person_map[r["id"]] = people[name.lower()]

    custom = {r["key"]: r for r in _rows(src, "custom_chore_types")}
    gone = merged_kinds(db)  # merged into another kind here, since that backup
    for key, r in custom.items():
        if key not in gone and db.get(CustomChoreType, key) is None and (key not in REGISTRY or REGISTRY[key].optional):
            db.add(
                CustomChoreType(
                    key=key,
                    label=r["label"],
                    icon=r["icon"],
                    fields_json=_json(r["fields_json"], []),
                    interval_minutes=r.get("interval_minutes"),
                    has_start_end=bool(r.get("has_start_end")),
                )
            )
            added["custom_types"] += 1
    db.flush()

    for r in _rows(src, "chore_type_meta"):
        row = db.get(ChoreTypeMeta, r["key"])
        if row is not None and not fresh:
            continue
        if row is None:
            row = ChoreTypeMeta(key=r["key"])
            db.add(row)
        row.sort_order = r["sort_order"]
        row.enabled = bool(r["enabled"])
        row.label_override = r.get("label_override")
        row.icon_override = r.get("icon_override")

    quick = _rows(src, "quick_action_defs")
    have_quick = {q.chore_type_key for q in db.execute(select(QuickActionDef)).scalars()}
    if fresh and quick:
        for q in db.execute(select(QuickActionDef)).scalars().all():
            db.delete(q)
        have_quick = set()
    for r in quick:
        if r["chore_type_key"] not in have_quick:
            db.add(QuickActionDef(**{k: v for k, v in r.items() if k != "id" and hasattr(QuickActionDef, k)}))

    event_ids: dict[int, int] = {}
    existing = {
        _event_key(e.child_id, e.chore_type, e.timestamp, e.data, e.notes): e.id for e in db.execute(select(Event)).scalars()
    }
    known_types = set(REGISTRY) | {k for (k,) in db.execute(select(CustomChoreType.key))}
    followed = []  # with a product: what it contains counts for other kinds too
    for r in _rows(src, "events"):
        if "from_event" in _json(r["data"], {}):
            continue  # made again from the entry it belongs to
        kind = gone.get(r["chore_type"], r["chore_type"]) if r["chore_type"] in custom else r["chore_type"]
        if kind not in known_types:
            added["skipped_events"] += 1
            continue
        ts, data = _dt(r["timestamp"]), _json(r["data"], {})
        child_id = child_map.get(r["child_id"])
        if r["chore_type"] in custom and r["chore_type"] in gone:
            moved = Event(chore_type=r["chore_type"], timestamp=ts, data=data, notes=r.get("notes"))
            c = custom[r["chore_type"]]
            own = CustomChoreType(
                key=c["key"], label=c["label"], icon=c["icon"], fields_json=_json(c["fields_json"], []),
                interval_minutes=c.get("interval_minutes"), has_start_end=bool(c.get("has_start_end")),
            )
            move_event(moved, _custom_chore_type(own), _get_chore_type(kind, db))
            data, r = moved.data, {**r, "notes": moved.notes}
        key = _event_key(child_id, kind, ts, data, r.get("notes"))
        if key not in existing:
            row = Event(
                child_id=child_id,
                chore_type=kind,
                timestamp=ts,
                created_at=_dt(r.get("created_at")) or ts,
                updated_at=_dt(r.get("updated_at")) or ts,
                data=data,
                notes=r.get("notes"),
                person_id=person_map.get(r.get("person_id")),
            )
            db.add(row)
            db.flush()
            existing[key] = row.id
            added["events"] += 1
            if data.get("product"):
                followed.append(row)
        event_ids[r["id"]] = existing[key]

    for r in _rows(src, "settings"):
        key, value = r["key"], _json(r["value"], {})
        if key.startswith(SKIP_SETTINGS) or key.rsplit(":", 1)[-1] in gone and key.rsplit(":", 1)[-1] in custom:
            continue
        if key.startswith("products:"):
            products.merge_products(db, key, value)
            continue
        name = key
        if key.startswith("child:"):
            _, child_id, name = key.split(":", 2)
            if not child_id.isdigit() or int(child_id) not in child_map:
                continue
            key = f"child:{child_map[int(child_id)]}:{name}"
        mine = db.get(Setting, key)
        if key == PROFILE_KEY and mine is not None and mine.value:
            filled = {k: v for k, v in value.items() if v not in (None, "")}
            _set_setting(db, key, {**filled, **{k: v for k, v in mine.value.items() if v not in (None, "")}})
            continue
        if mine is not None and not fresh:
            continue
        if name == "photo":  # the child's picture, a file of its own
            uid = str(value.get("uid"))
            if zf is None or not UID_RE.match(uid) or not _extract(zf, f"media/{uid}.thumb.jpg", thumb_path(uid), new_files):
                continue
        if name.startswith("next_due_override:") and isinstance(value, dict):
            value = {**value, "event_id": event_ids.get(value.get("event_id"))}
        _set_setting(db, key, value)

    db.flush()
    for event in followed:
        products.follow(db, event)

    have = {x.uid for x in db.execute(select(Tradition)).scalars()}
    for r in _rows(src, "traditions"):
        if r["uid"] in have or (r["child_id"] is not None and r["child_id"] not in child_map):
            continue
        db.add(
            Tradition(
                **{k: r[k] for k in ("uid", "name", "icon", "day")},
                photo_idea=r.get("photo_idea"),
                child_id=child_map.get(r["child_id"]),
                created_at=_dt(r["created_at"]),
                updated_at=_dt(r["updated_at"]),
            )
        )
        added["traditions"] += 1

    health_map = _merge_health(src, db, child_map, person_map, added)
    moment_map = _merge_moments(src, db, child_map, person_map, added)
    _merge_media(src, zf, db, {"moment_id": moment_map, "health_id": health_map}, added, new_files)
    return dict(added)


def _merge_health(src, db: Session, child_map: dict, person_map: dict, added: Counter) -> dict[int, int]:
    mine = list(db.execute(select(HealthRecord)).scalars())
    have = {h.uid for h in mine}
    out: dict[int, int] = {}
    teeth = {(h.child_id, h.data.get("code")) for h in mine if h.kind == "tooth" and h.deleted_at is None}
    for r in _rows(src, "health_records"):
        if r["uid"] in have or r["kind"] not in DATA_MODELS:
            continue
        data = _json(r["data"], {})
        child_id = child_map.get(r["child_id"])
        if r["kind"] == "tooth" and not r["deleted_at"]:
            if (child_id, data.get("code")) in teeth:
                continue  # recorded independently on both sides
            teeth.add((child_id, data.get("code")))
        row = HealthRecord(
            **{k: r[k] for k in ("uid", "kind", "parent_uid", "name", "notes")},
            child_id=child_id,
            data=data,
            date=date.fromisoformat(r["date"]) if r["date"] else None,
            end_date=date.fromisoformat(r["end_date"]) if r["end_date"] else None,
            at=_dt(r["at"]),
            person_id=person_map.get(r["person_id"]),
            created_at=_dt(r["created_at"]),
            updated_at=_dt(r["updated_at"]),
            deleted_at=_dt(r["deleted_at"]),
        )
        db.add(row)
        db.flush()
        out[r["id"]] = row.id
        added["health"] += not r["deleted_at"]
    return out


def _extract(zf: zipfile.ZipFile, name: str, dest: str, new_files: list[str]) -> bool:
    try:
        source = zf.open(name)
    except KeyError:
        return False
    if os.path.exists(dest):
        return True
    new_files.append(dest)
    with source, open(dest, "wb") as out:
        shutil.copyfileobj(source, out, CHUNK)
    return True


def _merge_moments(src, db: Session, child_map: dict, person_map: dict, added: Counter) -> dict[int, int]:
    mine = {m.uid: m.id for m in db.execute(select(Moment)).scalars()}
    taken = {
        (child, key)
        for child, key in db.execute(select(Moment.child_id, Moment.catalog_key).where(Moment.deleted_at.is_(None)))
        if key is not None
    }
    moment_map: dict[int, int] = {}
    for r in _rows(src, "moments"):
        if r["uid"] in mine:
            continue  # already here, possibly edited since: this copy stays as it is
        key = r["catalog_key"]
        child_id = child_map.get(r["child_id"])
        if (child_id, key) in taken and not r["deleted_at"]:
            added["skipped_milestones"] += 1  # recorded independently on both sides
            continue
        row = Moment(
            child_id=child_id,
            uid=r["uid"],
            kind=r["kind"],
            catalog_key=key,
            category=r["category"],
            occasion=r.get("occasion"),
            title=r["title"],
            story=r["story"],
            place=r["place"],
            date=date.fromisoformat(r["date"]),
            time=r["time"],
            date_precision=r["date_precision"],
            favorite=bool(r["favorite"]),
            person_id=person_map.get(r["person_id"]),
            created_at=_dt(r["created_at"]),
            updated_at=_dt(r["updated_at"]),
            deleted_at=_dt(r["deleted_at"]),
        )
        db.add(row)
        db.flush()
        moment_map[r["id"]] = row.id
        added["moments"] += not r["deleted_at"]
    return moment_map


def _merge_media(
    src, zf, db: Session, owners: dict[str, dict[int, int]], added: Counter, new_files: list[str]
) -> None:
    """The files of everything that was just added."""
    have = {uid for (uid,) in db.execute(select(Media.uid))}
    for r in _rows(src, "media"):
        owner = {k: ids[r[k]] for k, ids in owners.items() if r.get(k) in ids}
        if not owner or r["uid"] in have:
            continue
        # names come from an uploaded file: only our own exact pattern reaches the disk
        if not UID_RE.match(r["uid"]) or r["ext"] not in TYPES:
            continue
        kind, mime = TYPES[r["ext"]]
        row = Media(
            **{k: r[k] for k in ("uid", "ext", "filename", "size", "width", "height", "taken_at", "sort_order")},
            kind=kind,
            mime=mime,
            **owner,
            immich_id=r.get("immich_id"),  # whose key opens it is settled by trying
            created_at=_dt(r["created_at"]),
            detached_at=None,
        )
        base = f"media/{r['uid']}"
        if not row.immich_id and (zf is None or not _extract(zf, f"{base}.{r['ext']}", original_path(row), new_files)):
            added["missing_files"] += 1  # a bare .db has no photos in it
            continue
        if zf is None:  # linked to Immich, without its previews
            added["missing_files"] += 1
            continue
        row.has_thumb = _extract(zf, f"{base}.thumb.jpg", thumb_path(row.uid), new_files)
        row.has_view = _extract(zf, f"{base}.view.jpg", view_path(row.uid), new_files)
        db.add(row)
        added["files"] += 1


def open_upload(path: str, workdir: str) -> tuple[zipfile.ZipFile | None, str]:
    """The zip, if it is one, and the path of the database that was in it."""
    zf = None
    try:
        if zipfile.is_zipfile(path):
            zf = zipfile.ZipFile(path)
            name = next((n for n in (DB_NAME, "babymonitor.db") if n in zf.namelist()), None)
            if name is None:
                raise HTTPException(400, "This zip is not a MyChild backup")
            db_file = os.path.join(workdir, "import.db")
            with zf.open(name) as source, open(db_file, "wb") as out:
                shutil.copyfileobj(source, out, CHUNK)
        else:
            db_file = path
        with open(db_file, "rb") as f:
            if f.read(16) != b"SQLite format 3\x00":
                raise HTTPException(400, "Choose a MyChild backup (.zip) or a babymonitor.db file")
        conn = sqlite3.connect(db_file)
        try:
            conn.execute("PRAGMA trusted_schema = OFF")
            if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='events'").fetchone():
                raise HTTPException(400, "This database does not come from Baby Monitor or MyChild")
        finally:
            conn.close()
        return zf, db_file
    except BaseException:
        if zf:
            zf.close()
        raise


def _run_import(path: str, workdir: str, db: Session) -> dict:
    zf = None
    conn = None
    new_files: list[str] = []
    try:
        zf, db_file = open_upload(path, workdir)
        migrate_to_children(db_file)  # our own copy of the upload; old versions knew one child
        conn = sqlite3.connect(db_file)
        conn.execute("PRAGMA trusted_schema = OFF")
        conn.row_factory = sqlite3.Row
        snapshot_db(f"{DB_PATH}.pre-import-{utcnow():%Y%m%d-%H%M%S}.bak")
        result = _merge(conn, zf, db, new_files)
        db.commit()
        return result
    except Exception as err:
        # all or nothing: no half-imported data, no stray files
        db.rollback()
        for f in new_files:
            if os.path.exists(f):
                os.remove(f)
        if isinstance(err, HTTPException):
            raise
        log.exception("import failed")
        if isinstance(err, (sqlite3.DatabaseError, zipfile.BadZipFile, KeyError, ValueError)):
            raise HTTPException(400, f"The file could not be read: {err}") from err
        raise
    finally:
        if conn is not None:
            conn.close()
        if zf is not None:
            zf.close()


@router.post("/import")
async def import_data(request: Request, db: Session = Depends(get_db)):
    """Body: the raw .zip or .db file (X-Filename header required, see media.py)."""
    require_filename(request)
    workdir = tempfile.mkdtemp(prefix="import-", dir=os.path.dirname(os.path.abspath(DB_PATH)))
    try:
        path = os.path.join(workdir, "upload")
        await stream_to_file(request, path, MAX_IMPORT_BYTES)
        return await run_in_threadpool(_run_import, path, workdir, db)
    finally:
        await run_in_threadpool(shutil.rmtree, workdir, True)
