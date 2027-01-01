from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

UTC = timezone.utc


@pytest.fixture
def phone(client, monkeypatch):
    """A subscribed device; what it is sent ends up in `phone.got`."""
    from app import push

    got = []
    monkeypatch.setattr(push, "_send", lambda sub, payload, ttl=0: (got.append(payload), ("ok", ""))[1])
    r = client.post("/api/push/subscribe", json={"endpoint": "https://push.example/1", "keys": {"p256dh": "a", "auth": "b"}})
    assert r.status_code == 200, r.text
    client.got = got

    def run(at):
        got.clear()
        push.check_reminders(at)
        return [(p["title"], p["body"]) for p in got]

    client.run = run
    return client


def record(c, **body):
    r = c.post("/api/health/records", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_medicine_reminder(phone):
    c = phone
    now = datetime.now(UTC)
    med = record(c, kind="medicine", name="Syrup", data={"dose": "5 ml", "every_hours": 6, "remind": True})
    quiet = record(c, kind="medicine", name="As needed", data={"every_hours": 6})
    for m in (med, quiet):
        record(c, kind="dose", parent_uid=m["uid"], at=now.isoformat())
    assert c.run(now + timedelta(hours=5)) == []
    (sent,) = c.run(now + timedelta(hours=6, minutes=1))
    assert sent[0] == "💊 Syrup" and "5 ml" in sent[1]
    assert c.got[0]["url"].endswith("#health")
    # received: not sent again
    c.post("/api/push/ack", json={"sid": c.got[0]["sid"], "nid": c.got[0]["nid"]})
    assert c.run(now + timedelta(hours=6, minutes=10)) == []
    # muted on this device
    c.put("/api/push/preferences", json={"endpoint": "https://push.example/1", "muted_types": ["health_medicine"]})
    record(c, kind="dose", parent_uid=med["uid"], at=(now - timedelta(hours=1)).isoformat(), confirm=True)
    assert c.run(now + timedelta(hours=6, minutes=2)) == []


def test_daily_limit_moves_the_reminder(phone):
    from app.health import next_dose_at
    from app.models import HealthRecord

    med = HealthRecord(data={"every_hours": 4, "max_24h": 3})
    t0 = datetime(2026, 5, 1, 8, tzinfo=UTC)
    assert next_dose_at(med, [t0]) == t0 + timedelta(hours=4)
    assert next_dose_at(med, [t0, t0 + timedelta(hours=4), t0 + timedelta(hours=8)]) == t0 + timedelta(hours=24)


def test_finished_medicine_is_silent(phone):
    now = datetime.now(UTC)
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    med = record(phone, kind="medicine", name="X", date=yesterday, data={"every_hours": 1, "remind": True})
    record(phone, kind="dose", parent_uid=med["uid"], at=now.isoformat())
    phone.put(f"/api/health/records/{med['id']}", json={"end_date": yesterday})
    assert phone.run(now + timedelta(hours=1, minutes=1)) == []


def test_vaccination_evening_before(phone):
    c = phone
    c.put("/api/profile", json={"timezone": "Europe/Ljubljana", "name": "Mia"})
    c.post("/api/children", json={"name": "Leo"})
    day = date.today() + timedelta(days=10)
    record(c, kind="vaccine", name="MMR", date=day.isoformat(), data={"planned": True, "dose_no": 1, "place": "ZD"})
    eve = datetime.combine(day - timedelta(days=1), datetime.min.time().replace(hour=18), ZoneInfo("Europe/Ljubljana"))
    assert c.run(eve - timedelta(minutes=5)) == []
    (sent,) = c.run(eve + timedelta(minutes=1))
    assert sent == ("💉 MMR · Mia", "Vaccination tomorrow · ZD · dose 1")


def test_a_missed_time_does_not_silence_the_next(phone):
    c = phone
    c.put("/api/chore-types/bath/schedule", json={"mode": "times", "times": ["08:00", "20:00"]})
    today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    last = today - timedelta(days=1) + timedelta(hours=7, minutes=30)
    c.post("/api/events", json={"chore_type": "bath", "timestamp": last.isoformat()})
    from app import schedule

    s = {"mode": "times", "times": ["08:00", "20:00"], "every_days": 1}
    assert schedule.next_due(s, last, today - timedelta(hours=10), UTC) == today - timedelta(hours=4)
    assert schedule.next_due(s, last, today - timedelta(hours=3), UTC) == today - timedelta(hours=4)
    assert schedule.next_due(s, last, today + timedelta(hours=9), UTC) == today + timedelta(hours=8)
    assert schedule.next_due(s, last, today + timedelta(hours=21), UTC) == today + timedelta(hours=20)


def test_once_a_day_reminds_every_day_it_is_missing(phone):
    c = phone
    today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    for kind in ("feeding", "diaper", "pumping", "bath", "weight", "height", "water"):
        c.put(f"/api/chore-types/{kind}/schedule", json={"mode": "off"})
    c.post("/api/events", json={"chore_type": "probiotic", "timestamp": (today - timedelta(hours=5)).isoformat()})
    at = [today + timedelta(days=d, hours=h, minutes=1) for d, h in ((0, 0), (0, 10), (1, 10))]
    assert [len(c.run(x)) for x in at] == [0, 1, 1]


def test_shared_reminder_comes_once(phone):
    c = phone
    c.post("/api/children", json={"name": "Leo"})
    now = datetime.now(UTC)
    c.put("/api/chore-types/pumping/schedule", json={"mode": "interval", "interval_minutes": 60})
    c.post("/api/events", json={"chore_type": "pumping", "timestamp": now.isoformat()})
    assert len(c.run(now + timedelta(minutes=61))) == 1


def test_calendar(client):
    c = client
    assert c.get("/api/health").json()["schedule"] is None
    c.put("/api/profile", json={"birth_date": "2024-03-31"})
    assert c.put("/api/health/schedule", json={"country": "XX"}).status_code == 400
    c.put("/api/health/schedule", json={"country": "SI"})

    def doses():
        return {d["key"]: d for d in c.get("/api/health").json()["schedule"]["doses"]}

    d = doses()
    assert (d["SI:hexa:1"]["from"], d["SI:hexa:1"]["to"]) == ("2024-06-30", None)
    assert (d["SI:hexa:3"]["from"], d["SI:hexa:3"]["to"]) == ("2025-02-28", "2025-09-30")
    assert (d["SI:dtp_ipv:4"]["from"], d["SI:dtp_ipv:4"]["to"]) == ("2031-09-01", "2032-06-30")
    assert "SI:mmrv:2" in d and "SI:mmr:2" not in d and "SI:hepb:3" not in d
    assert d["SI:tbe:2"]["from"] is None
    r = record(c, kind="vaccine", name="KME", date="2025-06-15", data={"schedule_key": "SI:tbe:1", "dose_no": 1})
    d = doses()
    assert d["SI:tbe:1"]["record_id"] == r["id"]
    assert (d["SI:tbe:2"]["from"], d["SI:tbe:2"]["to"]) == ("2025-07-15", "2025-09-15")
    c.put("/api/health/schedule/SI:flu:season", json={"skipped": True})
    assert doses()["SI:flu:season"]["skipped"]
    c.put("/api/health/schedule/SI:flu:season", json={"skipped": False})
    assert not doses()["SI:flu:season"]["skipped"]
    c.put("/api/profile", json={"birth_date": "2019-01-10"})  # before the 6-in-1 and the combined MMRV
    d = doses()
    assert {"SI:mmr:2", "SI:hepb:3", "SI:dtp:5", "SI:dtp:secondary6"} <= set(d) and "SI:hexa:1" not in d


def test_files_on_records(client):
    from helpers import jpeg, upload

    c = client
    f, g = upload(c, jpeg()).json(), upload(c, b"%PDF-1.4 x", "card.pdf").json()
    r = record(c, kind="vaccine", name="MMR", media=[f["uid"], g["uid"]])
    assert [x["uid"] for x in r["media"]] == [f["uid"], g["uid"]]
    assert c.delete(f"/api/media/{f['uid']}").status_code == 409
    assert c.post("/api/moments", json={"title": "x", "media": [f["uid"]]}).status_code == 409
    r = c.put(f"/api/health/records/{r['id']}", json={"media": [g["uid"]]}).json()
    assert [x["uid"] for x in r["media"]] == [g["uid"]]
    assert c.put(f"/api/health/records/{r['id']}", json={"notes": "n"}).json()["media"]
    c.delete(f"/api/health/records/{r['id']}")
    from app.db import SessionLocal
    from app.models import HealthRecord
    from app.moments import purge_expired

    db = SessionLocal()
    db.get(HealthRecord, r["id"]).deleted_at = datetime.now(UTC) - timedelta(days=31)
    db.commit()
    purge_expired(db)
    db.close()
    assert c.get(g["url"]).status_code == 404
    assert c.get(f["url"]).status_code == 200  # taken off today: kept for its 30 days


def test_no_record_before_birth(client):
    client.put("/api/profile", json={"birth_date": "2026-01-10"})
    r = client.post("/api/health/records", json={"kind": "vaccine", "name": "x", "date": "2025-12-01"})
    assert r.status_code == 400


def test_every_other_day_twice():
    from app.schedule import next_due, normalize

    s = normalize({"mode": "times", "times": ["08:00", "20:00"], "every_days": 2})
    at = lambda day, hour: datetime(2026, 5, day, hour, tzinfo=UTC)  # noqa: E731
    assert next_due(s, at(1, 8), at(1, 9), UTC) == at(1, 20)
    assert next_due(s, at(1, 20), at(1, 21), UTC) == at(3, 8)
    assert next_due(s, at(1, 8), at(3, 9), UTC) == at(3, 8)
    once = normalize({"mode": "times", "times": ["08:00"], "every_days": 2})
    assert next_due(once, at(1, 6), at(1, 7), UTC) == at(3, 8)
    assert normalize({"mode": "interval", "interval_minutes": 0.5})["interval_minutes"] == 1


def test_own_type_with_start_and_end_survives_editing(client):
    c = client
    body = {"key": "walk", "label": "Walk", "icon": "🚶", "has_start_end": True}
    field = {"name": "where", "label": "Where", "type": "text"}
    assert c.post("/api/chore-types", json={**body, "fields": [field]}).status_code == 200
    for bad in ({**field, "name": 'x"y'}, {**field, "name": "ended_at"}, {**field, "type": "select"}, {**field, "type": "entries"}):
        assert c.put("/api/chore-types/walk/definition", json={"fields": [bad]}).status_code == 422
    assert c.put("/api/chore-types/walk/definition", json={"fields": [field, field]}).status_code == 422
    c.put("/api/chore-types/walk/definition", json={"fields": [field]})
    walk = next(t for t in c.get("/api/chore-types").json() if t["key"] == "walk")
    assert [f["name"] for f in walk["fields"]] == ["where", "ended_at", "duration_minutes"]
    c.put("/api/chore-types/walk/schedule", json={"mode": "interval", "interval_minutes": 60})
    c.delete("/api/chore-types/walk")
    c.post("/api/chore-types", json=body)  # the same name again starts afresh
    assert next(s for s in c.get("/api/status").json() if s["chore_type"] == "walk")["schedule"]["mode"] == "off"
