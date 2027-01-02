"""Names for the same food, foods worth trying again, the meal plan, and the
set suggested when the child reaches a new stage."""
from datetime import datetime, timedelta, timezone

from test_foods import foods
from test_kinds import born, days_ago, feed, kinds, log


def day(n=0):
    return (datetime.now(timezone.utc).date() + timedelta(days=n)).isoformat()


def same(c):
    return {(x["name"], x["as"]) for x in c.get("/api/foods").json()["same"]}


def merge(c, name, same_as, code=200, **more):
    assert c.put("/api/foods/names", json={"name": name, "same_as": same_as, **more}).status_code == code


def test_probably_the_same_food(client):
    c = client
    for n in range(3):
        feed(c, "meal", n, food="carrots, potatoes, peas, rice")
    feed(c, "meal", 1, food="Carrot, морква, potato, blueberries, pea soup, rice cake, чорниця")
    assert same(c) == {("Carrot", "carrots"), ("морква", "carrots"), ("potato", "potatoes"), ("чорниця", "blueberries")}
    merge(c, "potato", "potatoes", different=True)
    assert ("potato", "potatoes") not in same(c)


def test_merged_names_count_as_one(client):
    c = client
    feed(c, "puree", 30, food="морква")
    feed(c, "meal", 2, food="carrot", eaten="all")
    feed(c, "meal", 1, food="carrots", eaten="all")
    rec = c.post("/api/health/records", json={"kind": "food", "name": "Морква", "data": {"reaction": "rash"}}).json()
    merge(c, "морква", "carrot")
    merge(c, "carrot", "carrots")  # takes what was merged into it along
    f = foods(c)
    assert list(f) == ["carrots"] and same(c) == set()
    assert (f["carrots"]["times"], f["carrots"]["also"]) == (3, ["carrot", "морква"])
    assert (f["carrots"]["record_id"], f["carrots"]["reaction"]) == (rec["id"], "rash")
    assert c.get("/api/common-values").json()["foods"] == ["carrots"]
    merge(c, "carrots", "carrot", code=400)  # round in a circle
    assert c.get("/api/events").json()[0]["data"]["entries"][0]["food"] == "carrots"  # as written
    merge(c, "морква", None)
    assert set(foods(c)) == {"carrots", "морква"}


def test_worth_trying_again(client):
    c = client
    for n in (30, 40, 50):
        feed(c, "meal", n, food="pumpkin", eaten="all")
        feed(c, "meal", n, 1, food="egg", eaten="all")
    for n in (10, 12):
        feed(c, "meal", n, food="spinach, fish", eaten="none")
    for n in range(8, 20):
        feed(c, "meal", n, 2, food="beans", eaten="none")  # offered often enough
    feed(c, "meal", 1, food="peas", eaten="none")  # only yesterday
    c.post("/api/health/records", json={"kind": "allergy", "name": "Egg"})
    c.post("/api/health/records", json={"kind": "food", "name": "fish", "data": {"reaction": "rash"}})
    again = {x["name"]: (x["why"], x["offered"]) for x in c.get("/api/foods/stats").json()["again"]}
    s = c.get("/api/foods/stats").json()
    assert {x["name"]: x["warn"] for x in s["favourites"]} == {"pumpkin": False, "egg": True}
    assert again == {"spinach": ("refused", 2), "pumpkin": ("long", 3)}


def plan(c, n, slot, food, code=200):
    assert c.put(f"/api/meal-plan/{day(n)}/{slot}", json={"food": food}).status_code == code


def planned(c, n=0):
    return c.get(f"/api/meal-plan?since={day(n)}").json()[0]["meals"]


def test_a_planned_meal_is_open_until_recorded(client):
    c = client
    plan(c, 0, "lunch", " soup ,bread, ")
    plan(c, 0, "snack", "apple")
    assert c.get("/api/meal-plan").json()[0]["meals"]["lunch"] == {"food": "soup, bread", "event_id": None, "allergy": None}
    e = feed(c, "meal", food="soup, bread", plan=f"{day()}:lunch")
    assert planned(c)["lunch"]["event_id"] == e["id"] and planned(c)["snack"]["event_id"] is None
    c.delete(f"/api/events/{e['id']}")
    assert planned(c)["lunch"]["event_id"] is None
    plan(c, 0, "lunch", "")
    assert list(planned(c)) == ["snack"]


def test_planned_meals_know_allergies(client):
    client.post("/api/health/records", json={"kind": "allergy", "name": "egg"})
    plan(client, 1, "breakfast", "toast, omelette")
    assert planned(client, 1)["breakfast"]["allergy"] == "egg"


def test_week_is_copied_into_empty_meals(client):
    c = client
    plan(c, 0, "lunch", "soup")
    plan(c, 0, "dinner", "pasta")
    plan(c, 7, "dinner", "rice")
    assert c.post("/api/meal-plan/copy", json={"since": day(7)}).json() == {"filled": 1}
    assert {s: m["food"] for s, m in planned(c, 7).items()} == {"lunch": "soup", "dinner": "rice"}


def test_meal_plan_limits(client):
    c = client
    plan(c, 200, "lunch", "soup", 400)
    plan(c, -200, "lunch", "soup", 400)
    plan(c, 0, "brunch", "soup", 422)
    assert c.get("/api/meal-plan?days=400").status_code == 400


def test_each_child_has_its_own_plan(client):
    c = client
    plan(c, 0, "lunch", "soup")
    other = c.post("/api/children", json={"name": "Ben"}).json()["id"]
    assert c.get("/api/meal-plan", headers={"X-Child": str(other)}).json()[0]["meals"] == {}


def stage(c):
    s = c.get("/api/profile").json()["stage"]
    return s and s["key"]


def test_a_new_stage_suggests_its_set(client):
    c = client
    log(c, "diaper", 1, pee=True)
    assert stage(c) is None  # no birth date
    for months, key in ((1, None), (6, "solids"), (10, None), (13, "toddler"), (21, "potty"), (37, "preschool"), (73, "school")):
        born(c, months)
        assert stage(c) == key, months
    assert c.put("/api/chore-types/presets/school/seen").status_code == 200
    assert stage(c) is None
    assert c.put("/api/chore-types/presets/nothing/seen").status_code == 404
    born(c, 13)
    toddler = next(p for p in c.get("/api/chore-types/presets").json() if p["key"] == "toddler")
    c.post("/api/chore-types/switch", json={"start": toddler["start"], "pause": toddler["pause"], "preset": "toddler"})
    assert stage(c) is None and kinds(c)["outdoors"]["enabled"]
    c.post("/api/chore-types/switch", json={"start": toddler["pause"], "pause": toddler["start"]})
    assert stage(c) is None  # taken back: not asked again
