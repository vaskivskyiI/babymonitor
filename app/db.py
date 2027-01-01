import os
import sqlite3

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DB_PATH = os.environ.get("DB_PATH", "/data/babymonitor.db")
# photos and videos live as plain files next to the database
MEDIA_DIR = os.environ.get("MEDIA_DIR") or os.path.join(os.path.dirname(os.path.abspath(DB_PATH)), "media")

engine = create_engine(
    f"sqlite:///{DB_PATH}",
    connect_args={"check_same_thread": False},
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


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
        if "push_subscriptions" in existing_tables:
            push_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(push_subscriptions)"))}
            if "token_id" not in push_cols:
                conn.execute(text("ALTER TABLE push_subscriptions ADD COLUMN token_id INTEGER"))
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
    """One-time safety copy of a Baby Monitor database the first time MyChild
    opens it (`<db>.pre-mychild.bak`). The upgrade only adds tables - events
    and settings are neither deleted nor rewritten - this is just a
    belt-and-braces copy. Errors are not swallowed: better not to start than
    to upgrade without it."""
    bak = DB_PATH + ".pre-mychild.bak"
    if not os.path.exists(DB_PATH) or os.path.getsize(DB_PATH) == 0 or os.path.exists(bak):
        return
    conn = sqlite3.connect(DB_PATH)
    try:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        conn.close()
    if "events" in tables and "moments" not in tables:
        snapshot_db(bak)


def init_db():
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    os.makedirs(MEDIA_DIR, exist_ok=True)
    _backup_before_upgrade()
    from app import models  # noqa: F401 register models

    Base.metadata.create_all(bind=engine)
    _migrate_add_columns()
