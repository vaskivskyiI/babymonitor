import sqlite3
from datetime import date, datetime, timedelta, timezone

from fastapi.testclient import TestClient

from tests.test_calendar import unfold
from tests.test_reminders import phone  # noqa: F401

UTC = timezone.utc


def md(day):
    return day.strftime("%m-%d")


def moment(c, child=None, **body):
    r = c.post("/api/moments", json={"kind": "memory", **body}, headers={"X-Child": str(child)} if child else {})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_suggested_every_year(client):
    c = client
    c.put("/api/profile", json={"timezone": "UTC", "birth_date": "2024-02-10"})
    today = datetime.now(UTC).date()
    t = c.post("/api/traditions", json={"name": " Name day ", "day": md(today)}).json()
    assert (t["name"], t["date"]) == ("Name day", str(today))
    get = lambda: c.get("/api/traditions").json()["traditions"]  # noqa: E731
    m = moment(c, title="Cake", occasion=t["occasion"])
    assert get()[0]["date"][:4] == str(today.year + 1)
    c.put(f"/api/moments/{m}", json={"occasion": None})
    assert get()[0]["date"] == str(today)
    for bad in ({"day": "02-30"}, {"day": "13-01"}, {"name": " "}, {"child_id": 99}):
        assert c.post("/api/traditions", json={"name": "x", "day": "01-01", **bad}).status_code in (400, 404)
    assert c.post("/api/moments", json={"title": "x", "occasion": "nonsense"}).status_code == 422
    # one child's own isn't the other's; deleting keeps what was recorded
    ben = c.post("/api/children", json={"name": "Ben"}).json()["id"]
    c.put(f"/api/traditions/{t['id']}", json={"name": "Name day", "day": md(today), "child_id": ben})
    assert get() == [] and len(c.get("/api/traditions", headers={"X-Child": str(ben)}).json()["traditions"]) == 1
    assert c.delete(f"/api/children/{ben}").status_code == 200
    assert c.put(f"/api/traditions/{t['id']}", json={"name": "x", "day": "01-01"}).status_code == 404
    assert len(c.get("/api/moments").json()) == 1


def test_year_by_year(client):
    c = client
    c.put("/api/profile", json={"timezone": "UTC", "birth_date": "2024-02-10"})
    t = c.post("/api/traditions", json={"name": "Moving day", "day": "02-29"}).json()
    eve = moment(c, title="Tree", date="2024-12-24")
    jan = moment(c, title="Carols", date="2026-01-07")  # Christmas 2025
    nye = moment(c, title="Midnight", date="2025-12-31")
    party = moment(c, kind="celebration", title="Party", date="2025-02-15")
    told = moment(c, title="Late party", date="2026-03-10", occasion="birthday")
    moment(c, title="Nothing special", date="2026-02-15")
    moment(c, title="Some December", date="2025-12-25", date_precision="month")
    moved = moment(c, title="Flat", date="2025-02-28")
    got = {x["key"]: x for x in c.get("/api/years").json()}
    ids = lambda key: {y["year"]: y["moments"] for y in got[key]["years"] if y["moments"]}  # noqa: E731
    assert ids("christmas") == {2024: [eve], 2025: [jan]}
    assert ids("new_year") == {2026: [nye]}
    assert ids("birthday") == {2025: [party], 2026: [told]}
    assert ids(t["occasion"]) == {2025: [moved]}
    assert [y["year"] for y in got["new_year"]["years"]][0] == 2025  # none before the birth
    assert got["birthday"]["years"][0]["year"] == 2024
    assert (got["christmas"]["milestone"], got["christmas"]["milestone_year"], got["birthday"]["milestone_year"]) == ("first_christmas", 2024, 2025)
    first = c.post("/api/moments", json={"catalog_key": "first_christmas", "date": "2024-12-28"}).json()["id"]
    got = {x["key"]: x for x in c.get("/api/years").json()}
    assert ids("christmas")[2024] == [eve, first] and got["christmas"]["milestone"] is None


