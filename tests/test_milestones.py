from datetime import date


def test_catalog_is_sound(make_app):
    make_app(sign_in=False)
    from app.milestones import CATALOG, CATEGORY_KEYS

    keys = [m["key"] for m in CATALOG]
    assert len(set(keys)) == len(keys)
    # stored in people's databases: these must never disappear
    assert {"rolls", "first_christmas", "first_snow", "tooth_first", "came_home", "shoelaces"} <= set(keys)
    assert "rolls_back_tummy" in keys
    for lang in ("en", "uk"):
        assert len({m[lang] for m in CATALOG}) == len(CATALOG)
    for m in CATALOG:
        assert m["category"] in CATEGORY_KEYS and m["icon"] and (m["to_m"] is None) == (m["source"] is None)
        assert m["to_m"] is None or m["from_m"] < m["to_m"]


def test_seasons(make_app):
    make_app(sign_in=False)
    from app.milestones import _SEASONS, _easters, season

    day = date.fromisoformat
    span = lambda *a: tuple(str(season(*a)[k]) for k in ("start", "end"))  # noqa: E731
    assert [str(d) for d in _easters(2025)] == ["2025-04-20", "2025-04-20"]
    assert [str(d) for d in _easters(2024)] == ["2024-03-31", "2024-05-05"]
    assert season("walks", day("2027-01-01"), None) is None
    born = day("2026-02-17")
    # across New Year, and the same answer before, during and long after
    for today in ("2026-06-01", "2027-01-01", "2029-12-31"):
        assert span("first_new_year", day(today), born) == ("2026-12-26", "2027-01-07")
    # born on the day itself: that one counts; a day later: the next one
    assert span("first_new_year", day("2027-02-01"), day("2027-01-01")) == ("2027-01-01", "2027-01-07")
    assert span("first_new_year", day("2027-02-01"), day("2027-01-02")) == ("2027-12-26", "2028-01-07")
    assert span("first_christmas", day("2027-02-01"), day("2027-01-02")) == ("2027-12-17", "2028-01-08")
    assert span("first_easter", day("2027-06-01"), day("2027-04-10")) == ("2027-04-10", "2027-05-05")
    # an activity comes back every year, once the child is old enough
    assert span("first_snow", day("2027-01-01"), born) == ("2026-11-20", "2027-03-15")
    assert span("first_snow", day("2027-03-16"), born) == ("2027-11-20", "2028-03-15")
    assert span("first_ski", day("2027-01-01"), born) == ("2028-12-01", "2029-03-25")
    assert span("sandcastle", day("2027-01-01"), None) == ("2027-06-01", "2027-09-15")
    for key in _SEASONS:
        for today in ("2024-02-29", "2026-12-31", "2027-07-01"):
            for birth in (None, born, day("2024-02-29"), day("2020-12-31"), day(today)):
                s = season(key, day(today), birth)
                assert s["start"] <= s["end"]


def test_listed_and_recorded(client):
    c = client
    c.put("/api/profile", json={"birth_date": str(date.today())})
    typical = {m["key"]: m for m in c.get("/api/milestones").json()["typical"]}
    assert set(typical["first_new_year"]["season"]) == {"start", "end", "holiday"} and typical["walks"]["season"] is None
    r = c.post("/api/moments", json={"catalog_key": "first_new_year"})
    assert r.status_code == 200 and r.json()["category"] == "firsts"
