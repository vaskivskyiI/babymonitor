"""The child's picture, the days as strips and the story in two parts."""
import io
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image

from helpers import jpeg, upload


def half_and_half():
    """Left half red, right half blue."""
    img, buf = Image.new("RGB", (1000, 500), (220, 0, 0)), io.BytesIO()
    img.paste((0, 0, 220), (500, 0, 1000, 500))
    img.save(buf, "JPEG", quality=95)
    return buf.getvalue()


def colour(client, url):
    res = client.get(url)
    assert res.status_code == 200 and res.headers["content-type"] == "image/jpeg"
    img = Image.open(io.BytesIO(res.content))
    assert img.size == (480, 480)
    return img.getpixel((240, 240))


def test_child_photo(client):
    child = client.get("/api/children").json()[0]
    assert child["photo_url"] is None
    path = f"/api/children/{child['id']}/photo"
    assert client.get(path).status_code == 404

    uid = upload(client, half_and_half()).json()["uid"]
    first = client.put(path, json={"media": uid, "left": 0.5, "top": 0, "size": 1}).json()["photo_url"]
    assert client.get("/api/children").json()[0]["photo_url"] == first
    assert colour(client, first)[2] > 180
    # out of the picture: moved back inside
    second = client.put(path, json={"media": uid, "left": 0, "top": 0.9, "size": 0.6}).json()["photo_url"]
    assert second != first and colour(client, second)[0] > 180
    # its own copy: the upload can go, and no old picture stays behind
    assert client.delete(f"/api/media/{uid}").status_code == 200
    colour(client, second)
    assert len(list((client.folder / "media").iterdir())) == 1

    assert client.put(path, json={"media": "0" * 32}).status_code == 404
    assert client.delete(path).json() == {"photo_url": None}
    assert client.get(path).status_code == 404
    assert not list((client.folder / "media").iterdir())


def test_child_photo_is_in_the_backup(make_app):
    a = make_app("a")
    child = a.get("/api/children").json()[0]
    uid = upload(a, jpeg(color=(0, 180, 0))).json()["uid"]
    a.put(f"/api/children/{child['id']}/photo", json={"media": uid})
    backup = a.get("/api/backup").content

    b = make_app("b")
    for _ in range(2):
        res = b.post("/api/import", content=backup, headers={"X-Filename": "backup.zip"})
        assert res.status_code == 200, res.text
        assert colour(b, b.get("/api/children").json()[0]["photo_url"])[1] > 140


def test_day_events(client):
    now = datetime.now(timezone.utc).replace(microsecond=0)
    begin = now - timedelta(hours=9)
    for kind, at, data in (
        ("sleep", begin, {"ended_at": (begin + timedelta(hours=2)).isoformat()}),
        ("water", now - timedelta(hours=3), {"amount_ml": 80, "notes": "not needed here"}),
        ("water", now - timedelta(days=5), {"amount_ml": 10}),
    ):
        assert client.post("/api/events", json={"chore_type": kind, "timestamp": at.isoformat(), "data": data}).status_code == 200
    span = {"since": (now - timedelta(days=1)).isoformat(), "until": now.isoformat()}
    sleep, water = client.get("/api/day-events", params=span).json()
    assert sleep["chore_type"] == "sleep" and sleep["data"]["ended_at"]
    assert datetime.fromisoformat(sleep["timestamp"]) == begin
    assert water["data"] == {"amount_ml": 80}
    assert client.get("/api/day-events", params={**span, "since": (now - timedelta(days=90)).isoformat()}).status_code == 400


def test_story_in_parts(client):
    for day in range(1, 8):
        client.post("/api/moments", json={"title": str(day), "date": f"2026-03-0{day}"})
    client.delete(f"/api/moments/{client.get('/api/moments').json()[0]['id']}")
    titles = lambda query="": [m["title"] for m in client.get(f"/api/moments{query}").json()]  # noqa: E731
    everything = titles()
    assert everything == ["6", "5", "4", "3", "2", "1"]
    assert titles("?limit=2") == everything[:2]
    assert titles("?limit=2&oldest=true") == everything[-2:]
    story = client.get("/api/story").json()
    assert (story["moments"], story["files"]) == (6, 0)


def test_every_colour_theme_is_complete():
    static = Path(__file__).resolve().parent.parent / "app" / "static"
    names = re.findall(r"(\w+): \[", re.search(r"COLOR_THEMES = \{(.*?)\};", (static / "shell.js").read_text("utf-8")).group(1))
    css = (static / "style.css").read_text("utf-8")
    assert len(names) == 4
    variables = set()
    for name in names[1:]:  # the first one is the usual look
        manifest = json.loads((static / f"manifest-{name}.webmanifest").read_text("utf-8"))
        assert manifest["start_url"] == "/"  # the same app, only in other colours
        assert (static / f"icon-{name}.svg").exists() and len(manifest["icons"]) == 4
        for icon in manifest["icons"]:
            assert name in icon["src"]
            with Image.open(static / icon["src"].rsplit("/", 1)[1]) as img:
                assert f"{img.width}x{img.height}" == icon["sizes"]
        for dark in (':not([data-theme="dark"])', '[data-theme="dark"]'):
            block = css.split(f':root[data-colors="{name}"]{dark} {{', 1)[1].split("}", 1)[0]
            variables.add((dark, frozenset(re.findall(r"(--[\w-]+):", block))))
    assert len(variables) == 2  # every theme sets the same ones
