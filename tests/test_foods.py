"""Foods read from feedings, the move from milk to meals, sets of kinds for a
stage of life and pauses that end by themselves."""
from datetime import date, datetime, timedelta, timezone

import pytest

from test_kinds import born, days_ago, feed, kinds, log, on_today, switch


def foods(c):
    return {f["name"]: f for f in c.get("/api/foods").json()["foods"]}


def test_foods_come_from_feedings(client):
    c = client
    born(c, 10)
    feed(c, "puree", 20, food="carrots, Yogurt")
    last = feed(c, "meal", 1, food="Carrots; spinach", eaten="half")
    feed(c, "meal", 1, 2, food="spinach", eaten="none")
    feed(c, "formula", 1, 3, amount_ml=100)
    f = foods(c)
    assert set(f) == {"Carrots", "Yogurt", "spinach"}
    assert (f["Carrots"]["times"], f["Carrots"]["first"] < f["Carrots"]["last"]) == (2, True)
    assert (f["spinach"]["times"], f["spinach"]["refused"], f["spinach"]["first_event_id"]) == (1, 1, last["id"])
    assert (f["Yogurt"]["allergen_guess"], f["Yogurt"]["record_id"]) == ("milk", None)
    # corrected in the entry, gone here
    c.put(f"/api/events/{last['id']}", json={"data": {"entries": [{"timestamp": days_ago(1), "method": "meal", "food": "peas"}]}})
    assert foods(c)["spinach"]["times"] == 0 and "peas" in foods(c)


def test_what_health_knows_about_a_food(client):
    c = client
    feed(c, "meal", 3, food="omelette, rice, almond milk, peanut butter, butternut squash")
    rec = c.post("/api/health/records", json={"kind": "food", "name": "Rice", "data": {"reaction": "rash"}}).json()
    c.post("/api/health/records", json={"kind": "allergy", "name": "Egg"})
    f = foods(c)
    assert (f["rice"]["record_id"], f["rice"]["reaction"], f["rice"]["allergy"]) == (rec["id"], "rash", None)
    assert f["omelette"]["allergy"] == "Egg"
    assert [f[n]["allergen_guess"] for n in ("almond milk", "peanut butter", "butternut squash")] == ["nuts", "peanut", None]


def test_refused_is_no_meal(client):
    e = feed(client, "meal", food="soup", eaten="none")
    assert e["summary"] == "🍽️ Meal: soup (didn't want it)" and "meals" not in e["data"]


def test_food_statistics(client):
    c = client
    born(c, 12)
    assert c.get("/api/foods/stats").json()["months"] == []
    for d in range(5, 100, 5):
        feed(c, "formula", d, amount_ml=200)
        feed(c, "meal", d, 2, food="pasta", eaten="all")
        feed(c, "meal", d, 4, food="spinach", eaten="none" if d % 2 else "taste")
    feed(c, "meal", 2, food="kiwi")
    s = c.get("/api/foods/stats").json()
    assert s["total"] == 3 and len(s["weeks"]) == 12 and sum(w["new"] for w in s["weeks"]) == 1
    assert [f["name"] for f in s["favourites"]] == ["pasta"] and [f["name"] for f in s["left"]] == ["spinach"]
    assert [f["name"] for f in s["new"]] == ["kiwi"]
    assert len(s["months"]) >= 2
    m = s["months"][1]
    assert m["milk"] == 1 and 1 <= m["meals"] <= 2 and m["milk_ml"] == 200


def test_foods_written_down_long_ago(client):
    feed(client, "meal", 200, food="soup")
    s = client.get("/api/foods/stats").json()
    assert s["weeks"][-1]["foods"] == 1 and s["new"][0]["name"] == "soup"


def until(days):
    return (datetime.now(timezone.utc).date() + timedelta(days=days)).isoformat()


@pytest.fixture
def later(monkeypatch):
    """The same app some days from now."""

    def go(days):
        import app.api
        import app.children

        now = datetime.now(timezone.utc) + timedelta(days=days)
        monkeypatch.setattr(app.api, "_now", lambda: now)
        monkeypatch.setattr(app.children, "utcnow", lambda: now)

    return go


@pytest.mark.parametrize("key", ["diaper", "pumping"])  # one is the household's
def test_a_pause_ends_by_itself(client, later, key):
    c = client
    log(c, key, 1)
    assert c.put(f"/api/chore-types/{key}/meta", json={"enabled": False, "until": until(5)}).status_code == 200
    assert key not in on_today(c) and kinds(c)[key]["paused_until"] == until(5)
    later(4)
    assert key not in on_today(c)
    later(6)
    assert key in on_today(c) and not on_today(c)[key]["overdue"]
    assert (kinds(c)[key]["enabled"], kinds(c)[key]["paused_until"]) == (True, None)
    switch(c, key, False)  # without a day: until it is switched on
    assert key not in on_today(c)
    later(60)
    assert key not in on_today(c)


def test_pause_days(client):
    c = client
    for bad in (0, -3, 4000):
        assert c.put("/api/chore-types/diaper/meta", json={"enabled": False, "until": until(bad)}).status_code == 400
    assert "diaper" in on_today(c)
    c.put("/api/chore-types/diaper/meta", json={"enabled": False, "until": until(5)})
    switch(c, "diaper", True)
    switch(c, "diaper", False)
    assert kinds(c)["diaper"]["paused_until"] is None


def test_sets(client, later):
    c = client
    born(c, 26)
    sets = {p["key"]: p for p in c.get("/api/chore-types/presets").json()}
    assert [k for k, p in sets.items() if p["fits_age"]] == ["potty"]
    known = set(kinds(c))
    from app.relevance import PRESETS

    assert all(set(p["start"]) | set(p.get("pause", [])) | set(p.get("keep", [])) <= known for p in PRESETS)
    before = set(on_today(c))
    school = sets["school"]
    assert c.post("/api/chore-types/switch", json={"start": school["start"], "pause": school["pause"]}).status_code == 200
    after = set(on_today(c))
    assert after == before - set(school["pause"]) | set(school["start"]) and after != before
    again = {p["key"]: p for p in c.get("/api/chore-types/presets").json()}["school"]
    assert again["start"] == again["pause"] == []
    c.post("/api/chore-types/switch", json={"start": school["pause"], "pause": school["start"]})
    assert set(on_today(c)) == before
    order = [s["chore_type"] for s in c.get("/api/status").json()]
    holiday = {p["key"]: p for p in c.get("/api/chore-types/presets").json()}["break"]
    c.post("/api/chore-types/switch", json={"pause": holiday["pause"], "until": until(7)})
    assert set(on_today(c)) <= {"feeding", "diaper", "sleep", "pumping"}
    later(8)
    assert set(on_today(c)) == before
    c.post("/api/chore-types/switch", json={"start": holiday["pause"]})
    assert [s["chore_type"] for s in c.get("/api/status").json()] == order  # each where it was


def test_switching_refuses_nonsense(client):
    for body, code in (({"start": ["bath"], "pause": ["bath"]}, 400), ({"pause": ["nothing"]}, 404)):
        assert client.post("/api/chore-types/switch", json=body).status_code == code
