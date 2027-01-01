import io
from datetime import datetime, timedelta

from helpers import jpeg, old_db, upload
from PIL import Image


def test_upgrade_in_place_keeps_everything(make_app):
    c = make_app(prepare=old_db)
    assert len(c.get("/api/events").json()) == 4
    assert c.get("/api/profile").json()["name"] == "Mia"
    assert (c.folder / "babymonitor.db.pre-mychild.bak").exists()
    story = c.get("/api/story").json()
    assert story["chapters"][0]["tracking"]["counts"] == {"weight": 1, "vitamin_d": 1}
    june = story["chapters"][5]
    assert june["start"] == "2026-06-10"
    assert june["tracking"]["sums"]["sleep.duration_minutes"] == 480
    assert june["tracking"]["last"]["weight.weight_g"] == 6100
    kinds = {h["type"] for h in story["highlights"]}
    assert kinds == {"first", "longest_sleep", "weight_times"}


def test_fresh_install_makes_no_backup(client):
    assert not list(client.folder.glob("*.bak"))


def test_record_typical_and_custom(client):
    c = client
    r = c.post("/api/moments", json={"catalog_key": "walks", "date": "2026-11-02"})
    assert r.status_code == 200 and r.json()["kind"] == "milestone" and r.json()["category"] == "motor"
    assert c.post("/api/moments", json={"catalog_key": "walks"}).status_code == 409
    assert c.post("/api/moments", json={"kind": "milestone"}).status_code == 400
    assert c.post("/api/moments", json={"kind": "milestone", "title": "Ate a lemon", "category": "self"}).status_code == 200
    m = c.get("/api/milestones").json()
    walk = next(x for x in m["typical"] if x["key"] == "walks")
    assert walk["moment"]["date"] == "2026-11-02"
    assert [x["title"] for x in m["custom"]] == ["Ate a lemon"]
    c.put("/api/milestones/first_flight/hidden", json={"hidden": True})
    assert next(x for x in c.get("/api/milestones").json()["typical"] if x["key"] == "first_flight")["hidden"]


def test_milestone_without_a_date(client):
    c = client
    c.put("/api/profile", json={"birth_date": "2026-01-10"})
    r = c.post("/api/moments", json={"catalog_key": "walks", "date_precision": "unknown"})
    assert r.status_code == 200 and r.json()["date_precision"] == "unknown"
    walk = next(x for x in c.get("/api/milestones").json()["typical"] if x["key"] == "walks")
    assert walk["moment"]["id"] == r.json()["id"]
    # the day it was typed in counts for nothing
    assert c.get("/api/week").json()["moments"] == 0
    assert c.get("/api/siblings").json()["children"][0]["milestones"] == {}
    # a date can still be added later
    r = c.put(f"/api/moments/{r.json()['id']}", json={"date": "2026-11-01", "date_precision": "month"})
    assert r.json()["date_precision"] == "month"
    assert "walks" in c.get("/api/siblings").json()["children"][0]["milestones"]


def test_empty_or_invalid_moment_rejected(client):
    for bad in ({}, {"title": "  "}, {"title": "x", "time": "25:00"}, {"title": "x", "date_precision": "week"},
                {"catalog_key": "nope"}, {"title": "x", "kind": "nope"}, {"title": "x", "media": ["nope"]}):
        assert client.post("/api/moments", json=bad).status_code == 400, bad
    assert client.get("/api/moments").json() == []


def test_partial_update_leaves_the_rest(client):
    m = client.post("/api/moments", json={"title": "A", "story": "S", "place": "P", "time": "10:30"}).json()
    r = client.put(f"/api/moments/{m['id']}", json={"favorite": True}).json()
    assert (r["title"], r["story"], r["place"], r["time"], r["favorite"]) == ("A", "S", "P", "10:30", True)


def test_delete_and_restore(client):
    m = client.post("/api/moments", json={"catalog_key": "waves"}).json()
    client.delete(f"/api/moments/{m['id']}")
    assert client.get("/api/moments").json() == []
    assert len(client.get("/api/moments?deleted=true").json()) == 1
    again = client.post("/api/moments", json={"catalog_key": "waves"}).json()
    assert client.post(f"/api/moments/{m['id']}/restore").status_code == 409
    client.delete(f"/api/moments/{again['id']}")
    assert client.post(f"/api/moments/{m['id']}/restore").status_code == 200


def test_photo_upload(client):
    body = jpeg("2026:05:12 14:03:22")
    f = upload(client, body, "%D0%BC%D0%B0%D0%BC%D0%B0.jpg").json()
    assert (f["kind"], f["taken_at"], f["width"], f["filename"]) == ("image", "2026-05-12T14:03", 3000, "мама.jpg")
    assert client.get(f["url"]).content == body  # the original is untouched
    assert max(Image.open(io.BytesIO(client.get(f["thumb_url"]).content)).size) == 640
    assert max(Image.open(io.BytesIO(client.get(f["view_url"]).content)).size) == 2048


def test_iphone_photo_gets_a_preview(client):
    import pillow_heif

    pillow_heif.register_heif_opener()
    buf = io.BytesIO()
    Image.new("RGB", (800, 600), (10, 120, 90)).save(buf, "HEIF")
    f = upload(client, buf.getvalue(), "IMG_1.HEIC").json()
    assert f["mime"] == "image/heic" and f["thumb_url"] and f["view_url"].endswith("/view")


def test_upload_rejects_other_files(client):
    for body in (b"<html><script>alert(1)</script>", b"<svg xmlns='http://www.w3.org/2000/svg'/>", b"MZ\x90", b""):
        assert upload(client, body, "a.jpg").status_code == 415
    assert client.post("/api/media", content=jpeg()).status_code == 400  # no X-Filename
    assert list((client.folder / "media").iterdir()) == []


