import io
import zipfile

import pytest
from cryptography.hazmat.primitives.serialization import Encoding
from fake_immich import FakeImmich, _id, authority, issue, self_signed


@pytest.fixture
def immich():
    fake = FakeImmich().start()
    yield fake
    fake.stop()


@pytest.fixture
def linked(client, immich):
    assert client.put("/api/immich/url", json={"url": f"{immich.url}/api/"}).json() == {"url": immich.url}
    r = client.put("/api/immich/key", json={"key": " full-key "})
    assert r.json() == {"connected": True, "missing": []}, r.text
    return client


def member(c, username="eve", role="member"):
    from fastapi.testclient import TestClient

    r = c.post("/api/auth/accounts", json={"name": username.title(), "username": username, "password": "test-pass-2", "role": role})
    assert r.status_code == 200, r.text
    other = TestClient(c.app, headers={"X-Requested-With": "MyChild"})
    assert other.post("/api/auth/login", json={"username": username, "password": "test-pass-2"}).status_code == 200
    return other, r.json()["id"]


def test_connecting(client, immich):
    c = client
    assert c.get("/api/immich").json() == {"url": None, "connected": False, "certificate": None, "authority": None}
    assert c.put("/api/immich/key", json={"key": "full-key"}).status_code == 409  # no address yet
    for bad, status in (("ftp://x", 400), ("http://a:b@x", 400), ("http://127.0.0.1:1", 502)):
        assert c.put("/api/immich/url", json={"url": bad}).status_code == status, bad
    c.put("/api/immich/url", json={"url": immich.url})
    r = c.put("/api/immich/key", json={"key": "wrong"})
    assert r.status_code == 409 and "doesn't accept" in r.json()["detail"]  # never 401: that means "sign in again"
    immich.keys["half"] = {"asset.read", "asset.view", "person.read"}
    assert c.put("/api/immich/key", json={"key": "half"}).json()["missing"] == ["asset.download", "album.read"]
    immich.keys["none"] = {"album.read"}
    assert c.put("/api/immich/key", json={"key": "none"}).status_code == 409
    assert "half" not in c.get("/api/immich").text
    # another server must not be handed the keys of this one
    other = FakeImmich().start()
    c.put("/api/immich/url", json={"url": other.url})
    other.stop()
    assert c.get("/api/immich").json() == {"url": other.url, "connected": False, "certificate": None, "authority": None}


def test_browsing(linked):
    c = linked
    first = c.get("/api/immich/assets").json()
    assert first["next"] == 2 and first["items"][0]["filename"] == "raw.dng"
    names = [i["filename"] for i in first["items"]]
    assert "party.mov" in names and "IMG_201.jpg" not in names and "IMG_202.jpg" not in names  # trashed, hidden
    second = c.get("/api/immich/assets?page=2").json()
    assert second["next"] is None and not {i["id"] for i in first["items"]} & {i["id"] for i in second["items"]}
    album = c.get("/api/immich/albums").json()
    assert album == [{"id": _id(900), "name": "Seaside", "count": 3}]
    assert len(c.get(f"/api/immich/assets?album={_id(900)}").json()["items"]) == 3
    assert c.get("/api/immich/people").json() == [{"id": _id(800), "name": "Mia"}]
    day = c.get("/api/immich/assets?since=2026-10-05&until=2026-10-05").json()["items"]
    assert [(i["kind"], i["taken_at"], i["seconds"]) for i in day] == [("video", "2026-10-05T10:20", 4)]
    assert {i["seconds"] for i in first["items"] if i["kind"] == "image"} == {None}
    from app.immich import _seconds

    lengths = {"0:01:05.250000": 65, "1:00:00.000": 3600, "0:00:00.00000": None, 400: 1, None: None, "junk": None}
    assert {raw: _seconds({"type": "VIDEO", "duration": raw}) for raw in lengths} == lengths
    night = c.get("/api/immich/assets?since=2026-10-04&until=2026-10-04").json()["items"]
    assert [i["id"] for i in night] == [_id(204)]  # by the local clock, not UTC
    assert c.get("/api/immich/assets?since=yesterday").status_code == 422
    assert c.get("/api/immich/assets?album=../../x").status_code == 422
    videos = c.get("/api/immich/assets?kind=video").json()
    assert [i["filename"] for i in videos["items"]] == ["party.mov"] and videos["next"] is None
    assert {i["kind"] for i in c.get("/api/immich/assets?kind=image").json()["items"]} == {"image"}
    assert c.get("/api/immich/assets?kind=audio").status_code == 422
    thumb = c.get(f"/api/immich/assets/{_id(1)}/thumb")
    assert thumb.headers["content-type"] == "image/webp"
    assert c.get(f"/api/immich/assets/{_id(999)}/thumb").status_code == 404


