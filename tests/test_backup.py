import io
import zipfile

from helpers import jpeg, old_db, upload


def do_import(c, body, name="x.db"):
    return c.post("/api/import", content=body, headers={"X-Filename": name})


def test_import_old_database(make_app, tmp_path):
    old_db(tmp_path / "old.db")
    body = (tmp_path / "old.db").read_bytes()
    c = make_app("fresh")
    r = do_import(c, body)
    assert r.status_code == 200, r.text
    assert r.json() == {"people": 1, "custom_types": 1, "events": 4}
    assert c.get("/api/profile").json()["birth_date"] == "2026-01-10"
    assert next(s for s in c.get("/api/status").json() if s["chore_type"] == "feeding")["interval_minutes"] == 200
    assert do_import(c, body).json() == {}  # second time: nothing new
    assert len(c.get("/api/events").json()) == 4


def test_backup_round_trip(make_app):
    a = make_app("a", prepare=old_db)
    photo = jpeg()
    f = upload(a, photo).json()
    a.post("/api/moments", json={"catalog_key": "walks", "story": "!", "media": [f["uid"]], "date": "2026-11-02"})
    backup = a.get("/api/backup").content
    assert zipfile.ZipFile(io.BytesIO(backup)).testzip() is None
    assert not list(a.folder.glob("*.backup*"))

    b = make_app("b")
    b.post("/api/moments", json={"title": "mine"})
    b.put("/api/profile", json={"name": "mia", "sex": "girl"})
    r = do_import(b, backup, "x.zip")
    assert r.status_code == 200, r.text
    assert (r.json()["moments"], r.json()["files"], r.json()["events"]) == (1, 1, 4)
    got = next(m for m in b.get("/api/moments").json() if m["catalog_key"] == "walks")
    assert b.get(got["media"][0]["url"]).content == photo
    assert got["media"][0]["thumb_url"]
    assert b.get("/api/profile").json()["name"] == "mia"
    assert b.get("/api/profile").json()["birth_date"] == "2026-01-10"
    assert do_import(b, backup).json() == {}
    assert list(b.folder.glob("*.pre-import-*.bak"))


def test_bad_import_changes_nothing(client):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("hello.txt", "x")
    for body in (b"hello", b"", buf.getvalue(), b"SQLite format 3\x00" + b"junk" * 500):
        assert do_import(client, body).status_code == 400
    assert not [p for p in client.folder.iterdir() if p.is_dir() and p.name != "media"]
    assert client.get("/api/events").json() == []
