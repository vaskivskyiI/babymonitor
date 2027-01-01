from datetime import date, timedelta

from fastapi.testclient import TestClient


def unfold(r):
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("text/calendar")
    assert all(len(line) <= 75 for line in r.content.split(b"\r\n"))
    return r.content.decode().replace("\r\n ", "").split("\r\n")


def record(c, kind, name, day, **data):
    r = c.post("/api/health/records", json={"kind": kind, "name": name, "date": str(day), "data": data})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_events(client):
    c = client
    c.put("/api/profile", json={"name": "Mia", "timezone": "Europe/Ljubljana"})
    visit = record(c, "appointment", "Check-up, 9 months; eyes", "2027-07-05", time="09:30", place="Main St 1, Ljubljana", questions="private?")
    lines = unfold(c.get(f"/api/calendar/{visit}.ics"))
    assert "DTSTART:20270705T073000Z" in lines and "DTEND:20270705T083000Z" in lines  # summer time
    assert "SUMMARY:🩺 Mia: Check-up\\, 9 months\\; eyes" in lines and "LOCATION:Main St 1\\, Ljubljana" in lines
    assert "private" not in "".join(lines)
    dose = record(c, "vaccine", "Шестивалентна вакцина " * 6, "2027-12-31", planned=True, dose_no=2)
    lines = unfold(c.get(f"/api/calendar/{dose}.ics?lang=uk"))
    assert "DTSTART;VALUE=DATE:20271231" in lines and "DTEND;VALUE=DATE:20280101" in lines
    assert any(line.startswith("SUMMARY:") and line.endswith("· доза 2") for line in lines)
    given = record(c, "vaccine", "BCG", date.today() - timedelta(days=1))
    assert c.get(f"/api/calendar/{given}.ics").status_code == 404


def test_feed(client):
    c = client
    soon = date.today() + timedelta(days=9)
    visit = record(c, "appointment", "Dentist", soon)
    record(c, "vaccine", "MMR", soon, planned=True)
    record(c, "vaccine", "BCG", date.today())
    record(c, "appointment", "Long ago", date.today() - timedelta(days=500))
    path = c.post("/api/auth/calendar").json()["path"]
    app = TestClient(c.app)  # a calendar app: no cookie, no header
    lines = unfold(app.get(path))
    assert [x for x in lines if x.startswith("SUMMARY")] == ["SUMMARY:🩺 Dentist", "SUMMARY:💉 MMR"]
    before = [x for x in lines if x.startswith("UID")]
    c.put(f"/api/health/records/{visit}", json={"date": str(soon + timedelta(days=1))})
    assert set(x for x in unfold(app.get(path)) if x.startswith("UID")) == set(before)  # moved, not added again
    # the link opens nothing else, and nothing else opens the feed
    token = path.removeprefix("/calendar/").removesuffix(".ics")
    assert app.get("/api/health", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    assert app.get("/api/health", cookies={"mychild_session": token}).status_code == 401
    assert app.get(f"/api/calendar/{visit}.ics", cookies={}).status_code == 401
    key = c.post("/api/auth/keys", json={"name": "x"}).json()["key"]
    for wrong in (key, "x", token[:-1]):
        assert app.get(f"/calendar/{wrong}.ics").status_code == 404
    row = next(t for t in c.get("/api/auth/tokens").json() if t["kind"] == "calendar")
    c.delete(f"/api/auth/tokens/{row['id']}")
    assert app.get(path).status_code == 404