def test_first_holidays(make_app):
    make_app(sign_in=False)
    from app.occasions import first_holidays

    got = lambda b: [(x["milestone"], str(x["date"])) for x in first_holidays(date.fromisoformat(b))]  # noqa: E731
    assert got("2026-02-10") == [
        ("first_new_year", "2027-01-01"), ("first_christmas", "2026-12-25"), ("first_st_nicholas", "2026-12-06"),
        ("first_carnival", "2026-02-17"), ("first_easter", "2026-04-05"), ("first_easter", "2026-04-12"), ("first_halloween", "2026-10-31"),
    ]
    assert ("first_easter", "2025-04-20") in got("2025-01-01") and len(got("2025-01-01")) == 6  # the same day for both
    assert ("first_new_year", "2028-01-01") in got("2027-01-02")  # a day late


def test_in_the_calendar(client):
    c = client
    today = datetime.now(UTC).date()
    birth = today - timedelta(days=100)
    c.put("/api/profile", json={"name": "Mia", "birth_date": str(birth), "timezone": "UTC"})
    c.post("/api/traditions", json={"name": "Moving day; home", "icon": "🏠", "day": md(today + timedelta(days=20))})
    c.put("/api/milestones/first_halloween/hidden", json={"hidden": True})
    path = c.post("/api/auth/calendar").json()["path"]
    app = TestClient(c.app)
    lines = unfold(app.get(path))
    names = [x[8:] for x in lines if x.startswith("SUMMARY")]
    assert "👶 Mia: 1 month old" in names and "👶 Mia: 11 months old" in names and "👶 Mia: 12 months old" not in names
    assert names.count("🎂 Mia: 1 year old") == 1 and names.count("🏠 Moving day\\; home") >= 2
    assert sum("First Christmas" in x for x in names) == 1 and not any("Halloween" in x for x in names)
    uids = [x for x in lines if x.startswith("UID")]
    assert len(set(uids)) == len(uids) and unfold(app.get(path)) == lines
    assert "🎂 Mia: 1 рік" in "".join(unfold(app.get(path + "?lang=uk")))
    assert not any(x.startswith("SUMMARY") for x in unfold(app.get(path + "?only=health")))


def test_told_a_week_before(phone):  # noqa: F811
    c = phone
    c.put("/api/profile", json={"name": "Ann", "birth_date": "2026-02-10", "timezone": "UTC"})
    ben = c.post("/api/children", json={"name": "Ben", "birth_date": "2020-01-01"}).json()["id"]
    c.post("/api/traditions", json={"name": "Moving day", "icon": "🏠", "day": "06-10"})
    c.post("/api/traditions", json={"name": "Name day", "day": "06-10", "child_id": ben})
    at = lambda m, d, h=11: datetime(2026, m, d, h, 1, tzinfo=UTC)  # noqa: E731
    assert c.run(at(3, 29, 10)) == []
    assert c.run(at(3, 29)) == [("🐣 First Easter (Western) · Ann", "In a week: Sunday, April 5")]
    # the family's is said once, not for each child
    assert sorted(c.run(at(6, 3))) == [("🎉 Name day · Ben", "In a week: Wednesday, June 10"), ("🏠 Moving day", "In a week: Wednesday, June 10")]
    c.post("/api/moments", json={"catalog_key": "first_halloween", "date": "2026-06-01"})
    assert c.run(at(10, 24)) == []


