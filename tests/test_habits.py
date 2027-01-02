from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from helpers import jpeg, upload
from test_reminders import phone  # noqa: F401

TZ = ZoneInfo("Europe/Ljubljana")
WANTED = ["on:likely_feeding", "on:likely_sleep"]


def add(c, kind, start, minutes=None, **data):
    if minutes:
        data["ended_at"] = (start + timedelta(minutes=minutes)).isoformat()
    r = c.post("/api/events", json={"chore_type": kind, "timestamp": start.isoformat(), "data": data})
    assert r.status_code == 200, r.text
    return r.json()


def want(c, keys):
    r = c.put("/api/push/preferences", json={"endpoint": "https://push.example/1", "muted_types": keys})
    assert r.status_code == 200, r.text


@pytest.fixture
def steady(phone):  # noqa: F811
    """Two weeks of the same day: nights 20:00-6:30, a nap at 13:00, feeds at 7:00, 12:00 and 18:00."""
    phone.put("/api/profile", json={"timezone": "Europe/Ljubljana", "name": "Mia"})
    phone.today = datetime.now(TZ).date() - timedelta(days=1)  # the app refuses entries in the future
    phone.at = lambda h, m=0, back=0: datetime.combine(phone.today - timedelta(days=back), time(h, m), tzinfo=TZ)
    for back in range(14, 0, -1):
        for h in (7, 12, 18):
            add(phone, "feeding", phone.at(h, 0, back))
        add(phone, "sleep", phone.at(13, 0, back), 90)
        add(phone, "sleep", phone.at(20, 0, back), 630)
    return phone


def likely(c, at):
    return [b for b in c.run(at) if "Usually about" in b[1]]


def test_notice_before_the_likely_feed_and_sleep(steady):
    c = steady
    assert likely(c, c.at(11, 50)) == []  # off until asked for
    want(c, WANTED)
    assert likely(c, c.at(11, 40)) == []
    (sent,) = likely(c, c.at(11, 50))
    assert "Feeding" in sent[0] and sent[1] == "Usually about 12:00"
    payload = next(p for p in c.got if p["body"] == sent[1])
    c.post("/api/push/ack", json={"sid": payload["sid"], "nid": payload["nid"]})
    assert likely(c, c.at(11, 55)) == []  # once
    (sent,) = likely(c, c.at(12, 50))
    assert "Sleep" in sent[0] and "13:00" in sent[1]
    want(c, ["on:likely_sleep"])
    assert likely(c, c.at(17, 50)) == []


def test_no_notice_when_already_done_or_asleep(steady):
    c = steady
    want(c, WANTED)
    add(c, "feeding", c.at(11, 30))
    assert likely(c, c.at(11, 50)) == []
    add(c, "sleep", c.at(12, 30))  # still sleeping
    assert likely(c, c.at(12, 50)) == []


def test_usual_times_need_a_habit():
    from app.habits import likely_next, usual_times

    today = date(2026, 5, 20)
    utc = timezone.utc
    at = lambda day, h, m=0: datetime(2026, 5, day, h, m, tzinfo=utc)  # noqa: E731
    two = [("feeding", at(d, 9), None) for d in (18, 19)]
    assert "feeding" not in usual_times(two, utc, today)
    mixed = [("feeding", at(d, 2 + (d * 7) % 20), None) for d in range(8, 20)]
    assert usual_times(mixed, utc, today).get("feeding", []) == []
    steady = [("feeding", at(d, 9, d % 3 * 5), None) for d in range(8, 20)]
    assert usual_times(steady, utc, today) == {"feeding": [545]}
    assert likely_next(steady, {"feeding": [545]}, utc, at(20, 8)) == {"feeding": at(20, 9, 5)}
    assert likely_next(steady, {"feeding": [545]}, utc, at(20, 10)) == {}  # tomorrow's is too far ahead


def test_likely_next_for_today(steady):
    got = steady.get("/api/likely-next").json()
    assert set(got) <= {"feeding", "sleep"} and got
    for at in got.values():
        assert datetime.fromisoformat(at) > datetime.now(timezone.utc) - timedelta(minutes=31)


def test_rhythm_by_month(client):
    c = client
    c.put("/api/profile", json={"timezone": "Europe/Ljubljana"})
    this = datetime.now(TZ).date().replace(day=1)
    before = (this - timedelta(days=1)).replace(day=1)
    for month, bed, naps in (((before - timedelta(days=1)).replace(day=1), time(0, 30), (9, 14)), (before, time(20, 0), (13,))):
        for d in range(3, 13):
            day = month.replace(day=d)
            add(c, "sleep", datetime.combine(day, bed, tzinfo=TZ), 420)
            for h in naps:
                add(c, "sleep", datetime.combine(day, time(h), tzinfo=TZ), 60)
            add(c, "feeding", datetime.combine(day, time(8), tzinfo=TZ))
    first, second = c.get("/api/rhythm").json()["months"]
    assert (first["bedtime"], first["naps"], first["feeds"]) == (1440 + 30, 2, 1)
    assert (second["bedtime"], second["wake"], second["naps"]) == (1200, 180, pytest.approx(1, abs=0.1))
    assert second["month"] == f"{before:%Y-%m}"
    assert c.get("/api/rhythm?months=1").json() == {"months": []}


def test_a_late_nap_is_not_the_bedtime(client):
    c = client
    c.put("/api/profile", json={"timezone": "Europe/Ljubljana"})
    month = (datetime.now(TZ).date().replace(day=1) - timedelta(days=1)).replace(day=1)
    for d in range(3, 13):
        at = datetime.combine(month.replace(day=d), time(19, 10), tzinfo=TZ)
        add(c, "sleep", at, 40)
        add(c, "sleep", at + timedelta(hours=3), 200)
        add(c, "sleep", at + timedelta(hours=7), 200)  # woke up in the night
    (got,) = c.get("/api/rhythm").json()["months"]
    assert (got["bedtime"], got["wakeups"]) == (22 * 60 + 10, 1) and got["naps"] == pytest.approx(1, abs=0.1)


def test_photo_goes_along(steady):
    """The device decides whether to show it."""
    c = steady
    want(c, WANTED)
    likely(c, c.at(11, 50))
    assert all("photo" not in p for p in c.got)
    uid = upload(c, jpeg()).json()["uid"]
    child = c.get("/api/children").json()[0]
    r = c.put(f"/api/children/{child['id']}/photo", json={"media": uid})
    assert r.status_code == 200, r.text
    likely(c, c.at(17, 50))
    assert c.got and {p.get("photo") for p in c.got} == {r.json()["photo_url"]}
    c.post("/api/push/test", json={"endpoint": "https://push.example/1"})
    assert c.got[-1]["photo"] == r.json()["photo_url"]
