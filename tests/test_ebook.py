"""The electronic book, private links to it, and the words and photos of a month."""
import io
import json
import re
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from tests.test_reminders import phone  # noqa: F401

MP4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 200


def photo(c, size=(300, 200)):
    out = io.BytesIO()
    Image.new("RGB", size, (90, 120, 150)).save(out, "JPEG")
    r = c.post("/api/media", content=out.getvalue(), headers={"X-Filename": "a.jpg"})
    assert r.status_code == 200, r.text
    return r.json()["uid"]


def video(c):
    return c.post("/api/media", content=MP4, headers={"X-Filename": "a.mp4"}).json()["uid"]


def moment(c, day, *media, **more):
    r = c.post("/api/moments", json={"kind": "memory", "date": str(day), "media": list(media), **more})
    assert r.status_code == 200, r.text
    return r.json()


def born(c, day):
    assert c.put("/api/profile", json={"name": "Mia", "birth_date": str(day), "timezone": "UTC", "birth_weight_g": 3400}).status_code == 200


@pytest.fixture
def guest(client):
    """Somebody without an account."""
    return TestClient(client.app)


def test_volumes_and_videos(client):
    c = client
    assert c.get("/api/ebook").json()["part"] is None
    born(c, "2024-02-29")
    clip, pic = video(c), photo(c)
    moment(c, "2024-01-01", title="Waiting")
    moment(c, "2024-05-01", clip)
    moment(c, "2025-02-27", pic, title="Almost one")
    moment(c, "2025-02-28", title="One!")  # the birthday when there is no 29th
    moment(c, "2025-03-01", kind="health", title="Private")
    c.put("/api/book", json={"captions": {pic: "Cake"}, "dedications": {"life-0": "For you"}})
    c.put("/api/month?month=2024-05", json={"words": "  May was warm.  "})
    c.put("/api/month?month=life-0", json={"words": "What a year"})
    new = c.get("/api/ebook").json()
    assert [(v["part"], v["count"]) for v in new["volumes"]] == [("life-0", 3), ("life-1", 1)]
    assert (new["part"], [m["title"] for m in new["moments"]]) == ("life-1", ["One!"])
    first = c.get("/api/ebook?part=life-0").json()
    assert [m["title"] for m in first["moments"]] == ["Waiting", "", "Almost one"]
    assert first["moments"][1]["files"][0]["kind"] == "video"
    assert first["moments"][2]["files"][0]["caption"] == "Cake" and first["cover"]["uid"] == pic
    assert (first["dedication"], first["born"]["weight_g"]) == ("For you", 3400)
    assert {w["of"]: w["words"] for w in first["words"]} == {"2024-05": "May was warm.", "life-0": "What a year"}
    may = c.get("/api/ebook?part=2024-05").json()
    assert (len(may["moments"]), [w["of"] for w in may["words"]]) == (1, ["2024-05"])
    assert c.get("/api/ebook?part=life-7").status_code == 404
    assert c.get("/api/ebook?part=../x").status_code == 422


def test_years_without_a_birth_date(client):
    moment(client, "2023-05-01", title="a")
    moment(client, "2025-05-01", title="b")
    moment(client, "2020-01-01", title="c", date_precision="unknown")
    got = client.get("/api/ebook").json()
    assert [v["part"] for v in got["volumes"]] == ["2023", "2025"]
    assert sorted(m["title"] for m in got["moments"]) == ["b", "c"]


