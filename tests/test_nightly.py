import json
import os
import sqlite3
from datetime import date, datetime, timedelta, timezone

from helpers import jpeg, upload
from test_restore import fill, files, titles


def folder(c):
    return c.folder / "backups"


def backup(c):
    from app import nightly

    assert nightly.run()
    return c.get("/api/nightly").json()


def test_a_night_and_back(client):
    c = client
    photo = fill(c, "first")
    was = files(c)
    got = backup(c)
    assert not got["error"] and not got["warn"] and got["same_disk"] and len(got["copies"]) == 1
    copy = got["copies"][0]
    assert [copy["contents"][k] for k in ("moments", "files", "missing_files")] == [1, 1, 0]
    assert sorted(os.listdir(folder(c) / "media")) == was
    # no logins in a folder that may be synchronized elsewhere
    conn = sqlite3.connect(folder(c) / copy["name"])
    assert conn.execute("SELECT count(*) FROM accounts").fetchone()[0] == 0
    conn.close()
    assert not list(c.folder.glob("*.nightly*"))

    c.delete(f"/api/moments/{c.get('/api/moments').json()[0]['id']}")
    for name in was:
        (c.folder / "media" / name).unlink()  # the photo folder was lost
    fill(c, "later", (1, 2, 3))
    found = c.post(f"/api/nightly/{copy['name']}/prepare")
    assert found.status_code == 200, found.text
    assert found.json()["contents"]["missing_files"] == 0 and found.json()["made"] == copy["made"]
    assert c.post(f"/api/restore/{found.json()['id']}").status_code == 200
    assert titles(c) == ["first"] and files(c) == was
    assert c.get(c.get("/api/moments").json()[0]["media"][0]["url"]).content == photo
    assert c.get("/api/nightly").json()["last_ok"] == got["last_ok"]  # belongs to the server


def test_old_copies_go_with_their_files(client):
    c = client
    fill(c, "first")
    first = files(c)
    name = backup(c)["copies"][0]["name"]
    for days in (1, 2, 3):
        older = f"mychild-{date.fromisoformat(name[8:18]) - timedelta(days=days)}.db"
        (folder(c) / older).write_bytes((folder(c) / name).read_bytes())
    c.put("/api/nightly", json={"enabled": True, "keep": 2, "hour": 3})
    from app.db import SessionLocal
    from app.models import Media, Moment

    with SessionLocal() as db:  # deleted for good
        db.query(Media).delete()
        db.query(Moment).delete()
        db.commit()
    fill(c, "later", (1, 2, 3))
    assert len(backup(c)["copies"]) == 2
    assert set(first) < set(os.listdir(folder(c) / "media"))  # yesterday's copy still needs it
    c.put("/api/nightly", json={"enabled": True, "keep": 1, "hour": 3})
    assert len(backup(c)["copies"]) == 1
    assert not set(first) & set(os.listdir(folder(c) / "media"))
    assert len(os.listdir(folder(c) / "media")) == 3


def test_failure_is_told_once_and_tried_again(client, monkeypatch):
    c = client
    from app import nightly, push

    told = []
    monkeypatch.setattr(push, "tell_admins", lambda *a: told.append(a[1]("en")))
    now = datetime.now(timezone.utc).replace(hour=12)
    assert nightly.is_due(now)
    monkeypatch.setenv("BACKUP_DIR", "/nowhere")
    monkeypatch.setattr(nightly, "BACKUP_DIR", str(c.folder / "nowhere"))
    for _ in range(2):
        nightly.run()
    got = c.get("/api/nightly").json()
    assert got["warn"] and "disk connected" in got["error"] and len(told) == 1
    tried = datetime.fromisoformat(nightly._read(nightly.STATUS)["last_try"])
    assert not nightly.is_due(tried + timedelta(minutes=5))
    monkeypatch.undo()
    got = backup(c)
    assert not got["warn"] and got["error"] is None
    done = datetime.fromisoformat(got["last_ok"])
    assert not nightly.is_due(done)
    assert nightly.is_due((done + timedelta(days=1)).replace(hour=4))
    assert not nightly.is_due((done + timedelta(days=1)).replace(hour=2))
    nightly._write(nightly.STATUS, {"last_ok": (done - timedelta(days=3)).isoformat()})
    assert c.get("/api/nightly").json()["warn"]
    c.put("/api/nightly", json={"enabled": False, "keep": 7, "hour": 3})
    assert not c.get("/api/nightly").json()["warn"] and not nightly.is_due(done + timedelta(days=9, hours=12))


def test_settings_and_access(client):
    c = client
    for bad in ({"enabled": True, "keep": 0, "hour": 3}, {"enabled": True, "keep": 7, "hour": 24}):
        assert c.put("/api/nightly", json=bad).status_code == 422
    for name in ("mychild-2020-01-01.db", "..%2Fbabymonitor.db", "x"):
        assert c.post(f"/api/nightly/{name}/prepare").status_code in (404, 405)
    c.post("/api/auth/accounts", json={"name": "Gran", "username": "gran", "password": "test-pass-2", "role": "member"})
    c.post("/api/auth/logout")
    c.post("/api/auth/login", json={"username": "gran", "password": "test-pass-2"})
    for call in (c.get("/api/nightly"), c.post("/api/nightly/run"), c.post("/api/nightly/mychild-2020-01-01.db/prepare")):
        assert call.status_code == 403


def test_totals_of_a_span(client):
    c = client
    c.put("/api/profile", json={"timezone": "Europe/Ljubljana"})
    for at in ("2026-03-31T21:59:00+00:00", "2026-03-31T22:01:00+00:00", "2026-04-30T21:59:00+00:00", "2026-04-30T22:01:00+00:00"):
        c.post("/api/events", json={"chore_type": "water", "timestamp": at, "data": {"amount_ml": 50}})
    got = c.get("/api/totals?start=2026-04-01&end=2026-04-30").json()
    assert [(x["key"], x["count"], x["sums"]) for x in got] == [("water", 2, {"amount_ml": 100})]
    assert c.get("/api/totals?start=2027-01-01").json() == []
    assert c.get("/api/totals").json()[0]["count"] == 4


def test_choices_for_the_book(client):
    c = client
    assert c.get("/api/book").json() == {"hidden": [], "moments": [], "photos": [], "covers": {}, "whole": [], "captions": {}, "dedications": {}, "look": {}}
    a, b = "a" * 32, "b" * 32
    body = {"hidden": [a], "moments": [b, a], "photos": [a, b], "covers": {"life-0": a, "2026": b},
            "whole": [a], "captions": {b: "At last"}, "dedications": {"life-0": "For you"}, "look": {"paper": "sand", "format": "square"}}
    assert c.put("/api/book", json=body).status_code == 200
    assert c.get("/api/book").json() == body
    for bad in ({"hidden": ["x"]}, {"covers": {"life-0": "../x"}}, {"covers": {"<b>": a}}, {"captions": {a: "x" * 301}}, {"dedications": {"x": "y"}}, {"look": {"ink": "red"}}, {"look": {"paper": "x y"}}):
        assert c.put("/api/book", json=bad).status_code == 422
    other = str(c.post("/api/children", json={"name": "Two"}).json()["id"])
    assert c.get("/api/book", headers={"X-Child": other}).json()["hidden"] == []
