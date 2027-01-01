import json
from datetime import date

import pytest

from app.vaccine_schedules import SCHEDULES, doses_for
from app.vaccine_schedules.matching import protects, suggest


@pytest.mark.parametrize("name", ["en", "uk", "local"])
def test_the_calendar_recognises_its_own_names(name):
    for country in SCHEDULES.values():
        for v in country["vaccines"]:
            if name in v["name"]:
                assert protects(v["name"][name]) == set(v["protects"]), v["key"]


def test_names_people_use():
    hexa = protects("6-in-1 (DTaP-IPV-Hib-HepB)")
    assert len(hexa) == 6
    for same in ("Hexyon", "6v1", "Infanrix hexa", "6-в-1 (АаКДП-ІПВ-Хіб-ГепB)", "Šestvalentno cepivo"):
        assert protects(same) == hexa, same
    assert protects("5-in-1 (DTaP-IPV-Hib)") == hexa - {"hepb"}
    assert protects("Кір, паротит, краснуха (КПК)") == protects("MMR") == protects("Priorix") == {"measles", "mumps", "rubella"}
    assert "varicella" in protects("Priorix-Tetra")
    assert protects("Prevenar 13") == protects("Пневмокок") == {"pneumococcus"}
    assert protects("Haemophilus influenzae b") == {"hib"}
    assert protects("Вакцина проти гепатиту B") == {"hepb"}
    assert protects("something") == frozenset()


def match(birth, *given):
    """given: (text, date, dose number, key)"""
    records = [
        {"id": i, "text": g[0], "date": date.fromisoformat(g[1]), "dose_no": g[2] if len(g) > 2 else None, "key": g[3] if len(g) > 3 else None}
        for i, g in enumerate(given)
    ]
    keys = {r["key"]: r["date"] for r in records if r["key"]}
    return suggest(records, doses_for("SI", date.fromisoformat(birth), keys))


def test_doses_in_order():
    b = "2025-01-10"
    assert match(b, ("6v1", "2025-06-12"), ("Hexyon", "2025-04-12"), ("6-in-1", "2025-12-15")) == {
        1: "SI:hexa:1", 0: "SI:hexa:2", 2: "SI:hexa:3"}
    # only the booster was copied from the card
    assert match(b, ("6v1", "2025-12-15")) == {0: "SI:hexa:3"}
    # the number that was entered counts, and so do links already made
    assert match(b, ("6v1", "2025-06-12", 1)) == {0: "SI:hexa:1"}
    assert match(b, ("6v1", "2025-04-12", None, "SI:hexa:1"), ("6v1", "2025-06-12")) == {1: "SI:hexa:2"}
    # a follow-up dose counted from the one before it
    tbe = match(b, ("KME", "2026-02-01"), ("FSME-Immun", "2026-03-10"))
    assert tbe == {0: "SI:tbe:1", 1: "SI:tbe:2"}


def test_nothing_doubtful():
    b = "2025-01-10"
    assert match(b, ("Hepatitis B", "2025-04-12")) == {}  # part of the 6-in-1, not the same
    assert match(b, ("MMR", "2026-01-12")) == {}  # the calendar has chickenpox in it too
    assert match(b, ("Rotavirus", "2025-03-12")) == {}
    assert match(b, ("6v1", "2025-01-12")) == {}  # two days old
    assert len(match(b, *[("6v1", f"2025-{m:02}-12") for m in (4, 5, 6, 12)])) == 3  # one more than there are doses


def test_answering(client):
    c = client
    c.put("/api/profile", json={"birth_date": "2025-01-10"})
    c.put("/api/health/schedule", json={"country": "SI"})

    def add(name, day, **data):
        r = c.post("/api/health/records", json={"kind": "vaccine", "name": name, "date": day, "data": data})
        assert r.status_code == 200, r.text
        return r.json()["id"]

    def found():
        return {s["record_id"]: s["key"] for s in c.get("/api/health").json()["schedule"]["suggestions"]}

    def answer(links):
        return c.post("/api/health/schedule/links", content=json.dumps({"links": links})).status_code

    first, flu = add("6v1", "2025-04-12", batch="A1"), add("Flu", "2025-10-01")
    assert found() == {first: "SI:hexa:1", flu: "SI:flu:season"}
    assert answer({first: "SI:nope:1"}) == 400
    assert answer({first: "SI:hexa:1", flu: "SI:hexa:1"}) == 409
    assert answer({first: "SI:hexa:1", flu: None}) == 200
    assert found() == {}
    got = {r["id"]: r["data"] for r in c.get("/api/health").json()["records"]}
    assert (got[first]["schedule_key"], got[first]["dose_no"], got[first]["batch"]) == ("SI:hexa:1", 1, "A1")
    assert got[flu]["schedule_key"] is None
    other = add("6v1", "2025-06-12")
    assert answer({other: "SI:hexa:1"}) == 409  # taken
    assert answer({9999: "SI:hexa:2"}) == 404
