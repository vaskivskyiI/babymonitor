import io
import zipfile

from helpers import jpeg, old_db, upload
from test_backup import do_import


def prepare(c, body, name="x.zip"):
    return c.post("/api/restore", content=body, headers={"X-Filename": name})


def fill(c, title, color=(200, 90, 40)):
    photo = jpeg(color=color)
    uid = upload(c, photo).json()["uid"]
    c.post("/api/moments", json={"title": title, "media": [uid]})
    c.post("/api/events", json={"chore_type": "diaper", "data": {"pee": True}})
    return photo


def titles(c):
    return sorted(m["title"] for m in c.get("/api/moments").json())


def files(c):
    return sorted(p.name for p in (c.folder / "media").iterdir() if p.is_file())


def states(c):
    return [p for p in (c.folder / "media" / ".states").iterdir()]


def test_restore_is_exact_and_can_be_undone(client):
    c = client
    c.put("/api/profile", json={"name": "Mia", "birth_date": "2026-01-10"})
    photo = fill(c, "first")
    backup, was = c.get("/api/backup").content, files(c)

    first = c.get("/api/moments").json()[0]
    c.delete(f"/api/moments/{first['id']}")
    fill(c, "later", (10, 20, 200))
    c.put("/api/profile", json={"name": "Other"})
    c.post("/api/auth/accounts", json={"name": "Gran", "username": "gran", "password": "test-pass-2", "role": "viewer"})
    now = files(c)

    got = prepare(c, backup)
    assert got.status_code == 200, got.text
    info = got.json()
    assert info["contents"]["children"] == ["Mia"] and info["made"] and not info["logins"]
    assert [info["contents"][k] for k in ("events", "moments", "files", "missing_files")] == [1, 1, 1, 0]
    assert titles(c) == ["later"] and files(c) == now  # nothing has changed yet

    r = c.post(f"/api/restore/{info['id']}")
    assert r.status_code == 200, r.text
    assert titles(c) == ["first"] and files(c) == was
    assert c.get(c.get("/api/moments").json()[0]["media"][0]["url"]).content == photo
    assert c.get("/api/profile").json()["name"] == "Mia"
    # still signed in, and the login made since is there, with its person
    assert {"tester", "gran"} == {a["username"] for a in c.get("/api/auth/accounts").json()}
    assert "Gran" in {p["name"] for p in c.get("/api/people").json()}
    assert c.post(f"/api/restore/{info['id']}").status_code == 404  # used up

    earlier = c.get("/api/restore").json()
    assert len(earlier) == 1 and earlier[0]["contents"]["children"] == ["Other"]
    # of its files only the three that are not in use take up space
    own = sum((c.folder / "media" / n).stat().st_size for n in was)
    assert earlier[0]["bytes"] < (c.folder / "babymonitor.db").stat().st_size + 2 * own
    assert c.post(f"/api/restore/{earlier[0]['id']}").status_code == 200
    assert titles(c) == ["later"] and files(c) == now
    for s in c.get("/api/restore").json():
        assert c.delete(f"/api/restore/{s['id']}").status_code == 200
    assert not states(c) and files(c) == now
    assert c.get(c.get("/api/moments").json()[0]["media"][0]["url"]).status_code == 200


def test_whole_server_with_logins(make_app):
    a = make_app("a")
    fill(a, "first")
    plain, full = a.get("/api/backup").content, a.get("/api/backup?logins=true")
    assert "with-logins" in full.headers["content-disposition"]
    b = make_app("b", sign_in=False)
    b.post("/api/auth/setup", json={"name": "New", "username": "new", "password": "test-pass-3"})
    assert not prepare(b, plain).json()["logins"]
    info = prepare(b, full.content).json()
    assert info["logins"] and info["contents"]["accounts"] == 1
    assert b.post(f"/api/restore/{info['id']}").json()["logins"]
    assert b.get("/api/moments").status_code == 401  # the logins from the backup count now
    assert b.post("/api/auth/login", json={"username": "new", "password": "test-pass-3"}).status_code == 401
    assert b.post("/api/auth/login", json={"username": "tester", "password": "test-pass-1"}).status_code == 200
    assert titles(b) == ["first"]
    # going back brings the login of before back as well
    assert b.post(f"/api/restore/{b.get('/api/restore').json()[0]['id']}").status_code == 200
    assert b.post("/api/auth/login", json={"username": "new", "password": "test-pass-3"}).status_code == 200
    assert titles(b) == []