def test_a_closer_look(linked, immich):
    c = linked
    large = c.get(f"/api/immich/assets/{_id(1)}/preview")
    assert large.headers["content-type"] == "image/jpeg" and len(large.content) > 1000
    part = c.get(f"/api/immich/assets/{_id(200)}/video", headers={"Range": "bytes=5-9"})
    assert part.status_code == 206 and part.content == immich.video[5:10] and part.headers["content-type"] == "video/mp4"
    assert "sandbox" in part.headers["content-security-policy"]
    assert list((c.folder / "media").iterdir()) == [] and c.get("/api/data-summary").json()["files"] == 0  # only looked at
    eve, _ = member(c)
    for what in ("preview", "video"):
        assert eve.get(f"/api/immich/assets/{_id(200)}/{what}").status_code == 409  # not their library


def test_linked_not_copied(linked, immich):
    c, uid = linked, "c" * 32
    f = c.post("/api/immich/link", json={"id": _id(7), "uid": uid}).json()
    assert f["uid"] == uid and f["immich"] and f["taken_at"] == "2026-08-08T10:07" and f["filename"] == "IMG_7.jpg"
    assert c.post("/api/immich/link", json={"id": _id(7), "uid": uid}).json() == f
    assert sorted(p.name for p in (c.folder / "media").iterdir()) == [f"{uid}.thumb.jpg", f"{uid}.view.jpg"]
    m = c.post("/api/moments", json={"date": "2026-08-08", "media": [uid]}).json()
    assert m["media"][0]["immich"] is True
    here = {i["id"] for p in (1, 2) for i in c.get(f"/api/immich/assets?page={p}").json()["items"] if i["here"]}
    assert here == {_id(7)}
    known = c.post("/api/media/known", json={"files": [{"name": "IMG_7.jpg", "size": 1007}]}).json()
    assert known == {"known": [0]}  # the same file, now from the phone
    assert c.get(f["thumb_url"]).headers["content-type"] == "image/jpeg"
    original = c.get(f["url"], params={"download": True})
    assert original.content.startswith(b"the original") and "IMG_7.jpg" in original.headers["content-disposition"]
    assert c.get("/api/data-summary").json()["file_bytes"] == 0
    # the previews outlive Immich
    immich.stop()
    assert c.get(f["view_url"]).status_code == 200
    assert c.get(f["url"]).status_code == 502


def test_video_and_raw(linked, immich):
    c = linked
    v = c.post("/api/immich/link", json={"id": _id(200)}).json()
    assert v["kind"] == "video" and v["thumb_url"]
    part = c.get(v["url"], headers={"Range": "bytes=10-19"})
    assert part.status_code == 206 and part.content == immich.video[10:20]
    assert part.headers["content-range"] == f"bytes 10-19/{len(immich.video)}"
    assert c.get(v["url"]).content == immich.video
    raw = c.post("/api/immich/link", json={"id": _id(203)}).json()
    assert raw["kind"] == "image" and raw["filename"] == "raw.dng"
    assert c.post("/api/immich/link", json={"id": _id(999)}).status_code == 404