def test_a_private_link(client, guest):
    c = client
    born(c, "2024-01-10")
    shown, hidden, other, doctor, clip = photo(c), photo(c), photo(c), photo(c), video(c)
    moment(c, "2024-03-05", shown, hidden, clip, title="March")
    left_out = moment(c, "2024-03-06", title="Not for everybody")
    moment(c, "2024-04-05", other, title="April")
    moment(c, "2024-03-07", doctor, kind="health", title="Rash")
    c.put("/api/book", json={"hidden": [hidden, left_out["uid"]]})
    c.post("/api/events", json={"chore_type": "diaper", "data": {"pee": True}})

    march = c.post("/api/shares", json={"part": "2024-03", "name": " Grandma "}).json()
    assert (march["name"], len(march["token"])) == ("Grandma", 43)
    page = guest.get(march["path"])
    assert page.status_code == 200 and "Mia" not in page.text
    assert page.headers["referrer-policy"] == "no-referrer" and "noindex" in page.headers["x-robots-tag"]
    assert "script-src 'self'" in page.headers["content-security-policy"]
    got = guest.get(march["path"] + "/book").json()
    assert [m["title"] for m in got["moments"]] == ["March"] and got["numbers"] == {}
    assert [f["uid"] for f in got["moments"][0]["files"]] == [shown, clip]
    # a guest sees nothing beyond it, also with the right address
    for uid, code in ((shown, 200), (clip, 200), (hidden, 404), (other, 404), (doctor, 404), ("0" * 32, 404), ("x", 404)):
        assert guest.get(f"{march['path']}/media/{uid}").status_code == code, uid
    for kind in ("thumb", "view"):
        assert guest.get(f"{march['path']}/media/{shown}/{kind}").headers["content-type"] == "image/jpeg"
        assert guest.get(f"{march['path']}/media/{other}/{kind}").status_code == 404
    assert guest.get(f"{march['path']}/media/{clip}", headers={"Range": "bytes=0-9"}).status_code == 206
    for part in ("2024-04", "life-0"):
        assert guest.get(f"{march['path']}/book?part={part}").status_code == 404
    for path in ("/api/shares", "/api/ebook", f"/api/media/{shown}", "/api/moments"):
        assert guest.get(path).status_code == 401
    write = {"X-Requested-With": "MyChild"}
    for method in ("POST", "PUT", "DELETE"):
        assert guest.request(method, march["path"] + "/book", headers=write).status_code == 405

    everything = c.post("/api/shares", json={"part": None, "like_book": False, "days": None}).json()
    got = guest.get(everything["path"] + "/book").json()
    assert [m["title"] for m in got["moments"]] == ["March", "Not for everybody", "April"]
    assert guest.get(f"{everything['path']}/media/{hidden}").status_code == 200
    assert guest.get(f"{everything['path']}/media/{doctor}").status_code == 404

    seen = {x["id"]: x["seen"] for x in c.get("/api/shares").json()}
    assert len(seen) == 2 and all(seen.values())
    assert c.delete(f"/api/shares/{march['id']}").status_code == 200
    assert guest.get(march["path"] + "/book").status_code == 404
    assert guest.get(f"{march['path']}/media/{shown}").status_code == 404
    assert c.delete(f"/api/shares/{march['id']}").status_code == 404
    assert guest.get("/shared/" + "a" * 43 + "/book").status_code == 404
    assert guest.get("/shared/x/book").status_code == 404


def test_links_run_out_and_stay_with_their_child(client, guest, monkeypatch):
    c = client
    moment(c, "2024-03-05", title="One")
    link = c.post("/api/shares", json={"days": 31}).json()
    two = {"X-Child": str(c.post("/api/children", json={"name": "Two"}).json()["id"])}
    c.post("/api/moments", json={"kind": "memory", "date": "2024-03-06", "title": "Theirs"}, headers=two)
    assert c.get("/api/shares", headers=two).json() == []
    # the child of the link, whatever the guest asks for
    assert [m["title"] for m in guest.get(link["path"] + "/book", headers=two).json()["moments"]] == ["One"]
    from app import share

    later = share.utcnow() + timedelta(days=32)
    monkeypatch.setattr(share, "utcnow", lambda: later)
    assert guest.get(link["path"] + "/book").status_code == 404
    assert c.get("/api/shares").json()[0]["over"] is True