def test_restore_of_an_old_database(make_app, tmp_path):
    old_db(tmp_path / "old.db")
    c = make_app("fresh")
    fill(c, "mine")
    info = prepare(c, (tmp_path / "old.db").read_bytes(), "old.db").json()
    assert info["contents"]["events"] == 4 and not info["logins"]
    assert c.post(f"/api/restore/{info['id']}").status_code == 200
    assert len(c.get("/api/events").json()) == 4 and titles(c) == [] and files(c) == []
    assert c.put("/api/profile", json={"birth_time": "05:40"}).status_code == 200  # a column of today
    fill(c, "new")
    assert titles(c) == ["new"]


def test_damaged_backups_change_nothing(client):
    c = client
    fill(c, "mine")
    backup = bytearray(c.get("/api/backup").content)
    was = files(c)
    with zipfile.ZipFile(io.BytesIO(backup)) as z:
        photo = next(i for i in z.infolist() if i.filename.startswith("media/") and i.filename.count(".") == 1)
    broken = backup[:]
    broken[photo.header_offset + 200] ^= 0xFF  # one bit of a photo
    for body in (bytes(broken), bytes(backup[: len(backup) // 2]), b"hello", b"", b"SQLite format 3\x00" + b"junk" * 500):
        assert prepare(c, body).status_code == 400
    assert titles(c) == ["mine"] and files(c) == was and not states(c)


def test_failed_restore_goes_back(client, monkeypatch):
    c = client
    fill(c, "first")
    backup = c.get("/api/backup").content
    fill(c, "later", (1, 2, 3))
    was = files(c)
    state = prepare(c, backup).json()["id"]
    from app import main

    real, calls = main.prepare_database, []

    def fails_once():
        calls.append(1)
        if len(calls) == 1:
            raise ValueError("no")
        real()

    monkeypatch.setattr(main, "prepare_database", fails_once)
    try:
        c.post(f"/api/restore/{state}")
    except ValueError:
        pass
    assert titles(c) == ["first", "later"] and files(c) == was
    assert c.get("/api/restore").json() == []


def test_file_missing_in_the_backup_is_told_and_names_are_checked(client):
    c = client
    fill(c, "first")
    backup = zipfile.ZipFile(io.BytesIO(c.get("/api/backup").content))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("mychild.db", backup.read("mychild.db"))
        z.writestr("media/../../evil.jpg", b"x")
    # what is still on the server is used
    assert prepare(c, buf.getvalue()).json()["contents"]["missing_files"] == 0
    for p in (c.folder / "media").glob("*.jpg"):
        p.unlink()
    assert prepare(c, buf.getvalue()).json()["contents"]["missing_files"] == 1
    assert not list(c.folder.rglob("evil*"))


def test_only_admins(client):
    c = client
    c.post("/api/auth/accounts", json={"name": "Gran", "username": "gran", "password": "test-pass-2", "role": "member"})
    c.post("/api/auth/logout")
    assert c.post("/api/auth/login", json={"username": "gran", "password": "test-pass-2"}).status_code == 200
    for call in (c.get("/api/restore"), prepare(c, b"x"), c.post("/api/restore/" + "0" * 32), c.delete("/api/restore/" + "0" * 32), c.get("/api/backup?logins=true")):
        assert call.status_code == 403
    assert do_import(c, b"x").status_code == 403


def test_unused_uploads_are_removed(client):
    import os
    import time

    c = client
    fill(c, "first")
    prepare(c, c.get("/api/backup").content)
    from app.restore import clean_up

    clean_up()
    assert len(states(c)) == 1
    old = time.time() - 2 * 86400
    os.utime(states(c)[0], (old, old))
    clean_up()
    assert states(c) == [] and len(files(c)) == 3


def test_totals(client):
    c = client
    for data in ({"pee": True, "poop": True}, {"pee": True}, {"pee": False, "poop": True}):
        c.post("/api/events", json={"chore_type": "diaper", "data": data})
    for ml in (80, 120):
        c.post("/api/events", json={"chore_type": "feeding", "data": {"entries": [{"method": "formula", "amount_ml": ml}]}})
    c.post("/api/events", json={"chore_type": "weight", "data": {"weight_g": 5000}})
    got = {x["key"]: x for x in c.get("/api/totals").json()}
    assert got["diaper"]["count"] == 3 and got["diaper"]["sums"] == {"pee": 2, "poop": 2}
    assert got["feeding"]["sums"]["total_amount_ml"] == 200
    assert "weight" not in got
    other = c.post("/api/children", json={"name": "Two"}).json()["id"]
    assert "diaper" not in {x["key"] for x in c.get("/api/totals", headers={"X-Child": str(other)}).json()}
