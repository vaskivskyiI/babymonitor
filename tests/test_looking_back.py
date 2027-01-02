import re
from datetime import date, datetime, timedelta, timezone

from tests.test_reminders import phone, record  # noqa: F401

UTC = timezone.utc


def last_monday():
    today = datetime.now(UTC).date()
    return today - timedelta(days=today.weekday() + 7)


def log(c, kind, day, hour=12, **data):
    at = datetime(day.year, day.month, day.day, hour, tzinfo=UTC).isoformat()
    r = c.post("/api/events", json={"chore_type": kind, "timestamp": at, "data": data})
    assert r.status_code == 200, r.text
    return r.json()


def test_week_summary(phone):
    c = phone
    monday = last_monday()
    c.put("/api/profile", json={"birth_date": (monday - timedelta(days=200)).isoformat(), "sex": "girl", "timezone": "UTC"})
    log(c, "weight", monday - timedelta(days=6), weight_g=7000)
    log(c, "weight", monday + timedelta(days=2), weight_g=7120)
    log(c, "head", monday + timedelta(days=2), head_cm=43.5)
    for i, hours in ((0, 10), (1, 12), (-3, 9)):
        start = datetime.combine(monday + timedelta(days=i), datetime.min.time(), tzinfo=UTC)
        c.post("/api/events", json={"chore_type": "sleep", "timestamp": start.isoformat(),
                                    "data": {"ended_at": (start + timedelta(hours=hours)).isoformat()}})
    c.post("/api/moments", json={"kind": "milestone", "title": "Clapped", "date": (monday + timedelta(days=3)).isoformat()})
    s = c.get("/api/week").json()
    assert (s["from"], s["complete"], s["moments"]) == (monday.isoformat(), True, 1)
    sleep = next(x for x in s["tracked"] if x["key"] == "sleep")
    # over the two days that were logged, not seven
    assert sleep["days_logged"] == 2 and sleep["metrics"][0]["value"] == 660 and sleep["metrics"][0]["before"] == 540
    weight, head = s["growth"]
    assert weight["change"] == 120 and 0 < weight["percentile"] < 100
    assert head["change"] is None and 0 < head["percentile"] < 100
    assert c.get(f"/api/week?monday={monday + timedelta(days=5)}").json() == s
    assert c.get(f"/api/week?monday={monday + timedelta(days=30)}").status_code == 400

    nine = datetime.combine(monday + timedelta(days=7), datetime.min.time(), tzinfo=UTC) + timedelta(hours=9)
    assert [x for x in c.run(nine - timedelta(minutes=1)) if "📊" in x[0]] == []
    (sent,) = [x for x in c.run(nine + timedelta(minutes=1)) if "📊" in x[0]]
    assert "11 h 0 min a day" in sent[1] and "7.12 kg (+120 g)" in sent[1] and "Clapped" in sent[1]
    assert c.got[0]["quiet"] and c.got[0]["url"].endswith("#stats")


def test_no_summary_of_an_empty_week(phone):
    monday = last_monday() + timedelta(days=7)
    assert phone.run(datetime(monday.year, monday.month, monday.day, 9, 5, tzinfo=UTC)) == []


def test_memories(phone):
    c = phone
    c.put("/api/profile", json={"timezone": "UTC"})
    add = lambda **b: c.post("/api/moments", json={"kind": "memory", **b}).status_code  # noqa: E731
    assert add(title="At the sea", date="2024-06-10") == 200
    add(title="Zoo", date="2023-06-10", favorite=True)
    add(title="This month only", date="2022-06-10", date_precision="month")
    add(title="Other day", date="2024-06-11")
    at = datetime(2026, 6, 10, 10, 1, tzinfo=UTC)
    (sent,) = c.run(at)
    assert sent == ("💭 3 years ago today", "Zoo · and 1 more")
    assert c.run(at.replace(hour=9)) == [] and c.run(at.replace(hour=17)) == []
    # a 29 February is remembered on the 28th in other years
    add(title="Leap", date="2024-02-29")
    assert c.run(datetime(2026, 2, 28, 11, tzinfo=UTC))[0][1] == "Leap"
    assert c.run(datetime(2028, 2, 28, 11, tzinfo=UTC)) == []


