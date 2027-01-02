"""Kinds of entries that are started and paused, suggestions by age and use,
buttons that follow use, and feeding from milk to family meals."""
from datetime import date, datetime, timedelta, timezone


def days_ago(n, hour=0):
    return (datetime.now(timezone.utc) - timedelta(days=n, hours=hour)).isoformat()


def born(c, months):
    day = date.today() - timedelta(days=round(months * 30.44))
    c.put("/api/profile", json={"name": "Mia", "birth_date": day.isoformat()})


def log(c, kind, ago=0.0, hour=0, **data):
    r = c.post("/api/events", json={"chore_type": kind, "timestamp": days_ago(ago, hour), "data": data})
    assert r.status_code == 200, r.text
    return r.json()


def feed(c, method, ago=0.0, hour=0, **more):
    return log(c, "feeding", entries=[{"timestamp": days_ago(ago, hour), "method": method, **more}])


def kinds(c):
    return {ct["key"]: ct for ct in c.get("/api/chore-types?include_disabled=true").json()}


def switch(c, key, on):
    assert c.put(f"/api/chore-types/{key}/meta", json={"enabled": on}).status_code == 200


def on_today(c):
    return {s["chore_type"]: s for s in c.get("/api/status").json()}


def shown(c, key="feeding"):
    return [a["label"].split(" ", 1)[1] for a in kinds(c)[key]["quick_actions"] if a["shown"]]


def test_pausing_keeps_what_was_recorded(client):
    c = client
    c.post("/api/people", json={"name": "Ann"})
    for d in range(40, 50):
        log(c, "diaper", d, pee=True)
    switch(c, "diaper", False)
    assert "diaper" not in on_today(c)
    assert len(c.get("/api/events?chore_type=diaper").json()) == 10
    stats = c.get("/api/stats/diaper?days=7&forecast_days=30").json()
    last = datetime.fromisoformat(days_ago(40)).date().isoformat()
    assert stats["paused_since"] == stats["days"][-1]["date"] == last and stats["total_events"] >= 7
    assert not stats["forecast"]
    board = next(t for t in c.get("/api/competition").json()["chore_types"] if t["key"] == "diaper")
    assert board["paused"]
    monday = (date.today() - timedelta(days=45)).isoformat()
    assert "diaper" in [t["key"] for t in c.get(f"/api/week?monday={monday}").json()["tracked"]]
    ct = kinds(c)["diaper"]
    assert (ct["enabled"], ct["records"]) == (False, 10)


def test_nothing_is_overdue_after_a_pause(client):
    log(client, "diaper", 30, pee=True)
    assert on_today(client)["diaper"]["overdue"]
    switch(client, "diaper", False)
    switch(client, "diaper", True)
    assert on_today(client)["diaper"]["next_due"] is None
    log(client, "diaper", pee=True)
    assert on_today(client)["diaper"]["next_due"]


def test_new_kinds_wait_until_started(client):
    before = set(on_today(client))
    assert "potty" not in before and "feeding" in before
    assert not kinds(client)["potty"]["enabled"]
    switch(client, "potty", True)
    assert set(on_today(client)) == before | {"potty"}
    switch(client, "mood", True)
    assert [ct["key"] for ct in client.get("/api/chore-types").json()][-2:] == ["potty", "mood"]  # not above the usual ones
    log(client, "potty", accident=True)
    assert on_today(client)["potty"]["last_event"]["summary"] == "👖 Accident"


def test_every_button_records_what_it_says(client):
    for key, ct in kinds(client).items():
        if ct["is_builtin"] and key not in ("feeding", "pumping"):
            switch(client, key, True)
            for a in ct["quick_actions"]:
                e = log(client, key, **a["data"])
                assert e["summary"].strip(), key
                if ct["group"] not in ("food",) and not ct["ranked_actions"] and key not in ("diaper", "bath", "probiotic"):
                    assert e["summary"] == a["label"]


def test_first_birth_date_chooses_the_kinds(client):
    born(client, 1)
    on = on_today(client)
    assert {"feeding", "diaper", "sleep", "weight"} <= set(on) and "water" not in on
    log(client, "diaper", pee=True)
    born(client, 60)  # a correction later changes nothing by itself
    assert "diaper" in on_today(client)


