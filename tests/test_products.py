"""Products of a kind (which probiotic, how many drops), what they contain,
and merging a kind of one's own into another."""
from datetime import datetime, timedelta, timezone

from test_kinds import days_ago, kinds, log, on_today


def iso(n):
    return (datetime.now(timezone.utc).date() - timedelta(days=n)).isoformat()


def add(c, name, kind="probiotic", code=200, **more):
    r = c.post(f"/api/products/{kind}", json={"name": name, **more})
    assert r.status_code == code, r.text
    return r.json().get("id")


def entries(c, kind):
    return c.get(f"/api/events?chore_type={kind}").json()


def buttons(c, kind="probiotic"):
    return [(a["label"], a["data"]) for a in kinds(c)[kind]["quick_actions"]]


def own(c, key, label="Vitamin D", fields=(), **more):
    r = c.post("/api/chore-types", json={"key": key, "label": label, "icon": "💛", "fields": list(fields), **more})
    assert r.status_code == 200, r.text


def merge(c, key, into, code=200):
    r = c.post(f"/api/chore-types/{key}/merge", json={"into": into})
    assert r.status_code == code, r.text
    return r.json()


def test_switching_products(client):
    c = client
    log(c, "probiotic", 1)
    assert buttons(c) == [("💊 Given", {})] and [f["name"] for f in kinds(c)["probiotic"]["fields"]] == ["notes"]
    a = add(c, "BioGaia", amount=5)
    assert buttons(c) == [("💊 BioGaia 5 drops", {"product": a, "amount": 5})]
    e = log(c, "probiotic")  # says nothing about it: the one in use
    assert e["summary"] == "💊 BioGaia: 5 drops"
    b = add(c, "Lacto", amount=1, unit="sachets", replaces=True)
    assert [p[1]["product"] for p in buttons(c)] == [b]
    assert log(c, "probiotic", product=b)["summary"] == "💊 Lacto: 1 sachet"
    assert log(c, "probiotic", product=a, amount=2.5)["summary"] == "💊 BioGaia: 2.5 drops"
    c.put(f"/api/products/probiotic/{a}", json={"name": "BioGaia Protectis", "amount": 6, "in_use": False})
    assert {x["summary"] for x in entries(c, "probiotic")} == {
        "💊 Given", "💊 BioGaia Protectis: 5 drops", "💊 BioGaia Protectis: 2.5 drops", "💊 Lacto: 1 sachet"}
    add(c, "lacto", code=409)
    add(c, "x", kind="bath", code=400)
    assert c.delete(f"/api/products/probiotic/{a}").status_code == 409
    unused = add(c, "Mistake")
    assert c.delete(f"/api/products/probiotic/{unused}").status_code == 200


def test_marking_past_entries(client):
    c = client
    for n in range(1, 11):
        log(c, "probiotic", n)
    a, b = add(c, "Old", amount=5), add(c, "New", amount=3, replaces=True)

    def mark(**body):
        return c.post("/api/products/probiotic/mark", json=body).json()["marked"]

    assert mark(product=a, amount=5, until=iso(5)) == 6
    assert mark(product=b, amount=3) == 4  # only what isn't marked yet
    items = {p["name"]: (p["records"], p["first"], p["last"]) for p in c.get("/api/products/probiotic").json()["items"]}
    assert items == {"Old": (6, iso(10), iso(5)), "New": (4, iso(4), iso(1))}
    assert mark(product=b, amount=3, since=iso(5), until=iso(5), overwrite=True) == 1
    assert mark(product=None, since=iso(10), until=iso(10), overwrite=True) == 1
    assert c.get("/api/products/probiotic").json()["unmarked"]["records"] == 1
    assert c.post("/api/products/probiotic/mark", json={"product": "nothing"}).status_code == 404


def test_vitamin_d_from_the_probiotic(client):
    c = client
    c.post("/api/people", json={"name": "Ann"})
    for n in (2, 3):
        log(c, "probiotic", n)
    assert "vitamin_d" not in on_today(c)
    a = add(c, "With D", amount=5, contains=["vitamin_d"])
    plain = add(c, "Plain", amount=5)
    assert "vitamin_d" in on_today(c)  # started by itself
    e = log(c, "probiotic", product=a, amount=5)
    log(c, "probiotic", 1, product=plain)
    (d,) = entries(c, "vitamin_d")
    assert d["summary"] == "☀️ from Probiotic: With D" and d["timestamp"] == e["timestamp"]
    status = on_today(c)["vitamin_d"]
    assert status["done_today"] and status["last_event"]["id"] == d["id"]
    # it follows the entry it comes from, and can't be changed by itself
    assert c.delete(f"/api/events/{d['id']}").status_code == 409
    assert c.put(f"/api/events/{d['id']}", json={"notes": "x"}).status_code == 409
    c.put(f"/api/events/{e['id']}", json={"timestamp": days_ago(0, 3)})
    assert entries(c, "vitamin_d")[0]["timestamp"] == c.get(f"/api/events/{e['id']}").json()["timestamp"]
    c.put(f"/api/events/{e['id']}", json={"data": {"product": plain, "amount": 5}})
    assert entries(c, "vitamin_d") == []
    c.put(f"/api/events/{e['id']}", json={"data": {"product": a, "amount": 5}})
    # past entries, and a product found to contain it later
    c.post("/api/products/probiotic/mark", json={"product": a, "amount": 5})
    assert len(entries(c, "vitamin_d")) == 3
    c.put(f"/api/products/probiotic/{plain}", json={"name": "Plain", "amount": 5, "contains": ["vitamin_d"]})
    assert len(entries(c, "vitamin_d")) == 4
    c.put(f"/api/products/probiotic/{plain}", json={"name": "Plain", "amount": 5})
    assert len(entries(c, "vitamin_d")) == 3
    boards = c.get("/api/competition").json()["scores"]["all"]
    assert boards["probiotic:count"]["unassigned"] == 4 and not boards["vitamin_d:count"]
    c.delete(f"/api/events/{e['id']}")
    assert len(entries(c, "vitamin_d")) == 2
    add(c, "Itself", contains=["probiotic"], code=400)


