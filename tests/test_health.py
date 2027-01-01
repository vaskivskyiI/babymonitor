from datetime import datetime, timedelta, timezone

import pytest
from auth_helpers import add_account
from helpers import old_db


def add(c, kind, status=200, **body):
    r = c.post("/api/health/records", json={"kind": kind, **body})
    assert r.status_code == status, r.text
    return r.json()


def ago(**kw):
    return (datetime.now(timezone.utc) - timedelta(**kw)).isoformat()


def records(c, kind):
    return [r for r in c.get("/api/health").json()["records"] if r["kind"] == kind]


def test_works_on_an_upgraded_database(make_app):
    c = make_app(prepare=old_db)
    got = c.get("/api/health").json()
    assert (got["birth_date"], got["records"]) == ("2026-01-10", [])
    assert sum(x["set"] == "baby" for x in got["teeth"]) == 20
    assert sum(x["set"] == "permanent" for x in got["teeth"]) == 32


def test_vaccination_planned_then_given(client):
    future = (datetime.now() + timedelta(days=40)).date().isoformat()
    add(client, "vaccine", 400, name="MMR", date=future)
    v = add(client, "vaccine", name=" MMR ", date=future, data={"planned": True, "dose_no": 1})
    assert v["name"] == "MMR"
    done = client.put(f"/api/health/records/{v['id']}", json={"date": "2026-05-01", "data": {"dose_no": 1, "batch": "A1"}})
    assert done.json()["data"] == {"dose_no": 1, "batch": "A1", "planned": False}


def test_dose_given_twice_is_caught(client):
    med = add(client, "medicine", name="Syrup", data={"dose": "5 ml", "every_hours": 6, "max_24h": 3})
    add(client, "dose", parent_uid=med["uid"], at=ago(hours=2), person_id=1)
    d = add(client, "dose", 409, parent_uid=med["uid"])["detail"]
    assert (d["code"], d["person"], d["every_hours"]) == ("dose_too_soon", "Tester", 6)
    add(client, "dose", 409, parent_uid=med["uid"], at=ago(hours=7))  # back-filled just before the first one
    add(client, "dose", parent_uid=med["uid"], confirm=True)
    assert len(records(client, "dose")) == 2


def test_dose_limit_in_any_24_hours(client):
    med = add(client, "medicine", name="Drops", data={"max_24h": 2})
    for h in (30, 20, 1):
        add(client, "dose", parent_uid=med["uid"], at=ago(hours=h))
    d = add(client, "dose", 409, parent_uid=med["uid"], at=ago(hours=10))["detail"]
    assert d == {"code": "dose_over_limit", "given": 2, "max_24h": 2}
    # a double tap is caught even when no interval was entered
    other = add(client, "medicine", name="Cream")
    add(client, "dose", parent_uid=other["uid"])
    assert add(client, "dose", 409, parent_uid=other["uid"])["detail"]["code"] == "dose_too_soon"


def test_time_zone_of_a_dose_is_respected(client):
    med = add(client, "medicine", name="Syrup")
    d = add(client, "dose", parent_uid=med["uid"], at="2026-05-01T23:30:00-03:00")
    assert datetime.fromisoformat(records(client, "dose")[0]["at"]) == datetime(2026, 5, 2, 2, 30, tzinfo=timezone.utc)
    assert d["date"] == "2026-05-02"  # the household's day, UTC here


def test_editing_a_dose_keeps_its_time(client):
    med = add(client, "medicine", name="Syrup")
    d = add(client, "dose", parent_uid=med["uid"], at=ago(hours=2))
    got = client.put(f"/api/health/records/{d['id']}", json={"notes": "spat half out"}).json()
    assert (got["at"], got["notes"]) == (d["at"], "spat half out")


