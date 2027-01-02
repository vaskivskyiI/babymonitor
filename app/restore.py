"""
Restore: put everything back exactly as it is in a backup. (Import, in
backup.py, only adds what is missing.)

Two steps. The uploaded file is first unpacked and checked beside the data in
use, and the app shows what is in it; only then, on a second request, does it
take the place of what is here. What was here becomes such a prepared state
too, so going back is the same operation. Files are hard-linked, not copied:
a state takes up space only for what the other one doesn't have.

A state is a folder `.states/<id>/` in MEDIA_DIR: `mychild.db`, `files/` and
`info.json`, which is written last - without it the state is unfinished.
"""
import json
import logging
import os
import re
import shutil
import sqlite3
import threading
import zipfile
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from sqlalchemy import create_engine

from app import moments
from app.backup import CHUNK, DB_NAME, MAX_IMPORT_BYTES, MEDIA_NAME_RE, SKIP_SETTINGS, open_upload
from app.db import DB_PATH, MEDIA_DIR, Base, engine, migrate_to_children, snapshot_db
from app.media import TYPES, UID_RE, require_filename, stream_to_file
from app.models import new_uid, utcnow
from app.moments import KEEP_DELETED_DAYS

log = logging.getLogger("babymonitor.restore")
router = APIRouter(prefix="/api")

STATES = os.path.join(MEDIA_DIR, ".states")
STATE_RE = re.compile(r"^[0-9a-f]{32}$")
UNUSED_UPLOAD_HOURS = 24
SPARE_BYTES = 200 * 1000**2  # never fill the disk completely
LOGIN_TABLES = ("accounts", "auth_tokens", "push_subscriptions")
_busy = threading.Lock()


def _open(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA trusted_schema = OFF")
    return conn


def _tables(conn) -> set[str]:
    return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}


def _columns(conn, table: str) -> list[str]:
    return [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]


def _link(src: str, dst: str) -> None:
    if os.path.exists(dst) and os.path.samefile(src, dst):
        return
    part = f"{dst}.{new_uid()}.part"
    try:
        try:
            os.link(src, part)
        except OSError:  # a file system without links
            shutil.copyfile(src, part)
        os.replace(part, dst)
    finally:
        if os.path.exists(part):
            os.remove(part)


def _same(zf: zipfile.ZipFile, member: zipfile.ZipInfo, path: str) -> bool:
    if not os.path.exists(path) or os.path.getsize(path) != member.file_size:
        return False
    with zf.open(member) as a, open(path, "rb") as b:
        while chunk := a.read(CHUNK):
            if chunk != b.read(len(chunk)):
                return False
    return True


def _media_names(folder: str) -> list[str]:
    return [n for n in os.listdir(folder) if MEDIA_NAME_RE.match(f"media/{n}")]


# ---------- what is in a state ----------


def _clean(conn) -> None:
    """Only data is taken from an uploaded file, and file names from it must
    have our own exact form before they are ever used as a path."""
    for kind, name in conn.execute("SELECT type, name FROM sqlite_master WHERE type IN ('trigger', 'view')").fetchall():
        conn.execute(f"DROP {kind} IF EXISTS \"{name.replace(chr(34), chr(34) * 2)}\"")
    if "media" in _tables(conn):
        for row, uid, ext in conn.execute("SELECT id, uid, ext FROM media").fetchall():
            if not UID_RE.match(uid or "") or ext not in TYPES:
                conn.execute("DELETE FROM media WHERE id = ?", (row,))
            else:
                conn.execute("UPDATE media SET kind = ?, mime = ? WHERE id = ?", (*TYPES[ext], row))
    conn.commit()


