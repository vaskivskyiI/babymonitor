"""What was made fast has to stay correct: paging, searching, the files the
browser may keep, and the sums that are remembered between requests."""
from datetime import datetime, timedelta, timezone

from app.web import asset_version


def log(client, kind="water", days_ago=0.0, **more):
    at = datetime.now(timezone.utc) - timedelta(days=days_ago)
    body = {"chore_type": kind, "timestamp": at.isoformat(), "data": {}, **more}
    res = client.post("/api/events", json=body)
    assert res.status_code == 200, res.text
    return res.json()


def ids(client, query=""):
    res = client.get(f"/api/events{query}")
    assert res.status_code == 200, res.text
    return [e["id"] for e in res.json()]


def test_pages_join_without_gaps_or_repeats(client):
    at = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    for _ in range(5):  # all at the same moment: the hard case
        log(client, timestamp=at)
    for d in range(4):
        log(client, days_ago=d + 2)
    everything = ids(client)
    seen, after = [], ""
    while page := ids(client, f"?limit=2{after}"):
        seen += page
        after = f"&before_id={page[-1]}"
    assert seen == everything and len(seen) == 9
    assert client.get("/api/events?before_id=999999").status_code == 404


def test_history_filters(client):
    someone = client.post("/api/people", json={"name": "Somebody"}).json()["id"]
    a = log(client, notes="Перша ПРОГУЛЯНКА 100%", person_id=someone)["id"]
    b = log(client, "bath", 1, data={"notes": "warm Water"})["id"]
    c = log(client, "diaper", 2)["id"]
    assert ids(client, "?chore_type=water,bath") == [a, b]
    assert ids(client, f"?person_id={someone}") == [a]
    assert set(ids(client, "?person_id=0")) == {b, c}
    assert ids(client, "?q=прогулянка") == [a]
    assert ids(client, "?q=WARM") == [b]
    assert ids(client, "?q=%25") == [a]  # a percent sign is just a character
    assert ids(client, "?q=nothing") == []


def scores(client, period):
    return client.get("/api/competition").json()


def test_remembered_sums_follow_changes_to_old_entries(client):
    someone = client.post("/api/people", json={"name": "Somebody"}).json()["id"]
    other = client.post("/api/people", json={"name": "Other"}).json()["id"]
    log(client, "diaper", 60, person_id=someone)
    log(client, "diaper", 60, person_id=other)
    first = client.get("/api/competition").json()
    story = client.get("/api/story").json()
    assert client.get("/api/competition").json() == first
    assert client.get("/api/story").json() == story

    old = log(client, "diaper", 60, person_id=someone)
    assert client.get("/api/competition").json() != first
    client.put(f"/api/events/{old['id']}", json={"person_id": other})
    moved = client.get("/api/competition").json()
    assert client.delete(f"/api/events/{old['id']}").status_code == 200
    assert client.get("/api/competition").json() == first != moved
    assert client.get("/api/story").json() == story


def test_settings_are_fresh_after_saving(client):
    for name in ("Ann", "Ben"):
        profile = client.get("/api/profile").json()
        client.put("/api/profile", json={**profile, "name": name})
        assert client.get("/api/profile").json()["name"] == name


def test_answers_are_packed_and_files_kept(client):
    for d in range(30):
        log(client, days_ago=d)
    res = client.get("/api/events", headers={"Accept-Encoding": "gzip"})
    assert res.headers["content-encoding"] == "gzip" and len(res.json()) == 30
    assert "content-encoding" not in client.get("/api/events", headers={"Accept-Encoding": "identity"}).headers

    version = asset_version()
    page = client.get("/")
    assert page.headers["cache-control"] == "no-cache" and f"app.js?v={version}" in page.text
    assert "immutable" in client.get(f"/static/app.js?v={version}").headers["cache-control"]
    assert "immutable" not in client.get("/static/app.js").headers.get("cache-control", "")
    worker = client.get("/sw.js").text
    assert version in worker and "{{" not in worker


def test_every_script_is_kept_for_offline_use(client):
    """A file missing from the worker's list would break the app offline."""
    import re

    page = client.get("/").text
    worker = client.get("/sw.js").text
    for name in re.findall(r'/static/([\w.-]+)\?v=', page):
        assert f'"{name}"' in worker, name
