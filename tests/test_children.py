import json
import sqlite3
from datetime import date, datetime, timedelta, timezone

from helpers import jpeg, old_db, upload


def iso(**ago):
    return (datetime.now(timezone.utc) - timedelta(**ago)).isoformat()


def add_child(c, name="Leo", **body):
    r = c.post("/api/children", json={"name": name, **body})
    assert r.status_code == 200, r.text
    return r.json()["id"], {"X-Child": str(r.json()["id"])}


def event(c, kind, headers=None, **body):
    r = c.post("/api/events", json={"chore_type": kind, **body}, headers=headers or {})
    assert r.status_code == 200, r.text
    return r.json()


def status(c, kind, headers=None):
    return next(s for s in c.get("/api/status", headers=headers or {}).json() if s["chore_type"] == kind)


def test_old_data_goes_to_the_first_child(make_app):
    def prepare(path):
        old_db(path)
        conn = sqlite3.connect(path)
        conn.execute("""INSERT INTO events VALUES (9,'pumping','2026-02-01 08:00:00','2026-02-01 08:00:00',
                        '2026-02-01 08:00:00','{"entries":[]}',NULL)""")
        conn.execute("INSERT INTO settings VALUES ('interval:pumping','{\"interval_minutes\":99}')")
        conn.commit()
        conn.close()

    c = make_app(prepare=prepare)
    (child,) = c.get("/api/children").json()
    assert (child["name"], child["birth_date"], child["birth_weight_g"]) == ("Mia", "2026-01-10", 3000)
    assert c.get("/api/profile").json()["timezone"] == "Europe/Kyiv"
    owners = {e["chore_type"]: e["child_id"] for e in c.get("/api/events").json()}
    assert owners == {"weight": child["id"], "vitamin_d": child["id"], "sleep": child["id"], "pumping": None}
    assert status(c, "feeding")["interval_minutes"] == 200
    assert status(c, "pumping")["interval_minutes"] == 99
    assert list(c.folder.glob("*.pre-*.bak"))
    c.__exit__(None, None, None)
    again = make_app(sign_in=False)  # a second start changes nothing
    again.post("/api/auth/login", json={"username": "tester", "password": "test-pass-1"})
    assert again.get("/api/children").json() == [child]
    assert len(again.get("/api/events").json()) == 5


def test_children_are_kept_apart(client):
    c = client
    c.put("/api/profile", json={"name": "Mia", "birth_date": "2026-01-10"})
    leo, h = add_child(c, birth_date="2025-01-10", sex="boy")
    assert c.get("/api/profile", headers=h).json()["name"] == "Leo"
    assert c.get(f"/api/profile?child_id={leo}").json()["name"] == "Leo"
    event(c, "weight", data={"weight_g": 5000})
    mine = event(c, "weight", h, data={"weight_g": 9000})
    assert status(c, "weight")["last_event"]["data"]["weight_g"] == 5000
    assert status(c, "weight", h)["last_event"]["data"]["weight_g"] == 9000
    assert [e["id"] for e in c.get("/api/events", headers=h).json()] == [mine["id"]]
    for headers in ({}, h):  # the same milestone, tooth and medicine for both
        assert c.post("/api/moments", json={"catalog_key": "walks"}, headers=headers).status_code == 200
        tooth = {"kind": "tooth", "data": {"code": 71}}
        assert c.post("/api/health/records", json=tooth, headers=headers).status_code == 200
        assert len(c.get("/api/moments", headers=headers).json()) == 1
        assert len(c.get("/api/health", headers=headers).json()["records"]) == 1
    # parents of records can't be borrowed from the sibling
    ill = c.post("/api/health/records", json={"kind": "illness", "name": "Cold"}).json()
    reading = {"kind": "temperature", "parent_uid": ill["uid"], "data": {"celsius": 38}}
    assert c.post("/api/health/records", json=reading, headers=h).status_code == 400
    assert c.get("/api/story", headers=h).json()["name"] == "Leo"
    assert c.get("/api/stats/weight", headers=h).json()["latest"]["weight_g"]["value"] == 9000


def test_settings_per_child_but_pumping_is_shared(client):
    c = client
    _, h = add_child(c)
    c.put("/api/chore-types/feeding/schedule", json={"mode": "interval", "interval_minutes": 120})
    c.put("/api/chore-types/pumping/schedule", json={"mode": "interval", "interval_minutes": 77}, headers=h)
    assert status(c, "feeding")["interval_minutes"] == 120
    assert status(c, "feeding", h)["interval_minutes"] != 120
    assert status(c, "pumping")["interval_minutes"] == 77
    e = event(c, "pumping", h)
    assert e["child_id"] is None
    assert status(c, "pumping")["last_event"]["id"] == e["id"]
    c.put("/api/chore-types/diaper/meta", json={"enabled": False}, headers=h)
    assert status(c, "diaper")
    assert "diaper" not in [s["chore_type"] for s in c.get("/api/status", headers=h).json()]
    boards = [t["key"] for t in c.get("/api/competition").json()["chore_types"]]
    assert "diaper" in boards  # one of them still wears diapers