def _uids(conn) -> tuple[set[str], set[str]]:
    """(every file the database knows, the originals it can't do without)"""
    known, needed = set(), set()
    if "media" in _tables(conn):
        cols = _columns(conn, "media")
        linked = "immich_id" if "immich_id" in cols else "NULL"
        owner = "COALESCE(moment_id, health_id)" if "health_id" in cols else "moment_id"
        for uid, ext, immich, owned in conn.execute(f"SELECT uid, ext, {linked}, {owner} FROM media"):
            known.add(uid)
            if owned is not None and not immich:
                needed.add(f"{uid}.{ext}")
    if "settings" in _tables(conn):
        for (raw,) in conn.execute("SELECT value FROM settings WHERE key LIKE 'child:%:photo'"):
            uid = str((json.loads(raw or "null") or {}).get("uid"))
            if UID_RE.match(uid):
                known.add(uid)
                needed.add(f"{uid}.thumb.jpg")
    return known, needed


def _contents(conn, files: str) -> dict:
    tables = _tables(conn)

    def one(table: str, what: str = "count(*)", where: str = "1"):
        return conn.execute(f"SELECT {what} FROM {table} WHERE {where}").fetchone()[0] if table in tables else 0

    have = set(_media_names(files))
    _, needed = _uids(conn)
    return {
        "children": [r[0] for r in conn.execute("SELECT name FROM children ORDER BY sort_order, id") if r[0]],
        "events": one("events"),
        "last_event": (one("events", "max(timestamp)") or "")[:10] or None,
        "moments": one("moments", where="deleted_at IS NULL"),
        "health": one("health_records", where="deleted_at IS NULL"),
        "files": len([n for n in have if n.count(".") == 1]),
        "missing_files": len(needed - have),
        "accounts": one("accounts"),
    }


# ---------- states ----------


def _folder(state: str) -> str:
    return os.path.join(STATES, state)


