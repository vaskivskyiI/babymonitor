import sqlite3
from pathlib import Path

from helpers import jpeg, upload

BORN = {"name": "Mia", "birth_date": "2024-03-10", "birth_time": "05:40", "birth_weight_g": 3350, "birth_length_cm": 51.5, "timezone": "UTC"}


def test_hour_and_length_at_birth(client):
    got = client.put("/api/profile", json=BORN).json()
    assert (got["birth_time"], got["birth_length_cm"]) == ("05:40", 51.5)
    story = client.get("/api/story").json()
    assert (story["birth_time"], story["birth_weight_g"], story["birth_length_cm"]) == ("05:40", 3350, 51.5)
    child = client.get("/api/siblings").json()["children"][0]
    assert child["growth"]["height"][0] == {"age": 0, "value": 51.5}
    for bad in ({"birth_time": "25:00"}, {"birth_time": "5"}, {"birth_length_cm": 510}):
        assert client.put("/api/profile", json=bad).status_code == 422
    assert client.put("/api/profile", json={"birth_time": None, "birth_length_cm": None}).json()["birth_time"] is None
    assert client.get("/api/profile").json()["birth_weight_g"] == 3350


def test_photo_on_the_day_of_birth(client):
    client.put("/api/profile", json=BORN)
    uid = upload(client, jpeg()).json()["uid"]
    r = client.post("/api/moments", json={"title": "Born", "date": "2024-03-10", "time": "05:40", "occasion": "birthday", "media": [uid]})
    assert r.status_code == 200, r.text
    years = next(x for x in client.get("/api/years").json() if x["key"] == "birthday")
    assert years["years"][0]["year"] == 2024 and years["years"][0]["moments"] == [r.json()["id"]]
    assert years["milestone_year"] == 2025  # the first birthday is still to be recorded


def test_older_database_gets_the_columns(make_app, tmp_path):
    app = make_app()
    from app import db

    with db.engine.connect() as conn:
        for name in ("birth_time", "birth_length_cm"):
            conn.exec_driver_sql(f"ALTER TABLE children DROP COLUMN {name}")
        conn.commit()
    db.engine.dispose()
    db._migrate_add_columns()
    assert {"birth_time", "birth_length_cm"} <= {r[1] for r in sqlite3.connect(db.DB_PATH).execute("PRAGMA table_info(children)")}
    assert app.put("/api/profile", json=BORN).json()["birth_time"] == "05:40"


def test_ids_on_the_page_are_unique():
    """A second id="sheet-close" once took the book's close button out of order."""
    import re

    app = Path(__file__).parent.parent / "app"
    page = set(re.findall(r'id="([\w-]+)"', (app / "templates" / "index.html").read_text("utf-8")))
    for script in (app / "static").glob("*.js"):
        drawn = set(re.findall(r'id="([\w-]+)"', script.read_text("utf-8")))
        assert not drawn & page, f"{script.name} draws an id that index.html has already: {drawn & page}"