def test_who_may_share(client):
    c = client
    c.post("/api/auth/accounts", json={"name": "Gran", "username": "gran", "password": "test-pass-2", "role": "viewer"})
    viewer = TestClient(c.app, headers={"X-Requested-With": "MyChild"})
    assert viewer.post("/api/auth/login", json={"username": "gran", "password": "test-pass-2"}).status_code == 200
    assert viewer.get("/api/ebook").status_code == 200
    assert viewer.get("/api/shares").status_code == 403
    assert viewer.post("/api/shares", json={}).status_code == 403
    assert viewer.put("/api/month?month=2024-03", json={"words": "x"}).status_code == 403


def test_links_stay_out_of_backups(client):
    import zipfile

    link = client.post("/api/shares", json={}).json()
    raw = client.get("/api/backup").content
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        db = next(z.read(n) for n in z.namelist() if n.endswith(".db"))
    assert link["token"].encode() not in db


def test_own_words_and_photos_of_a_month(client):
    c = client
    a, b = photo(c), photo(c)
    moment(c, "2024-03-05", a, favorite=True)
    moment(c, "2024-03-09", b)
    get = lambda: c.get("/api/month?month=2024-03").json()  # noqa: E731
    assert ([p["file"]["uid"] for p in get()["photos"]], get()["chosen"]) == ([a, b], [])
    assert c.put("/api/month?month=2024-03", json={"photos": [b, b]}).status_code == 200
    assert c.put("/api/month?month=2024-03", json={"words": "Mud everywhere"}).status_code == 200
    s = get()
    assert ([p["file"]["uid"] for p in s["photos"]], s["words"]) == ([b], "Mud everywhere")
    c.put("/api/month?month=2024-03", json={"photos": ["f" * 32]})  # deleted since
    assert len(get()["photos"]) == 2
    c.put("/api/month?month=2024-03", json={"photos": [], "words": ""})
    assert (get()["chosen"], get()["words"]) == ([], "")
    for bad in ({"photos": ["x"]}, {"photos": [a] * 31}, {"words": "x" * 5001}):
        assert c.put("/api/month?month=2024-03", json=bad).status_code == 422
    assert c.put("/api/month?month=2024-3", json={"words": "x"}).status_code == 422


def test_the_year_on_the_birthday(phone):  # noqa: F811
    c = phone
    born(c, "2024-02-29")
    c.post("/api/events", json={"chore_type": "weight", "timestamp": "2024-08-01T12:00:00Z", "data": {"weight_g": 7400}})
    moment(c, "2024-06-01", photo(c), kind="milestone", title="Laughed")
    for month in range(3, 9):  # many from one month must not crowd out the others
        for day in range(1, 5):
            moment(c, date(2024, month, day), photo(c))
    s = c.get("/api/month?month=life-0").json()
    assert (s["year"], s["from"], s["to"], s["before"]) == (0, "2024-02-29", "2025-02-27", None)
    assert len(s["photos"]) == 12
    assert [x["change"] for x in s["growth"] if x["key"] == "weight"] == [4000]
    assert c.get("/api/month?month=life-900").status_code == 400

    at = datetime(2025, 2, 28, 9, 16, tzinfo=UTC)
    (sent,) = [x for x in c.run(at) if "🎂 1 year" in x[0]]
    assert sent[0] == "🎂 1 year old! This is how the year was" and "⭐ Laughed" in sent[1]
    assert [g for g in c.got if g["title"] == sent[0]][0]["url"].endswith("#story/month/life-0")
    assert not [x for x in c.run(at + timedelta(days=1)) if "This is how" in x[0]]
    c.put("/api/month?month=life-0", json={"words": "You learned to laugh"})
    assert c.get("/api/month?month=life-0").json()["words"] == "You learned to laugh"


def test_the_shared_page_loads_only_what_it_has(client, guest):
    page = guest.get("/shared/" + "a" * 43).text
    files = re.findall(r'/static/([\w.-]+)\?v=', page)
    assert {"shared.js", "basics.js", "collage.js", "ebook.js", "ebook.css"} <= set(files)
    for name in files:
        assert guest.get(f"/static/{name}").status_code == 200
    assert json.dumps(files).count("app.js") == 0