def _info(state: str) -> dict | None:
    try:
        with open(os.path.join(_folder(state), "info.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _finish(state: str, info: dict) -> dict:
    path = os.path.join(_folder(state), "info.json")
    with open(path + ".part", "w", encoding="utf-8") as f:
        json.dump(info, f)
    os.replace(path + ".part", path)
    return {"id": state, **info}


def _begin() -> tuple[str, str]:
    state = new_uid()
    os.makedirs(os.path.join(_folder(state), "files"))
    return state, _folder(state)


def _own_bytes(folder: str) -> int:
    """What deleting the state would free."""
    total = 0
    with os.scandir(os.path.join(folder, "files")) as files:
        for f in files:
            st = os.stat(f.path)  # Windows leaves the number of links out of DirEntry.stat
            total += st.st_size if st.st_nlink == 1 else 0
    return total + os.path.getsize(os.path.join(folder, DB_NAME))


def clean_up() -> None:
    """Uploads nobody confirmed, and earlier states after a month - like
    everything else that was deleted."""
    if not os.path.isdir(STATES):
        return
    with _busy:
        for state in os.listdir(STATES):
            info = _info(state) or {}
            age = utcnow() - datetime.fromtimestamp(os.path.getmtime(_folder(state)), utcnow().tzinfo)
            keep = timedelta(days=KEEP_DELETED_DAYS) if info.get("kind") == "before" else timedelta(hours=UNUSED_UPLOAD_HOURS)
            if age > keep:
                shutil.rmtree(_folder(state), ignore_errors=True)


def _prepare(path: str, workdir: str, pools: tuple[str, ...] = (MEDIA_DIR,), made: str | None = None) -> dict:
    """Unpack and check a backup. Nothing in use is touched. `pools`: where
    files that are not in it may still be found."""
    state, folder = _begin()
    files = os.path.join(folder, "files")
    zf = None
    try:
        zf, db_file = open_upload(path, workdir)
        db = os.path.join(folder, DB_NAME)
        if zf:
            members = [m for m in zf.infolist() if MEDIA_NAME_RE.match(m.filename)]
            if sum(m.file_size for m in members) + SPARE_BYTES > shutil.disk_usage(MEDIA_DIR).free:
                raise HTTPException(507, "Not enough free space on the server to unpack this backup")
            for m in members:  # reading to the end also compares the checksum
                name = m.filename.removeprefix("media/")
                mine, here = os.path.join(files, name), os.path.join(MEDIA_DIR, name)
                if _same(zf, m, here):
                    _link(here, mine)  # as most are: no second copy
                    continue
                with zf.open(m) as src, open(mine, "wb") as out:
                    shutil.copyfileobj(src, out, CHUNK)
            inside = next(m for m in zf.infolist() if m.filename in (DB_NAME, "babymonitor.db"))
            made = datetime(*inside.date_time).isoformat()
        migrate_to_children(db_file)
        tables = create_engine(f"sqlite:///{db_file}")
        Base.metadata.create_all(tables)  # those an older version did not have
        tables.dispose()
        conn = _open(db_file)
        try:
            if conn.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise HTTPException(400, "The database in this file is damaged")
            _clean(conn)
            # a plain database, or a zip that lost a file: what is still here helps
            known, _ = _uids(conn)
            have = set(os.listdir(files))
            for pool in pools:
                for name in _media_names(pool):
                    if name not in have and name.split(".")[0] in known:
                        _link(os.path.join(pool, name), os.path.join(files, name))
                        have.add(name)
            vapid = "settings" in _tables(conn) and conn.execute("SELECT 1 FROM settings WHERE key LIKE 'vapid%'").fetchone()
            contents = _contents(conn, files)
        finally:
            conn.close()
        shutil.move(db_file, db)
        return _finish(state, {
            "kind": "upload", "made": made, "contents": contents,
            # without a single account it must not open this server to everybody
            "logins": bool(contents["accounts"]), "keys": bool(vapid),
        })
    except BaseException as err:
        shutil.rmtree(folder, ignore_errors=True)
        if isinstance(err, (sqlite3.DatabaseError, zipfile.BadZipFile, KeyError, ValueError, EOFError)):
            log.warning("unusable backup: %s", err)
            raise HTTPException(400, f"The file could not be read: {err}") from err
        raise
    finally:
        if zf:
            zf.close()


def _keep_logins(db: str) -> None:
    """The logins, devices and keys of this server go into the database that
    is about to take its place. People are found by name: the same number may
    be somebody else there."""
    conn = _open(db)
    try:
        conn.execute("ATTACH DATABASE ? AS live", (DB_PATH,))
        conn.execute("BEGIN IMMEDIATE")
        for table in LOGIN_TABLES:
            conn.execute(f"DROP TABLE main.{table}")
            conn.execute(conn.execute("SELECT sql FROM live.sqlite_master WHERE type = 'table' AND name = ?", (table,)).fetchone()[0])
            conn.execute(f"INSERT INTO main.{table} SELECT * FROM live.{table}")
            for (sql,) in conn.execute(
                "SELECT sql FROM live.sqlite_master WHERE type = 'index' AND tbl_name = ? AND sql IS NOT NULL", (table,)
            ).fetchall():
                conn.execute(sql)
        for account, name, color in conn.execute(
            "SELECT a.id, p.name, p.color FROM live.accounts a LEFT JOIN live.people p ON p.id = a.person_id"
        ).fetchall():
            person = None
            if name is not None:
                found = [r[0] for r in conn.execute("SELECT id, name FROM main.people") if r[1].strip().lower() == name.strip().lower()]
                person = found[0] if found else conn.execute(
                    "INSERT INTO main.people (name, color, sort_order, created_at) VALUES (?, ?, 99, ?)",
                    (name, color, utcnow().strftime("%Y-%m-%d %H:%M:%S.%f")),
                ).lastrowid
            conn.execute("UPDATE main.accounts SET person_id = ? WHERE id = ?", (person, account))
        for key in SKIP_SETTINGS:
            conn.execute("DELETE FROM main.settings WHERE substr(key, 1, ?) = ?", (len(key), key))
            conn.execute("INSERT INTO main.settings (key, value) SELECT key, value FROM live.settings WHERE substr(key, 1, ?) = ?", (len(key), key))
        conn.execute("COMMIT")
    finally:
        conn.close()


def _put_db(path: str) -> None:
    """Into the live database through SQLite itself: one transaction, seen by
    every open connection."""
    src, live = sqlite3.connect(path), sqlite3.connect(DB_PATH, timeout=30)
    try:
        src.backup(live)
    finally:
        live.close()
        src.close()
    engine.dispose()
    moments._digest_cache.clear()
    from app.main import prepare_database

    prepare_database()  # an older backup gets the newer columns


def _apply(state: str) -> dict:
    info = _info(state) if STATE_RE.match(state) else None
    if info is None:
        raise HTTPException(404, "This backup is no longer here. Choose the file again.")
    folder = _folder(state)
    files = os.path.join(folder, "files")

    before, before_folder = _begin()
    try:
        db = os.path.join(folder, DB_NAME)
        conn = _open(DB_PATH)
        try:
            here = conn.execute("SELECT count(*) FROM accounts").fetchone()[0]
        finally:
            conn.close()
        theirs = info["logins"] or (not here and info["keys"])
        if not theirs:
            _keep_logins(db)

        for name in _media_names(MEDIA_DIR):
            _link(os.path.join(MEDIA_DIR, name), os.path.join(before_folder, "files", name))
        snapshot_db(os.path.join(before_folder, DB_NAME))
        conn = _open(os.path.join(before_folder, DB_NAME))
        try:
            contents = _contents(conn, os.path.join(before_folder, "files"))
        finally:
            conn.close()
        # going back brings the old logins back only if they are replaced now
        _finish(before, {"kind": "before", "made": utcnow().isoformat(), "contents": contents, "logins": theirs and bool(here), "keys": theirs})
    except BaseException:
        shutil.rmtree(before_folder, ignore_errors=True)
        raise

    # Files are added first and removed last: whenever this is interrupted,
    # the database finds all of its files.
    wanted = set(os.listdir(files))
    try:
        for name in wanted:
            _link(os.path.join(files, name), os.path.join(MEDIA_DIR, name))
        _put_db(db)
    except BaseException:
        log.exception("restore failed, going back")
        for name in os.listdir(os.path.join(before_folder, "files")):
            _link(os.path.join(before_folder, "files", name), os.path.join(MEDIA_DIR, name))
        _put_db(os.path.join(before_folder, DB_NAME))
        shutil.rmtree(before_folder, ignore_errors=True)
        raise
    for name in set(_media_names(os.path.join(before_folder, "files"))) - wanted:
        try:
            os.remove(os.path.join(MEDIA_DIR, name))
        except OSError:
            log.warning("could not remove %s", name)
    shutil.rmtree(folder, ignore_errors=True)
    return {"contents": info["contents"], "logins": theirs, "before": before}


def _one_at_a_time(work, *args):
    if not _busy.acquire(blocking=False):
        raise HTTPException(409, "A backup or restore is running. Try again in a moment.")
    try:
        return work(*args)
    finally:
        _busy.release()


# ---------- routes (admins only, see auth.py) ----------


@router.get("/restore")
def earlier_states():
    """What was here before each restore, newest first."""
    out = []
    for state in os.listdir(STATES) if os.path.isdir(STATES) else []:
        info = _info(state)
        if info and info["kind"] == "before":
            out.append({"id": state, **info, "bytes": _own_bytes(_folder(state))})
    return sorted(out, key=lambda s: s["made"], reverse=True)


@router.post("/restore")
async def prepare_restore(request: Request):
    """Body: the raw .zip or .db file (X-Filename header). Changes nothing yet."""
    require_filename(request)
    workdir = os.path.join(STATES, new_uid())
    await run_in_threadpool(os.makedirs, workdir)
    try:
        path = os.path.join(workdir, "upload")
        await stream_to_file(request, path, MAX_IMPORT_BYTES)
        return await run_in_threadpool(_one_at_a_time, _prepare, path, workdir)
    finally:
        await run_in_threadpool(shutil.rmtree, workdir, True)


@router.post("/restore/{state}")
def restore(state: str):
    """Everything here is replaced by that state."""
    return _one_at_a_time(_apply, state)


@router.delete("/restore/{state}")
def forget_state(state: str):
    if not STATE_RE.match(state) or _info(state) is None:
        raise HTTPException(404, "Not found")
    _one_at_a_time(shutil.rmtree, _folder(state), True)
    return {"ok": True}