def test_appointments(phone):
    c = phone
    c.put("/api/profile", json={"timezone": "Europe/Ljubljana"})
    day = datetime.now(UTC).date() + timedelta(days=10)
    a = record(c, kind="appointment", name="Check-up", date=day.isoformat(),
               data={"time": "14:30", "place": "Clinic", "questions": "Sleep?\n\nTeeth?" + "x" * 400})
    from zoneinfo import ZoneInfo

    local = lambda d, h, m: datetime(d.year, d.month, d.day, h, m, tzinfo=ZoneInfo("Europe/Ljubljana"))  # noqa: E731
    (eve,) = c.run(local(day - timedelta(days=1), 18, 1))
    assert eve == ("🩺 Check-up", "Tomorrow at 14:30 · Clinic · 2 questions to ask")
    assert c.run(local(day, 12, 29)) == []
    (soon,) = c.run(local(day, 12, 31))
    assert soon[1].startswith("Today at 14:30")
    c.put(f"/api/health/records/{a['id']}", json={"data": {**a["data"], "done": True}})
    assert c.run(local(day, 12, 35)) == []
    bad = c.post("/api/health/records", json={"kind": "appointment", "name": "x", "data": {"time": "25:00"}})
    assert bad.status_code == 400


def test_food_and_allergies(client):
    c = client
    f = record(c, kind="food", name="Egg", data={"allergen": "egg", "liked": "so-so", "reaction": "rash"})
    record(c, kind="allergy", name="Egg", data={"severity": "mild", "reaction": "rash", "what_to_do": "call\nthe doctor"})
    assert f["data"]["allergen"] == "egg"
    for body in ({"data": {"allergen": "stone"}}, {"date": "2999-01-01"}):
        assert c.post("/api/health/records", json={"kind": "food", "name": "x", **body}).status_code == 400


def test_siblings(client):
    c = client
    c.put("/api/profile", json={"name": "Ann", "birth_date": "2022-01-01", "birth_weight_g": 3300})
    other = c.post("/api/children", json={"name": "Ben", "birth_date": "2024-01-01"}).json()["id"]
    c.post("/api/children", json={"name": "No date"})
    log(c, "height", date(2022, 7, 1), height_cm=66)
    c.post("/api/moments", json={"catalog_key": "tooth_first", "date": "2022-07-02"})
    c.post("/api/moments", json={"catalog_key": "tooth_first", "date": "2024-06-01"}, headers={"X-Child": str(other)})
    ann, ben = c.get("/api/siblings").json()["children"]
    assert ann["growth"]["weight"] == [{"age": 0, "value": 3300}] and ann["growth"]["height"] == [{"age": 181, "value": 66}]
    assert (ann["milestones"]["tooth_first"]["age"], ben["milestones"]["tooth_first"]["age"]) == (182, 152)
    assert ben["growth"]["height"] == []


def test_sent_twice_is_recorded_once(client):
    c = client
    body = {"chore_type": "diaper", "data": {"pee": True}, "client_uid": "a" * 32}
    first, second = c.post("/api/events", json=body).json(), c.post("/api/events", json=body).json()
    assert first["id"] == second["id"] and len(c.get("/api/events").json()) == 1
    med = record(c, kind="medicine", name="Syrup", data={"every_hours": 6})
    dose = {"kind": "dose", "parent_uid": med["uid"], "uid": "b" * 32}
    assert record(c, **dose)["id"] == record(c, **dose)["id"]  # not "too soon" after itself
    assert c.post("/api/events", json={**body, "client_uid": "x"}).status_code == 422


def test_head_circumference_curve():
    from app.reference_ranges import reference_range

    ref = reference_range("head", "head_cm", 365, "boy")
    assert (ref["min"], ref["mid"], ref["max"]) == (43.5, 46.1, 48.6)


