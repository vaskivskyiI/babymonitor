import io
import zipfile

import pytest
from fake_immich import FakeImmich, _id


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
    assert c.get("/api/immich").json() == {"url": None, "connected": False}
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
    assert c.get("/api/immich").json() == {"url": other.url, "connected": False}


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
    assert [(i["kind"], i["taken_at"]) for i in day] == [("video", "2026-10-05T10:20")]
    night = c.get("/api/immich/assets?since=2026-10-04&until=2026-10-04").json()["items"]
    assert [i["id"] for i in night] == [_id(204)]  # by the local clock, not UTC
    assert c.get("/api/immich/assets?since=yesterday").status_code == 422
    assert c.get("/api/immich/assets?album=../../x").status_code == 422
    thumb = c.get(f"/api/immich/assets/{_id(1)}/thumb")
    assert thumb.headers["content-type"] == "image/webp"
    assert c.get(f"/api/immich/assets/{_id(999)}/thumb").status_code == 404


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
    assert eve.get("/api/immich").json() == {"url": immich.url, "connected": False}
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
