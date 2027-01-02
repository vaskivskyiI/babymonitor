"""
Backups the server makes by itself, once a night.

In BACKUP_DIR (by default `backups` beside the media folder): one copy of the
database per day, `mychild-2027-01-02.db`, and one `media/` folder they all
share. A photo never changes, so a night only adds the new ones; a file goes
when no kept copy of the database knows it any more. On the same disk files are
hard-linked and take up no space - which helps against mistakes, but not when
the disk breaks. For that BACKUP_DIR has to be on another one.

As in a downloaded backup, logins and keys are left out.
"""
import asyncio
import filecmp
import json
import logging
import os
import re
import shutil
import sqlite3
import tempfile
import threading
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app import push, restore
from app.api import _get_profile_dict, _profile_timezone, _set_setting
from app.backup import _strip_credentials
from app.db import DB_PATH, MEDIA_DIR, SessionLocal, snapshot_db
from app.models import Setting, new_uid, utcnow

log = logging.getLogger("babymonitor.nightly")
router = APIRouter(prefix="/api/nightly")

BACKUP_DIR = os.environ.get("BACKUP_DIR") or os.path.join(os.path.dirname(os.path.abspath(MEDIA_DIR)), "backups")
POOL = os.path.join(BACKUP_DIR, "media")
NAME_RE = re.compile(r"^mychild-(\d{4}-\d{2}-\d{2})\.db$")
CONFIG, STATUS = "nightly_config", "nightly_status"
DEFAULTS = {"enabled": True, "keep": 7, "hour": 3}
CHECK_EVERY_SECONDS = 300
RETRY_AFTER = timedelta(hours=1)
TOO_OLD = timedelta(days=2)
_running = threading.Event()


class NightlyIn(BaseModel):
    enabled: bool
    keep: int = Field(ge=1, le=60)
    hour: int = Field(ge=0, le=23)


def _read(key: str) -> dict:
    with SessionLocal() as db:
        row = db.get(Setting, key)
        return dict(row.value or {}) if row else {}


def _write(key: str, value: dict) -> None:
    with SessionLocal() as db:
        _set_setting(db, key, value)
        db.commit()


def config() -> dict:
    return {**DEFAULTS, **_read(CONFIG)}


def _local(at: datetime) -> datetime:
    with SessionLocal() as db:
        return at.astimezone(_profile_timezone(_get_profile_dict(db)))


def _same_disk() -> bool:
    try:
        return os.stat(BACKUP_DIR if os.path.isdir(BACKUP_DIR) else os.path.dirname(BACKUP_DIR)).st_dev == os.stat(MEDIA_DIR).st_dev
    except OSError:
        return False


def _dates() -> list[str]:
    """Names of the copies, newest first."""
    return sorted((n for n in os.listdir(BACKUP_DIR) if NAME_RE.match(n)), reverse=True) if os.path.isdir(BACKUP_DIR) else []


def _open_copy(name: str) -> sqlite3.Connection:
    # immutable: no lock files on what may be a network share
    path = os.path.abspath(os.path.join(BACKUP_DIR, name)).replace("\\", "/").replace("?", "%3f").replace("#", "%23")
    return sqlite3.connect(f"file:{'' if path.startswith('/') else '/'}{path}?immutable=1", uri=True)


def _prune(keep: int) -> None:
    for name in _dates()[keep:]:
        os.remove(os.path.join(BACKUP_DIR, name))
        info = os.path.join(BACKUP_DIR, name[:-3] + ".json")
        if os.path.exists(info):
            os.remove(info)
    known: set[str] = set()
    for name in _dates():  # one that can't be read stops this: nothing is removed on a guess
        conn = _open_copy(name)
        try:
            known |= restore._uids(conn)[0]
        finally:
            conn.close()
    for name in restore._media_names(POOL):
        if name.split(".")[0] not in known:
            os.remove(os.path.join(POOL, name))


def _make(keep: int) -> dict:
    if os.environ.get("BACKUP_DIR") and not os.path.isdir(BACKUP_DIR):
        raise OSError("The backup folder is not there. Is its disk connected?")
    os.makedirs(POOL, exist_ok=True)
    fd, tmp = tempfile.mkstemp(suffix=".nightly", dir=os.path.dirname(os.path.abspath(DB_PATH)))
    os.close(fd)
    try:
        snapshot_db(tmp)
        _strip_credentials(tmp)
        have = set(restore._media_names(POOL))
        new = [n for n in restore._media_names(MEDIA_DIR) if n not in have]
        if not _same_disk():
            need = sum(os.path.getsize(os.path.join(MEDIA_DIR, n)) for n in new) + os.path.getsize(tmp)
            if need + restore.SPARE_BYTES > shutil.disk_usage(BACKUP_DIR).free:
                raise OSError("Not enough free space for the backup")
        for name in new:
            try:
                restore._link(os.path.join(MEDIA_DIR, name), os.path.join(POOL, name))
            except FileNotFoundError:  # deleted since the listing
                continue
        conn = sqlite3.connect(tmp)
        try:
            if conn.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise OSError("The database is damaged")
            contents = restore._contents(conn, POOL)
            # the folder holds the files of all the copies
            contents["files"] = len([n for n in restore._uids(conn)[1] if n.count(".") == 1]) - contents["missing_files"]
        finally:
            conn.close()
        day = f"mychild-{_local(utcnow()):%Y-%m-%d}"
        dest = os.path.join(BACKUP_DIR, day + ".db")
        shutil.copyfile(tmp, dest + ".part")
        if not filecmp.cmp(tmp, dest + ".part", shallow=False):
            raise OSError("The copy differs from the original. The backup disk may be failing.")
        os.replace(dest + ".part", dest)
        with open(os.path.join(BACKUP_DIR, day + ".json"), "w", encoding="utf-8") as f:
            json.dump({"made": utcnow().isoformat(), "contents": contents}, f)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    _prune(keep)
    return contents