def test_unknown_child_is_refused(client):
    for bad in ("99", "x", "-1"):
        assert client.get("/api/status", headers={"X-Child": bad}).status_code == 404
    assert client.post("/api/events", json={"chore_type": "bath", "child_id": 99}).status_code == 404


def test_move_to_the_right_child(client):
    c = client
    leo, h = add_child(c)
    e = event(c, "bath")
    assert c.put(f"/api/events/{e['id']}", json={"child_id": leo}).json()["child_id"] == leo
    m = c.post("/api/moments", json={"title": "x"}).json()
    assert c.put(f"/api/moments/{m['id']}", json={"child_id": leo}).status_code == 200
    assert c.get("/api/moments").json() == []
    assert len(c.get("/api/moments", headers=h).json()) == 1


def test_only_an_empty_child_can_be_removed(client):
    c = client
    only = c.get("/api/children").json()[0]["id"]
    assert c.delete(f"/api/children/{only}").status_code == 409
    leo, h = add_child(c)
    c.put("/api/chore-types/bath/schedule", json={"mode": "off"}, headers=h)
    e = event(c, "bath", h)
    assert c.delete(f"/api/children/{leo}").status_code == 409
    c.delete(f"/api/events/{e['id']}")
    assert c.delete(f"/api/children/{leo}").status_code == 200
    assert len(c.get("/api/children").json()) == 1


def test_backup_with_two_children(make_app):
    a = make_app("a")
    a.put("/api/profile", json={"name": "Mia", "birth_date": "2026-01-10"})
    _, h = add_child(a, birth_date="2024-05-05")
    now = iso(hours=1)
    for headers in ({}, h):  # the very same event for both is two events
        event(a, "bath", headers, timestamp=now)
    a.put("/api/chore-types/bath/schedule", json={"mode": "interval", "interval_minutes": 333}, headers=h)
    f = upload(a, jpeg()).json()
    rec = {"kind": "vaccine", "name": "MMR", "date": "2025-06-01", "media": [f["uid"]]}
    assert a.post("/api/health/records", json=rec, headers=h).status_code == 200
    backup = a.get("/api/backup").content

    b = make_app("b")
    b.put("/api/profile", json={"name": "LEO"})  # started on the new server already
    r = b.post("/api/import", content=backup, headers={"X-Filename": "x.zip"})
    assert r.status_code == 200, r.text
    assert (r.json()["children"], r.json()["events"], r.json()["files"]) == (1, 2, 1)
    kids = {k["name"]: k["id"] for k in b.get("/api/children").json()}
    assert set(kids) == {"LEO", "Mia"}
    h = {"X-Child": str(kids["LEO"])}
    assert b.get("/api/profile", headers=h).json()["birth_date"] == "2024-05-05"
    assert status(b, "bath", h)["interval_minutes"] == 333
    got = b.get("/api/health", headers=h).json()["records"]
    assert b.get(got[0]["media"][0]["url"]).status_code == 200
    assert b.post("/api/import", content=backup, headers={"X-Filename": "x.zip"}).json() == {}


def test_event_times_are_checked(client):
    c = client
    c.put("/api/profile", json={"timezone": "Europe/Ljubljana"})
    # no offset means the clock on the wall at home
    e = event(c, "sleep", timestamp="2026-07-01T20:00:00", data={"ended_at": "2026-07-01T22:00:00"})
    assert e["timestamp"].startswith("2026-07-01T18:00") and e["data"]["duration_minutes"] == 120
    moved = c.put(f"/api/events/{e['id']}", json={"timestamp": "2026-07-01T21:00:00"}).json()
    assert moved["data"]["duration_minutes"] == 60
    assert c.put(f"/api/events/{e['id']}", json={"timestamp": "2026-07-01T23:00:00"}).status_code == 400
    future = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    assert c.post("/api/events", json={"chore_type": "bath", "timestamp": future}).status_code == 400
    assert c.post("/api/events", json={"chore_type": "sleep", "data": {"ended_at": "soon"}}).status_code == 400
    assert json.dumps(c.get("/api/events").json()).count('"id"') == 1


def test_older_child_starts_without_diapers(client):
    _, h = add_child(client, birth_date=(date.today() - timedelta(days=2500)).isoformat())
    keys = [s["chore_type"] for s in client.get("/api/status", headers=h).json()]
    assert "diaper" not in keys and "sleep" in keys
