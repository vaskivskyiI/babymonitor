import json
import os
import sqlite3
import uuid

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

DB_PATH = os.environ.get("DB_PATH", "/data/babymonitor.db")
# photos and videos live as plain files next to the database
MEDIA_DIR = os.environ.get("MEDIA_DIR") or os.path.join(os.path.dirname(os.path.abspath(DB_PATH)), "media")

engine = create_engine(
    f"sqlite:///{DB_PATH}",
    connect_args={"check_same_thread": False},
)


@event.listens_for(engine, "connect")
def _tune(conn, _record):
    conn.execute("PRAGMA cache_size = -16000")  # 16 MB, enough to keep years of entries at hand
    conn.execute("PRAGMA temp_store = MEMORY")
    # SQLite's own lower() knows only a-z
    conn.create_function("lower_any", 1, lambda s: s.lower() if isinstance(s, str) else None, deterministic=True)


class AppSession(Session):
    """Remembers in `lookups` what one request asks for again and again (the
    settings, the child, the chore types). Forgotten as soon as anything is
    written, so it never shows an old state."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.lookups: dict = {}

    def remembered(self, key, find):
        if key not in self.lookups:
            self.lookups[key] = find()
        return self.lookups[key]


for _change in ("after_flush_postexec", "after_commit", "after_rollback"):
    event.listen(AppSession, _change, lambda session, *_: session.lookups.clear())

SessionLocal = sessionmaker(bind=engine, class_=AppSession, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _migrate_add_columns():
    """`create_all` only creates missing *tables*, not columns added to a
    table that already exists on disk - so a column added to an existing
    model (e.g. Event.person_id) needs a manual ALTER TABLE for anyone
    upgrading from an older DB. Cheap and idempotent: checks PRAGMA
    table_info before adding, so it's a no-op on a fresh DB (table doesn't
    exist yet) or one that's already been migrated."""
    with engine.connect() as conn:
        existing_tables = {
            row[0] for row in conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
        }
        if "events" not in existing_tables:
            return
        columns = {row[1] for row in conn.execute(text("PRAGMA table_info(events)"))}
        if "person_id" not in columns:
            conn.execute(text("ALTER TABLE events ADD COLUMN person_id INTEGER REFERENCES people(id)"))
            conn.commit()
        if "client_uid" not in columns:
            conn.execute(text("ALTER TABLE events ADD COLUMN client_uid VARCHAR(32)"))
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ux_events_client_uid ON events (client_uid)"))
            conn.commit()
        if "push_subscriptions" in existing_tables:
            push_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(push_subscriptions)"))}
            if "token_id" not in push_cols:
                conn.execute(text("ALTER TABLE push_subscriptions ADD COLUMN token_id INTEGER"))
                conn.commit()
        if "moments" in existing_tables:
            if "occasion" not in {row[1] for row in conn.execute(text("PRAGMA table_info(moments)"))}:
                conn.execute(text("ALTER TABLE moments ADD COLUMN occasion VARCHAR(40)"))
                conn.commit()
        if "traditions" in existing_tables:
            if "photo_idea" not in {row[1] for row in conn.execute(text("PRAGMA table_info(traditions)"))}:
                conn.execute(text("ALTER TABLE traditions ADD COLUMN photo_idea VARCHAR(300)"))
                conn.commit()
        if "media" in existing_tables:
            media_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(media)"))}
            if "immich_id" not in media_cols:
                conn.execute(text("ALTER TABLE media ADD COLUMN immich_id VARCHAR(36)"))
                conn.execute(text("ALTER TABLE media ADD COLUMN immich_account INTEGER"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_media_immich_id ON media (immich_id)"))
                conn.commit()
            if "health_id" not in media_cols:
                conn.execute(text("ALTER TABLE media ADD COLUMN health_id INTEGER REFERENCES health_records(id)"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_media_health_id ON media (health_id)"))
                conn.commit()
        if "children" in existing_tables:
            child_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(children)"))}
            for name, kind in (("birth_time", "VARCHAR(5)"), ("birth_length_cm", "FLOAT")):
                if name not in child_cols:
                    conn.execute(text(f"ALTER TABLE children ADD COLUMN {name} {kind}"))
                    conn.commit()
        if "custom_chore_types" in existing_tables:
            custom_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(custom_chore_types)"))}
            if "has_start_end" not in custom_cols:
                conn.execute(text("ALTER TABLE custom_chore_types ADD COLUMN has_start_end BOOLEAN DEFAULT 0"))
                conn.commit()


def snapshot_db(dest: str) -> None:
    """Consistent copy of the live database (SQLite's own backup API, so it is
    safe while the app is writing). Written under a temporary name first, so a
    half-made copy never looks like a finished one."""
    tmp = dest + ".part"
    src = sqlite3.connect(DB_PATH)
    try:
        out = sqlite3.connect(tmp)
        try:
            src.backup(out)
        finally:
            out.close()
    finally:
        src.close()
    os.replace(tmp, dest)


def _backup_before_upgrade():
    """A safety copy next to the database, once before each upgrade that
    reworks existing data. Errors are not swallowed: better not to start than
    to upgrade without the copy."""
    if not os.path.exists(DB_PATH) or os.path.getsize(DB_PATH) == 0:
        return
    conn = sqlite3.connect(DB_PATH)
    try:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        conn.close()
    if "events" not in tables:
        return
    for table, name in (("moments", "pre-mychild"), ("children", "pre-children")):
        if table not in tables:
            bak = f"{DB_PATH}.{name}.bak"
            if not os.path.exists(bak):
                snapshot_db(bak)
            return


# settings that were one for the household and are now kept per child
CHILD_SETTINGS = (
    "interval:", "reminder:", "schedule:", "nudge:", "session_window:", "next_due_override:",
    "milestones_hidden",
)


def migrate_to_children(path: str) -> None:
    """Databases from before there could be several children: everything
    belongs to one, made from the old profile. All in one transaction, and
    recognized by the children table being empty. Also run on (a copy of) an
    old file that is being imported, so missing tables are fine."""
    from app.chore_types.base import REGISTRY, load_builtin_types

    load_builtin_types()
    shared = [k for k, ct in REGISTRY.items() if not ct.per_child]
    marks = ",".join("?" * len(shared))
    conn = sqlite3.connect(path, isolation_level=None)
    try:
        conn.execute("PRAGMA trusted_schema = OFF")
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS children (id INTEGER PRIMARY KEY, uid VARCHAR(32), name VARCHAR(64),"
            " birth_date DATE, birth_weight_g FLOAT, sex VARCHAR(8), country VARCHAR(2), sort_order INTEGER,"
            " created_at DATETIME)"
        )
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        owned = [t for t in ("events", "moments", "health_records") if t in tables]
        for table in owned:
            if "child_id" not in {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN child_id INTEGER REFERENCES children(id)")
            conn.execute(f"CREATE INDEX IF NOT EXISTS ix_{table}_child_id ON {table} (child_id)")
        if not conn.execute("SELECT 1 FROM children LIMIT 1").fetchone():
            row = conn.execute("SELECT value FROM settings WHERE key = 'profile'").fetchone() if "settings" in tables else None
            profile = (json.loads(row[0]) if row and row[0] else None) or {}
            zone = profile.get("timezone") or "UTC"
            child = conn.execute(
                "INSERT INTO children (uid, name, birth_date, birth_weight_g, sex, country, sort_order, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, 0, strftime('%Y-%m-%d %H:%M:%f000', 'now'))",
                (
                    uuid.uuid4().hex,
                    *(profile.get(k) or None for k in ("name", "birth_date", "birth_weight_g", "sex")),
                    "SI" if zone == "Europe/Ljubljana" else None,
                ),
            ).lastrowid
            for table in owned:
                conn.execute(f"UPDATE {table} SET child_id = ?", (child,))
            conn.execute(f"UPDATE events SET child_id = NULL WHERE chore_type IN ({marks})", shared)
            if row:
                conn.execute("UPDATE settings SET value = ? WHERE key = 'profile'", (json.dumps({"timezone": zone}),))
            if "settings" in tables:
                for (key,) in conn.execute("SELECT key FROM settings").fetchall():
                    if key.startswith(CHILD_SETTINGS) and key.split(":", 1)[-1] not in shared:
                        conn.execute("UPDATE settings SET key = ? WHERE key = ?", (f"child:{child}:{key}", key))
                if "chore_type_meta" in tables:
                    off = [r[0] for r in conn.execute("SELECT key FROM chore_type_meta WHERE NOT enabled")]
                    conn.execute(
                        "INSERT INTO settings (key, value) VALUES (?, ?)",
                        (f"child:{child}:disabled_types", json.dumps({"keys": [k for k in off if k not in shared]})),
                    )
        conn.execute("COMMIT")
    finally:
        conn.close()  # rolls back whatever wasn't committed


def init_db():
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    os.makedirs(MEDIA_DIR, exist_ok=True)
    _backup_before_upgrade()
    from app import models  # noqa: F401 register models

    Base.metadata.create_all(bind=engine)
    _migrate_add_columns()
    migrate_to_children(DB_PATH)
    with engine.begin() as conn:
        # the newest entries of one type without reading the others
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_events_type_time ON events (chore_type, timestamp, child_id)"))
        # what comes from another entry, see app/products.py
        conn.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_events_from ON events (json_extract(data, '$.from_event'))"
            " WHERE json_extract(data, '$.from_event') IS NOT NULL"
        ))