def test_everybody_has_their_own_library(linked, immich):
    c = linked
    f = c.post("/api/immich/link", json={"id": _id(7)}).json()
    c.post("/api/moments", json={"media": [f["uid"]]})
    eve, eve_id = member(c)
    assert eve.get("/api/immich").json() == {"url": immich.url, "connected": False, "certificate": None, "authority": None}
    assert eve.get("/api/immich/assets").status_code == 409
    assert eve.get(f"/api/immich/assets/{_id(7)}/thumb").status_code == 409
    assert eve.put("/api/immich/url", json={"url": "http://evil"}).status_code == 403
    assert eve.get(f["url"]).status_code == 200  # what was added to the story is for everyone
    viewer, _ = member(c, "gran", "viewer")
    assert viewer.put("/api/immich/key", json={"key": "full-key"}).status_code == 403
    assert viewer.get(f["url"]).status_code == 200
    key = c.post("/api/auth/keys", json={"name": "HA"}).json()
    from fastapi.testclient import TestClient

    script = TestClient(c.app, headers={"Authorization": f"Bearer {key.get('key') or key.get('token')}"})
    assert script.get("/api/status").status_code == 200
    assert script.get("/api/immich/assets").status_code == 403
    # a deleted login takes its key along
    eve.put("/api/immich/key", json={"key": "full-key"})
    assert eve.get("/api/immich/assets").status_code == 200
    c.delete(f"/api/auth/accounts/{eve_id}")
    assert member(c, "joe")[0].get("/api/immich").json()["connected"] is False


def test_self_signed_certificate(client, tmp_path):
    c, pem = client, tmp_path / "a.pem"
    first = self_signed(pem)
    home = FakeImmich(cert=pem).start()
    asked = c.put("/api/immich/url", json={"url": home.url})
    assert asked.json() == {"untrusted": first, "changed": False}
    assert c.get("/api/immich").json()["url"] is None and home.log == []  # nothing saved, nothing sent
    assert c.put("/api/immich/url", json={"url": home.url, "fingerprint": "0" * 64}).json()["untrusted"] == first
    assert c.put("/api/immich/url", json={"url": home.url, "fingerprint": first}).json() == {"url": home.url}
    assert c.put("/api/immich/key", json={"key": "full-key"}).json() == {"connected": True, "missing": []}
    assert c.put("/api/immich/url", json={"url": home.url}).json() == {"url": home.url}  # not asked twice
    f = c.post("/api/immich/link", json={"id": _id(200)}).json()
    assert c.get(f["url"], headers={"Range": "bytes=10-19"}).content == home.video[10:20]
    # another certificate at the same address: refused before the key is sent
    port = home.server.server_port
    home.stop()
    second = self_signed(pem)
    other = FakeImmich(port, cert=pem).start()
    r = c.get("/api/immich/assets")
    assert r.status_code == 502 and "certificate" in r.json()["detail"] and other.log == []
    assert c.put("/api/immich/url", json={"url": other.url}).json() == {"untrusted": second, "changed": True}
    assert c.put("/api/immich/url", json={"url": other.url, "fingerprint": second}).status_code == 200
    assert c.get("/api/immich/assets").status_code == 200  # renewed: the keys are still there
    other.stop()