def test_old_database_gets_the_new_column(make_app):
    import sqlite3

    c = make_app("one")
    c.post("/api/events", json={"chore_type": "diaper", "data": {"pee": True}})
    path = c.folder / "babymonitor.db"
    c.__exit__(None, None, None)

    def old(db):
        src, dest = sqlite3.connect(path), sqlite3.connect(db)
        src.backup(dest)
        src.close()
        (sql,) = dest.execute("SELECT sql FROM sqlite_master WHERE name='events' AND type='table'").fetchone()
        cols = [r[1] for r in dest.execute("PRAGMA table_info(events)") if r[1] != "client_uid"]
        sql = re.sub(r",\s*UNIQUE \(client_uid\)", "", re.sub(r"client_uid VARCHAR\(32\),?\s*", "", sql))
        dest.executescript(
            f"ALTER TABLE events RENAME TO e_old; {sql}; INSERT INTO events ({','.join(cols)}) SELECT {','.join(cols)} FROM e_old; DROP TABLE e_old;"
        )
        assert "client_uid" not in {r[1] for r in dest.execute("PRAGMA table_info(events)")}
        dest.commit()
        dest.close()

    c2 = make_app("two", prepare=old, sign_in=False)
    assert c2.post("/api/auth/login", json={"username": "tester", "password": "test-pass-1"}).status_code == 200
    body = {"chore_type": "diaper", "data": {"pee": True}, "client_uid": "c" * 32}
    assert c2.post("/api/events", json=body).json()["id"] == c2.post("/api/events", json=body).json()["id"]
    assert len(c2.get("/api/events").json()) == 2


def test_months_added_up(phone):
    c = phone
    c.put("/api/profile", json={"birth_date": "2024-01-20", "timezone": "Europe/Ljubljana"})
    log(c, "water", date(2024, 2, 10), amount_ml=30)
    log(c, "water", date(2024, 2, 19), amount_ml=20)
    log(c, "water", date(2024, 2, 20), amount_ml=5)
    log(c, "water", date(2024, 2, 29), hour=23, amount_ml=40)  # already March there
    assert c.get("/api/totals/months?key=water").json() == [
        {"month": "2024-02", "count": 3, "sums": {"amount_ml": 55}}, {"month": "2024-03", "count": 1, "sums": {"amount_ml": 40}},
    ]
    assert [(x["month"], x["count"]) for x in c.get("/api/totals/months?key=water&by=age").json()] == [(0, 2), (1, 2)]
    assert c.get("/api/totals/months?key=weight").status_code == 400
    assert c.get("/api/totals/months?key=nothing").status_code == 404


def test_month_summary(phone):
    c = phone
    c.put("/api/profile", json={"timezone": "UTC"})
    log(c, "water", date(2026, 2, 3), amount_ml=100)
    log(c, "water", date(2026, 3, 3), amount_ml=150)
    log(c, "diaper", date(2026, 3, 4), pee=True)
    for title in ("Clapped", "Waved", "Stood", "Walked"):
        c.post("/api/moments", json={"kind": "milestone", "title": title, "date": "2026-03-10"})
    c.post("/api/moments", json={"kind": "health", "title": "Private", "date": "2026-03-11"})
    c.post("/api/moments", json={"kind": "memory", "title": "April", "date": "2026-04-01"})
    s = c.get("/api/month?month=2026-03").json()
    assert (s["complete"], s["moments"], len(s["milestones"]), s["before"]) == (True, 4, 4, ["2026-02-01", "2026-02-28"])
    assert s["totals_before"][0]["sums"] == {"amount_ml": 100}
    for bad, code in (("2026-13", 422), ("2999-01", 400), ("0001-01", 400)):
        assert c.get(f"/api/month?month={bad}").status_code == code

    at = datetime(2026, 4, 1, 9, 31, tzinfo=UTC)
    (sent,) = [x for x in c.run(at) if "📅" in x[0]]
    assert sent == ("📅 Your March", "⭐ Clapped · ⭐ Waved · ⭐ Stood +1 · 🧷 1 diaper · 📖 4 moments")
    assert c.got[0]["url"].endswith("#story/month/2026-03") and c.got[0]["quiet"]
    assert [x for x in c.run(at.replace(day=2)) if "📅" in x[0]] == []
    assert [x for x in c.run(datetime(2026, 6, 1, 9, 31, tzinfo=UTC)) if "📅" in x[0]] == []  # nothing in May