def test_merging_into_the_built_in_one(client):
    c = client
    own(c, "vitamin_drops", fields=[
        {"name": "drops", "label": "Drops", "type": "number"}, {"name": "notes", "label": "Notes", "type": "textarea"}])
    c.put("/api/chore-types/vitamin_drops/schedule", json={"mode": "times", "times": ["09:00"]})
    log(c, "vitamin_drops", 1, drops=2, notes="spat out")
    log(c, "vitamin_drops", 2)
    first = c.get("/api/chore-types/vitamin_drops/merge").json()[0]
    assert (first["key"], first["likely"]) == ("vitamin_d", True)
    assert merge(c, "vitamin_drops", "vitamin_d")["moved"] == 2
    k = kinds(c)
    assert "vitamin_drops" not in k and k["vitamin_d"]["enabled"] and k["vitamin_d"]["records"] == 2
    assert k["vitamin_d"]["schedule"]["times"] == ["09:00"]
    assert entries(c, "vitamin_d")[0]["data"] == {"notes": "spat out\nDrops: 2"}
    # a phone that was offline still sends the old name
    assert log(c, "vitamin_drops")["chore_type"] == "vitamin_d"
    merge(c, "vitamin_d", "bath", code=400)


def test_merging_one_with_the_same_key(client):
    """Made before the built-in one existed, which it hides."""
    c = client
    from app.db import SessionLocal
    from app.models import CustomChoreType

    with SessionLocal() as db:
        db.add(CustomChoreType(key="vitamin_d", label="Vitamin D", icon="💛", fields_json=[]))
        db.commit()
    for n in (1, 2):
        log(c, "vitamin_d", n)
    assert not kinds(c)["vitamin_d"]["is_builtin"]
    assert c.get("/api/chore-types/vitamin_d/merge").json()[0]["key"] == "vitamin_d"
    merge(c, "vitamin_d", "vitamin_d")
    ct = kinds(c)["vitamin_d"]
    assert ct["is_builtin"] and ct["enabled"] and ct["records"] == 2 and ct["icon"] == "☀️"
    add(c, "Vigantol", kind="vitamin_d", amount=1)
    assert log(c, "vitamin_d")["summary"] == "☀️ Vigantol: 1 drop"


def test_what_can_not_be_merged(client):
    c = client
    own(c, "own_a")
    own(c, "own_b", label="Massage", has_start_end=True)
    merge(c, "own_a", "sleep", code=400)  # has no end
    merge(c, "own_a", "feeding", code=400)
    merge(c, "own_a", "own_a", code=400)
    merge(c, "own_a", "nothing", code=404)
    log(c, "own_b", 1, ended_at=days_ago(1, -0.5))
    merge(c, "own_b", "own_a")
    assert entries(c, "own_a")[0]["notes"] == "Duration: 30 min"


def test_a_contained_kind_is_merged(client):
    c = client
    own(c, "my_d")
    add(c, "With D", contains=["my_d"])
    log(c, "probiotic")
    assert len(entries(c, "my_d")) == 1
    merge(c, "my_d", "vitamin_d")
    assert c.get("/api/products/probiotic").json()["items"][0]["contains"] == ["vitamin_d"]
    assert entries(c, "vitamin_d")[0]["summary"] == "☀️ from Probiotic: With D"
    log(c, "probiotic")
    assert len(entries(c, "vitamin_d")) == 2


def test_backup_from_before_and_after(client):
    c = client
    own(c, "vitamin_drops", fields=[{"name": "drops", "label": "Drops", "type": "number"}])
    log(c, "vitamin_drops", 1, drops=2)
    before = c.get("/api/backup").content
    merge(c, "vitamin_drops", "vitamin_d")
    add(c, "With D", contains=["vitamin_d"])
    log(c, "probiotic")

    def load(data):
        r = c.post("/api/import", content=data, headers={"X-Filename": "backup.zip"})
        assert r.status_code == 200, r.text

    load(before)  # doesn't bring the old kind back, nor its entry a second time
    assert "vitamin_drops" not in kinds(c) and len(entries(c, "vitamin_d")) == 2
    after = c.get("/api/backup").content
    for e in entries(c, "probiotic"):
        c.delete(f"/api/events/{e['id']}")
    assert len(entries(c, "vitamin_d")) == 1
    load(after)
    assert len(entries(c, "probiotic")) == 1 and len(entries(c, "vitamin_d")) == 2
    load(after)
    assert len(entries(c, "vitamin_d")) == 2