def test_own_certificate_authority(client, tmp_path):
    c, pem = client, tmp_path / "a.pem"
    ca = authority()
    root = ca[1].public_bytes(Encoding.PEM).decode()
    issue(pem, ca)
    home = FakeImmich(cert=pem).start()
    put = lambda **body: c.put("/api/immich/url", json={"url": home.url, **body})  # noqa: E731
    assert "untrusted" in put().json()
    assert put(ca="nonsense").status_code == 400
    assert put(ca=pem.read_text()).status_code == 400  # a server's certificate, not an authority's
    other = authority("Other")[1].public_bytes(Encoding.PEM).decode()
    assert "not issued" in put(ca=other).json()["detail"]
    assert put(ca="-----BEGIN PRIVATE KEY-----\nsecret\n-----END PRIVATE KEY-----\n" + root).json() == {"url": home.url}
    assert c.get("/api/immich").json()["authority"] == "Home CA" and c.get("/api/immich").json()["certificate"] is None
    c.put("/api/immich/key", json={"key": "full-key"})
    port = home.server.server_port
    home.stop()
    issue(pem, ca)  # renewed: nothing to confirm
    home = FakeImmich(port, cert=pem).start()
    assert c.get("/api/immich/assets").status_code == 200
    home.stop()
    self_signed(pem)  # an impostor
    home = FakeImmich(port, cert=pem).start()
    assert c.get("/api/immich/assets").status_code == 502 and home.log == []
    home.stop()
    issue(pem, ca, "192.0.2.1")
    home = FakeImmich(port, cert=pem).start()
    assert c.get("/api/immich/assets").status_code == 502 and home.log == []
    assert "another address" in put(ca=root).json()["detail"]
    home.stop()
    issue(pem, ca)
    home = FakeImmich(port, cert=pem).start()
    assert "untrusted" in put(ca="").json() and c.get("/api/immich").json()["authority"]  # needed, so kept until confirmed
    home.stop()


def test_https_where_there_is_none(client, immich):
    r = client.put("/api/immich/url", json={"url": immich.url.replace("http", "https")})
    assert r.status_code == 502 and "http://" in r.json()["detail"]


def test_suggestions(linked, immich):
    c = linked
    c.put("/api/profile", json={"birth_date": "2026-08-10"})
    new = lambda **m: c.post("/api/moments", json=m).json()["id"]  # noqa: E731
    party = new(title="Party", date="2026-10-05")
    step = new(catalog_key=c.get("/api/milestones").json()["typical"][0]["key"], date="2026-10-04")
    new(title="Nothing taken", date="2026-11-11")
    new(title="Some time in October", date="2026-10-07", date_precision="month")
    got = c.get("/api/immich/suggestions").json()
    assert [(i["moment_id"], [p["id"] for p in i["photos"]]) for i in got["items"]] == [(party, [_id(200)]), (step, [_id(204)])]
    assert got["next"] is None
    assert [i["moment_id"] for i in c.get("/api/immich/suggestions?before=2026-10-05").json()["items"]] == [step]
    assert c.get(f"/api/immich/suggestions?person={_id(800)}").json()["items"] == []  # not in those two
    # days without a moment: since the birth, and only those
    days = c.get("/api/immich/days").json()
    shown = {i["taken_at"][:10] for i in days["items"]}
    assert days["next"] is None and min(shown) >= "2026-08-10" and "2026-10-07" in shown
    assert not shown & {"2026-10-05", "2026-10-04"}
    # with a photo, or not wanting one, it is no longer suggested
    f = c.post("/api/immich/link", json={"id": _id(200)}).json()
    c.put(f"/api/moments/{party}", json={"media": [f["uid"]]})
    assert c.post(f"/api/immich/suggestions/{step}/dismiss").status_code == 200
    assert c.get("/api/immich/suggestions").json() == {"items": [], "next": None}
    other = c.post("/api/children", json={"name": "Leo"}).json()["id"]
    assert c.post(f"/api/immich/suggestions/{step}/dismiss", headers={"X-Child": str(other)}).status_code == 404
    assert member(c)[0].get("/api/immich/suggestions").status_code == 409