def run() -> bool:
    """One backup, now. Whatever goes wrong ends up in the status."""
    if not restore._busy.acquire(blocking=False):
        return False  # a restore is under way; soon tried again
    _running.set()
    status = _read(STATUS)
    try:
        status["last_try"] = utcnow().isoformat()
        _make(config()["keep"])
        status = {"last_try": status["last_try"], "last_ok": utcnow().isoformat(), "error": None}
    except Exception as err:
        log.exception("nightly backup failed")
        first = not status.get("error")
        status["error"] = (str(err) if type(err) is OSError and not err.errno else f"{type(err).__name__}: {err}")[:300]
        if first:
            push.tell_admins("nightly-backup", _failed_text, "/#settings")
    finally:
        try:
            _write(STATUS, status)
        finally:
            _running.clear()
            restore._busy.release()
    return True


def _failed_text(lang: str) -> tuple[str, str]:
    if lang == "uk":
        return "⚠️ Резервна копія не вдалася", "Сервер не зміг зробити нічну копію. Подробиці: Налаштування → Ваші дані."
    return "⚠️ The backup failed", "The server could not make tonight's backup. Details: Settings → Your data."


def is_due(now: datetime) -> bool:
    cfg, status = config(), _read(STATUS)
    if not cfg["enabled"] or _local(now).hour < cfg["hour"]:
        return False
    if status.get("last_ok") and _local(datetime.fromisoformat(status["last_ok"])).date() == _local(now).date():
        return False
    return not (status.get("error") and now - datetime.fromisoformat(status["last_try"]) < RETRY_AFTER)


async def loop() -> None:
    while True:
        await asyncio.sleep(CHECK_EVERY_SECONDS)
        try:
            if await asyncio.to_thread(is_due, utcnow()):
                await asyncio.to_thread(run)
        except Exception:
            log.exception("nightly backup could not be started")


# ---------- routes (admins only, see auth.py) ----------


@router.get("")
def nightly():
    cfg, status = config(), _read(STATUS)
    late = bool(status.get("last_ok")) and utcnow() - datetime.fromisoformat(status["last_ok"]) > TOO_OLD
    copies = []
    for name in _dates():
        try:
            with open(os.path.join(BACKUP_DIR, name[:-3] + ".json"), encoding="utf-8") as f:
                info = json.load(f)
        except (OSError, ValueError):
            info = {"made": None, "contents": None}
        copies.append({"name": name, "date": NAME_RE.match(name)[1], **info})
    return {
        **cfg,
        "last_ok": status.get("last_ok"),
        "error": status.get("error"),
        "warn": cfg["enabled"] and bool(status.get("error") or late),
        "running": _running.is_set(),
        "folder": BACKUP_DIR,
        "same_disk": _same_disk(),
        "copies": copies,
    }


@router.put("")
def change(body: NightlyIn):
    _write(CONFIG, body.model_dump())
    return nightly()


@router.post("/run")
def run_now():
    """Starts it; the first one onto another disk may take hours."""
    if _running.is_set() or restore._busy.locked():
        raise HTTPException(409, "A backup or restore is running. Try again in a moment.")
    _running.set()
    threading.Thread(target=_run_thread, daemon=True).start()
    return {"ok": True}


def _run_thread() -> None:
    try:
        run()
    finally:
        _running.clear()


@router.post("/{name}/prepare")
def prepare(name: str):
    """The same answer as to an uploaded backup: what is in it, and the id to
    restore it with (POST /api/restore/{id})."""
    if not NAME_RE.match(name) or name not in _dates():
        raise HTTPException(404, "This backup is no longer here")
    made = next((c["made"] for c in nightly()["copies"] if c["name"] == name), None)
    workdir = os.path.join(restore.STATES, new_uid())
    os.makedirs(workdir)
    try:
        path = os.path.join(workdir, "upload")
        shutil.copyfile(os.path.join(BACKUP_DIR, name), path)
        return restore._one_at_a_time(restore._prepare, path, workdir, (POOL, MEDIA_DIR), made)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