def test_illness_with_children_delete_and_restore(client):
    ill = add(client, "illness", name="Cold", date="2026-03-01", data={"symptoms": ["cough"]})
    med = add(client, "medicine", name="Syrup", parent_uid=ill["uid"])
    add(client, "temperature", parent_uid=ill["uid"], data={"celsius": 38.4})
    client.delete(f"/api/health/records/{ill['id']}")
    assert not records(client, "temperature") and records(client, "medicine")
    assert [r["name"] for r in client.get("/api/health?deleted=true").json()["records"]] == ["Cold"]
    client.post(f"/api/health/records/{ill['id']}/restore")
    assert len(records(client, "temperature")) == 1

    client.delete(f"/api/health/records/{ill['id']}")
    from app.db import SessionLocal
    from app.health import purge_expired
    from app.models import HealthRecord, utcnow

    with SessionLocal() as db:
        purge_expired(db, utcnow() + timedelta(seconds=1))
        assert [r.kind for r in db.query(HealthRecord)] == ["medicine"]
    assert records(client, "medicine")[0]["parent_uid"] is None
    assert client.put(f"/api/health/records/{med['id']}", json={"end_date": "2099-01-01"}).status_code == 200


def test_teeth(client):
    a = add(client, "tooth", data={"code": 71})  # since when is not known
    assert a["date"] is None and a["data"] == {"code": 71, "lost": False}
    add(client, "tooth", 409, data={"code": 71})
    lost = client.put(f"/api/health/records/{a['id']}", json={"date": "2020-01-01", "end_date": "2026-02-01"}).json()
    assert lost["data"]["lost"] is True
    client.delete(f"/api/health/records/{a['id']}")
    add(client, "tooth", data={"code": 71})
    assert client.post(f"/api/health/records/{a['id']}/restore").status_code == 409


@pytest.mark.parametrize("bad", [
    {"kind": "surgery", "name": "x"}, {"kind": "vaccine"}, {"kind": "vaccine", "name": "x", "data": {"surprise": 1}},
    {"kind": "illness", "name": "x", "date": "2026-03-02", "end_date": "2026-03-01"},
    {"kind": "tooth", "data": {"code": 99}}, {"kind": "tooth", "data": {}},
    {"kind": "dose"}, {"kind": "dose", "parent_uid": "nope"}, {"kind": "temperature", "data": {"celsius": 38}},
    {"kind": "medicine", "name": "x", "data": {"every_hours": 0}},
])
def test_bad_records(client, bad):
    assert client.post("/api/health/records", json=bad).status_code in (400, 422)
    assert client.get("/api/health").json()["records"] == []


def test_temperature_must_be_plausible(client):
    ill = add(client, "illness", name="Cold")
    add(client, "temperature", 400, parent_uid=ill["uid"], data={"celsius": 101.3})


def test_viewer_only_looks(client):
    med = add(client, "medicine", name="Syrup")
    _, viewer = add_account(client, "gran", "viewer")
    assert viewer.get("/api/health").status_code == 200
    add(viewer, "dose", 403, parent_uid=med["uid"])
    assert viewer.delete(f"/api/health/records/{med['id']}").status_code == 403


def test_backup_round_trip_and_person_removal(make_app):
    a = make_app("a")
    bob = a.post("/api/people", json={"name": "Bob"}).json()
    med = add(a, "medicine", name="Syrup", person_id=bob["id"])
    dose = add(a, "dose", parent_uid=med["uid"], at=ago(hours=3), person_id=bob["id"])
    add(a, "tooth", data={"code": 71}, date="2026-02-01")
    add(a, "tooth", data={"code": 81})
    backup = a.get("/api/backup").content
    a.delete(f"/api/people/{bob['id']}")
    assert records(a, "dose")[0]["person_id"] is None

    b = make_app("b")
    add(b, "tooth", data={"code": 71}, date="2026-02-03")
    send = lambda: b.post("/api/import", content=backup, headers={"X-Filename": "x.zip"}).json()  # noqa: E731
    assert send()["health"] == 3
    got = records(b, "dose")[0]
    assert (got["at"], got["person_name"], got["parent_uid"]) == (dose["at"], "Bob", med["uid"])
    assert sorted(r["data"]["code"] for r in records(b, "tooth")) == [71, 81]
    assert send() == {}
    assert b.get("/api/data-summary").json()["health"] == 4