def test_special_days_with_nothing_recorded(linked, immich):
    from fake_immich import _asset

    c = linked
    c.put("/api/profile", json={"birth_date": "2023-02-10", "timezone": "UTC"})
    day = lambda n, d: immich.assets.append(_asset(n, d)) or _id(n)  # noqa: E731
    ours = [day(301, "2023-12-24"), day(302, "2023-12-26"), day(303, "2024-12-25"), day(304, "2025-01-07"), day(305, "2024-02-10"), day(306, "2024-10-31")]
    day(307, "2023-12-28")

    def items():  # comes in parts
        out, before = [], ""
        while before is not None:
            part = c.get("/api/immich/occasions", params={"before": before} if before else {}).json()
            out += part["items"]
            before = part["next"]
        return out

    rows = lambda: {(x["key"], x["year"]): [p["id"] for p in x["photos"]] for x in items()}  # noqa: E731
    got = rows()
    assert got[("christmas", 2023)] == ours[:2] and got[("christmas", 2024)] == ours[2:4] and got[("birthday", 2024)] == [ours[4]]
    firsts = {(x["key"], x["year"]): x["milestone"] for x in items()}
    assert firsts[("christmas", 2023)] == "first_christmas" and firsts[("christmas", 2024)] is None and firsts[("birthday", 2024)] == "first_birthday"
    dates = [x["date"] for x in items()]
    assert dates == sorted(dates, reverse=True)
    c.post("/api/moments", json={"title": "Tree", "date": "2023-12-25"})
    c.post("/api/immich/occasions/dismiss", json={"key": "christmas", "year": 2024})
    c.put("/api/milestones/first_halloween/hidden", json={"hidden": True})
    assert not {("christmas", 2023), ("christmas", 2024), ("halloween", 2024)} & set(rows())
    assert c.post("/api/immich/occasions/dismiss", json={"key": "x", "year": 2024}).status_code == 422
    # a yearly photo may use one that is in another moment
    f = c.post("/api/immich/link", json={"id": ours[4]}).json()
    c.post("/api/moments", json={"title": "Cake", "date": "2024-02-10", "media": [f["uid"]]})
    t = c.post("/api/traditions", json={"name": "Chair", "day": "birthday", "photo_idea": "chair"}).json()
    got = rows()
    assert got[(t["occasion"], 2024)] == [ours[4]] and ("birthday", 2024) not in got
    seen = [(x["key"], x["year"]) for x in items()]
    assert len(seen) == len(set(seen))


def test_suggestions_come_in_parts(linked, immich):
    c = linked
    ids = [c.post("/api/moments", json={"title": "x", "date": f"2026-{m:02}-{d:02}"}).json()["id"] for m in (11, 5) for d in range(1, 28)]
    seen, before, calls = [], "", 0
    while before is not None:
        part = c.get(f"/api/immich/suggestions{before and '?before=' + before}").json()
        seen += [i["moment_id"] for i in part["items"]]
        before, calls = part["next"], calls + 1
    with_photo = {a["localDateTime"][:10] for a in immich.assets}
    assert seen == [i for i in reversed(ids[27:]) if c.get(f"/api/moments/{i}").json()["date"] in with_photo]
    assert seen and 3 <= calls <= 8


def test_backup_keeps_the_link_but_not_the_key(linked, immich, make_app):
    c = linked
    f = c.post("/api/immich/link", json={"id": _id(7)}).json()
    c.post("/api/moments", json={"title": "Sea", "media": [f["uid"]]})
    data = c.get("/api/backup").content
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        assert b"full-key" not in zf.read("mychild.db") and immich.url.encode() not in zf.read("mychild.db")
    b = make_app("b")
    r = b.post("/api/import", content=data, headers={"X-Filename": "b.zip"})
    assert r.status_code == 200 and r.json()["files"] == 1, r.text
    g = b.get("/api/moments").json()[0]["media"][0]
    assert g["immich"] and b.get(g["view_url"]).status_code == 200
    assert b.get(g["url"]).status_code == 502  # not connected yet
    b.put("/api/immich/url", json={"url": immich.url})
    b.put("/api/immich/key", json={"key": "full-key"})
    assert b.get(g["url"]).content.startswith(b"the original")