def test_video_ranges_and_poster(client):
    body = b"\x00\x00\x00\x18ftypmp42" + bytes(range(256)) * 10
    v = upload(client, body, "v.mp4").json()
    assert v["kind"] == "video" and v["thumb_url"] is None
    get = lambda r: client.get(v["url"], headers={"Range": r})
    r = get("bytes=0-1")
    assert (r.status_code, r.content, r.headers["content-range"]) == (206, body[:2], f"bytes 0-1/{len(body)}")
    assert get("bytes=100-").content == body[100:]
    assert get("bytes=-5").content == body[-5:]
    assert get(f"bytes={len(body)}-").status_code == 416
    p = client.put(v["url"] + "/poster", content=jpeg(size=(320, 180)), headers={"X-Filename": "p"}).json()
    assert p["thumb_url"] and p["width"] == 320


def test_media_attach_detach_and_purge(client):
    a, b = upload(client, jpeg()).json(), upload(client, jpeg()).json()
    m = client.post("/api/moments", json={"media": [b["uid"], a["uid"]]}).json()
    assert [x["uid"] for x in m["media"]] == [b["uid"], a["uid"]]
    assert client.delete(a["url"]).status_code == 409
    assert client.post("/api/moments", json={"media": [a["uid"]]}).status_code == 409
    client.put(f"/api/moments/{m['id']}", json={"media": [a["uid"]]})

    from app.db import SessionLocal
    from app.models import Media, Moment
    from app.moments import purge_expired

    db = SessionLocal()
    purge_expired(db)
    assert db.query(Media).count() == 2  # still within the grace period
    long_ago = datetime(2020, 1, 1)
    db.query(Media).filter(Media.uid == b["uid"]).update({"detached_at": long_ago})
    db.commit()
    purge_expired(db)
    assert client.get(b["url"]).status_code == 404 and client.get(a["url"]).status_code == 200
    db.query(Moment).update({"deleted_at": long_ago})
    db.commit()
    purge_expired(db)
    db.close()
    assert list((client.folder / "media").iterdir()) == []


def test_deleting_a_person_keeps_moments(client):
    p = client.post("/api/people", json={"name": "Bo"}).json()
    m = client.post("/api/moments", json={"title": "x", "person_id": p["id"]}).json()
    assert m["person_name"] == "Bo"
    client.delete(f"/api/people/{p['id']}")
    assert client.get(f"/api/moments/{m['id']}").json()["person_id"] is None


def test_calendar_uses_local_days(make_app):
    c = make_app(prepare=old_db)
    c.post("/api/events", json={"chore_type": "diaper", "timestamp": "2026-06-30T22:30:00Z", "data": {"pee": True}})
    assert c.get("/api/calendar?year=2026&month=6").json()["days"] == {"2026-06-20": {"weight": 1, "sleep": 1}}
    assert c.get("/api/calendar?year=2026&month=7").json()["days"] == {"2026-07-01": {"diaper": 1}}


def test_month_arithmetic(client):
    from datetime import date

    from app.moments import add_months, age_in_months

    born = date(2026, 1, 31)
    assert [add_months(born, n) for n in (1, 2, 11, 12, 25)] == [
        date(2026, 2, 28), date(2026, 3, 31), date(2026, 12, 31), date(2027, 1, 31), date(2028, 2, 29)]
    for i in range(1500):  # every day falls in exactly the chapter that age_in_months says
        day = born + timedelta(days=i)
        n = age_in_months(born, day)
        assert add_months(born, n) <= day < add_months(born, n + 1)


def test_sending_a_photo_and_a_moment_again_adds_nothing(client):
    c, fid, mid = client, "a" * 32, "b" * 32
    headers = {"X-Filename": "IMG_1.jpg", "X-Upload-Id": fid}
    body = jpeg("2024:05:03 10:11:12")
    assert c.get(f"/api/media/{fid}/info").status_code == 404
    first = c.post("/api/media", content=body, headers=headers).json()
    again = c.post("/api/media", content=body, headers=headers)
    assert again.status_code == 200 and again.json() == first and first["uid"] == fid
    assert first["taken_at"] == "2024-05-03T10:11"
    assert c.get(f"/api/media/{fid}/info").json() == first
    assert not list((c.folder / "media").glob("*.part"))
    bad = {**headers, "X-Upload-Id": "../../x"}
    assert c.post("/api/media", content=body, headers=bad).status_code == 400

    moment = {"uid": mid, "date": "2024-05-03", "media": [fid]}
    one = c.post("/api/moments", json=moment).json()
    two = c.post("/api/moments", json=moment).json()
    assert one["id"] == two["id"] and one["uid"] == mid
    assert len(c.get("/api/moments").json()) == 1 and len(two["media"]) == 1
    assert c.post("/api/moments", json={**moment, "uid": "nope"}).status_code == 422


def test_known_files(client):
    c = client
    body = jpeg()
    f = upload(c, body, "IMG_2.jpg").json()
    ask = {"files": [{"name": "IMG_2.jpg", "size": len(body)}, {"name": "IMG_2.jpg", "size": 5}, {"name": "x.jpg", "size": len(body)}]}
    assert c.post("/api/media/known", json=ask).json() == {"known": []}  # uploaded, never saved
    m = c.post("/api/moments", json={"title": "x", "media": [f["uid"]]}).json()
    assert c.post("/api/media/known", json=ask).json() == {"known": [0]}
    c.delete(f"/api/moments/{m['id']}")
    assert c.post("/api/media/known", json=ask).json() == {"known": []}