def test_suggestions(client):
    c = client
    born(c, 24)
    log(c, "diaper", 30, pee=True)
    log(c, "sleep", 1, ended_at=days_ago(0.9))
    ks = kinds(c)
    assert ks["diaper"]["hint"] == {"do": "pause", "why": "idle", "days": 30}
    assert ks["feeding"]["hint"] == {"do": "pause", "why": "never"}
    assert ks["sleep"]["hint"] is None
    start = [k for k, ct in ks.items() if (ct["hint"] or {}).get("do") == "start"]
    assert len(start) == 2
    for key, do in [(start[0], "start"), ("diaper", "pause")]:
        assert c.put(f"/api/chore-types/{key}/hint", json={"do": do}).status_code == 200
        assert kinds(c)[key]["hint"] is None
    # a fresh start gets its time before it is questioned again
    switch(c, "feeding", False)
    switch(c, "feeding", True)
    assert kinds(c)["feeding"]["hint"] is None


def test_buttons_follow_use(client):
    c = client
    born(c, 3)
    assert shown(c) == ["Breast", "Formula", "Pumped"]  # usual at this age
    for d in range(10, 25):
        feed(c, "breast_left", d)
        feed(c, "formula", d, 3, amount_ml=90)
    assert shown(c) == ["Breast", "Formula"]  # pumped was never used
    for d in range(0, 5):
        feed(c, "formula", d, amount_ml=90)
    assert shown(c) == ["Breast", "Formula"]
    buttons = {a["match_value"]: a["key"] for a in kinds(c)["feeding"]["quick_actions"]}
    c.put("/api/chore-types/feeding/buttons", json={"key": buttons["pumped"], "show": "always"})
    c.put("/api/chore-types/feeding/buttons", json={"key": buttons["breast"], "show": "never"})
    assert shown(c) == ["Formula", "Pumped"]
    c.put("/api/chore-types/feeding/buttons", json={"key": buttons["breast"], "show": "auto"})
    assert "Breast" in shown(c)
    own = {"label": "🍼 Bottle 120", "mode": "absolute", "match_field": "method", "match_value": "milk", "target_field": "amount_ml", "value": 120}
    assert c.post("/api/chore-types/feeding/quick-actions", json=own).status_code == 200
    assert "Bottle 120" in shown(c)


def test_nursing_on_one_side_keeps_the_breast_button(client):
    born(client, 3)
    for d in range(0, 30):
        feed(client, "breast_left", d)
    assert shown(client) == ["Breast"]


def test_from_milk_to_meals(client):
    c = client
    born(c, 7)
    for d in range(1, 30):
        feed(c, "formula", d, amount_ml=180)
    assert shown(c) == ["Formula", "Purée"]  # first foods are offered at their age
    born(c, 20)
    for d in range(0, 30):
        feed(c, "meal", d, 1, food="pasta, Carrots", eaten="half", amount_g=120)
    log(c, "feeding", entries=[
        {"timestamp": days_ago(0), "method": "puree", "food": "carrots"},
        {"timestamp": days_ago(0), "method": "meal"},
        {"timestamp": days_ago(0), "method": "milk", "amount_ml": 100},
    ])
    last = on_today(c)["feeding"]["last_event"]
    assert (last["data"]["meals"], last["data"]["total_amount_ml"]) == (1, 100)
    assert last["summary"].startswith("🥛 Milk 100ml + 🥣 Purée: carrots + 🍽️ Meal")
    assert c.get("/api/common-values").json()["foods"][:2] == ["carrots", "pasta"]
    only = feed(c, "meal", food="soup", eaten="all")
    assert only["summary"] == "🍽️ Meal: soup (all of it)" and only["data"]["total_amount_ml"] is None


def test_own_kind_with_the_name_of_a_new_built_in_one(client):
    r = client.post("/api/chore-types", json={"key": "vitamin_k", "label": "K", "icon": "x"})
    assert r.status_code == 200
    from app.db import SessionLocal
    from app.models import CustomChoreType

    db = SessionLocal()
    db.add(CustomChoreType(key="reading", label="Our books", icon="📚", fields_json=[]))
    db.commit()
    db.close()
    ct = kinds(client)["reading"]
    assert (ct["label"], ct["enabled"], ct["is_builtin"]) == ("Our books", True, False)
    assert log(client, "reading")["summary"] == "📚 Our books"