def test_backup_and_old_database(make_app):
    c = make_app("one")
    c.put("/api/profile", json={"name": "Mia", "birth_date": "2024-02-10"})
    child = c.get("/api/children").json()[0]["id"]
    t = c.post("/api/traditions", json={"name": "Name day", "day": "03-01", "child_id": child, "photo_idea": "by the tree"}).json()
    moment(c, title="Cake", occasion=t["occasion"], date="2026-03-01")
    data = c.get("/api/backup").content
    c2 = make_app("two")
    for _ in range(2):
        r = c2.post("/api/import", content=data, headers={"X-Filename": "b.zip"})
        assert r.status_code == 200, r.text
    (again,) = c2.get("/api/traditions").json()["traditions"]
    assert again["photo_idea"] == "by the tree"
    assert again["occasion"] == t["occasion"] and c2.get("/api/moments").json()[0]["occasion"] == t["occasion"]
    c2.__exit__(None, None, None)

    def before_photos(db):
        src, dest = sqlite3.connect(c2.folder / "babymonitor.db"), sqlite3.connect(db)
        src.backup(dest)
        src.close()
        dest.execute("ALTER TABLE traditions DROP COLUMN photo_idea")
        dest.close()

    c4 = make_app("four", prepare=before_photos, sign_in=False)
    c4.post("/api/auth/login", json={"username": "tester", "password": "test-pass-1"})
    (kept,) = c4.get("/api/traditions").json()["traditions"]
    assert kept["name"] == "Name day" and kept["photo_idea"] is None
    c4.__exit__(None, None, None)

    def old(db):
        src, dest = sqlite3.connect(c2.folder / "babymonitor.db"), sqlite3.connect(db)
        src.backup(dest)
        src.close()
        dest.executescript("ALTER TABLE moments DROP COLUMN occasion; DROP TABLE traditions;")
        dest.close()

    c3 = make_app("three", prepare=old, sign_in=False)
    c3.post("/api/auth/login", json={"username": "tester", "password": "test-pass-1"})
    assert c3.get("/api/moments").json()[0]["title"] == "Cake" and c3.get("/api/traditions").json()["traditions"] == []


def test_moving_dates(make_app):
    make_app(sign_in=False)
    import pytest

    from app.occasions import day_in

    for rule, year, day in (
        ("05-2-7", 2026, "2026-05-10"), ("05-2-7", 2027, "2027-05-09"), ("05-5-1", 2027, "2027-05-31"), ("02-5-7", 2027, "2027-02-28"),
        ("easter+39", 2026, "2026-05-14"), ("pascha-7", 2027, "2027-04-25"), ("02-29", 2027, "2027-02-28"), ("02-29", 2028, "2028-02-29"),
    ):
        assert str(day_in(rule, year)) == day, rule
    assert day_in("birthday", 2027) is None and str(day_in("birthday", 2027, date(2024, 2, 29))) == "2027-02-28"
    for bad in ("13-01", "02-30", "00-2-7", "05-6-1", "05-1-8", "easter39", "xmas"):
        with pytest.raises(ValueError):
            day_in(bad, 2026)


def test_yearly_photo(phone):  # noqa: F811
    c = phone
    c.put("/api/profile", json={"name": "Ann", "birth_date": "2023-06-10", "timezone": "UTC"})
    ben = c.post("/api/children", json={"name": "Ben"}).json()["id"]  # no birth date
    t = c.post("/api/traditions", json={"name": "Chair photo", "icon": "📸", "day": "birthday", "photo_idea": " On the blue chair "}).json()
    assert t["photo_idea"] == "On the blue chair" and t["date"][5:] == "06-10"
    assert c.get("/api/traditions", headers={"X-Child": str(ben)}).json()["traditions"][0]["date"] is None
    assert t["occasion"] not in {x["key"] for x in c.get("/api/years", headers={"X-Child": str(ben)}).json()}
    cake = moment(c, title="Cake", date="2025-06-10")
    chair = moment(c, title="Chair", date="2025-06-10", occasion=t["occasion"])
    got = {x["key"]: x for x in c.get("/api/years").json()}
    series = {y["year"]: y["moments"] for y in got[t["occasion"]]["years"]}
    assert series[2025] == [chair] and series[2024] == [] and got[t["occasion"]]["idea"]  # only what is meant for it
    assert next(y for y in got["birthday"]["years"] if y["year"] == 2025)["moments"] == [cake, chair]
    (sent,) = c.run(datetime(2027, 6, 3, 11, 1, tzinfo=UTC))
    assert sent == ("📸 Chair photo · Ann", "In a week: Thursday, June 10 · 📸 On the blue chair")
    names = [x for x in unfold(c.get(c.post("/api/auth/calendar").json()["path"])) if "Chair photo" in x]
    assert names and set(names) == {"SUMMARY:📸 Ann: Chair photo"}
