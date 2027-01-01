import sqlite3

import pytest
from auth_helpers import PASSWORD, add_account, other
from starlette.testclient import TestClient


def test_roles(client):
    _, member = add_account(client, "mem", "member")
    _, viewer = add_account(client, "gran", "viewer")
    m = member.post("/api/moments", json={"title": "x"}).json()
    assert viewer.get("/api/moments").json()[0]["title"] == "x"
    for method, path, body in [
        ("POST", "/api/moments", {"title": "y"}), ("PUT", f"/api/moments/{m['id']}", {"title": "y"}),
        ("DELETE", f"/api/moments/{m['id']}", None), ("POST", "/api/events", {"chore_type": "bath"}),
        ("PUT", "/api/profile", {"name": "z"}), ("POST", "/api/people", {"name": "z"}), ("POST", "/api/media", None),
    ]:
        assert viewer.request(method, path, json=body).status_code == 403, path
    for c in (member, viewer):
        assert c.get("/api/backup").status_code == 403
        assert c.get("/api/backup/").status_code in (307, 403, 404)
        assert c.post("/api/import").status_code == 403
        assert c.get("/api/auth/accounts").status_code == 403
        assert c.post("/api/auth/accounts", json={"name": "q", "username": "qq", "password": PASSWORD}).status_code == 403
        assert c.put("/api/auth/accounts/1", json={"role": "viewer"}).status_code == 403
        assert c.delete("/api/auth/accounts/1").status_code == 403
    assert viewer.post("/api/auth/password", json={"current": PASSWORD, "new": "another-pass"}).status_code == 200


def test_last_admin_stays(client):
    me = client.get("/api/auth/state").json()["me"]
    assert client.put(f"/api/auth/accounts/{me['id']}", json={"role": "member"}).status_code == 409
    assert client.delete(f"/api/auth/accounts/{me['id']}").status_code == 409
    acc, _ = add_account(client, "second", "admin")
    assert client.put(f"/api/auth/accounts/{me['id']}", json={"role": "member"}).status_code == 200


def test_reset_and_removal_sign_people_out(client):
    acc, b = add_account(client, "mem", "member")
    client.put(f"/api/auth/accounts/{acc['id']}", json={"password": "brand-new-1"})
    assert b.get("/api/events").status_code == 401
    b.post("/api/auth/login", json={"username": "mem", "password": "brand-new-1"})
    assert b.get("/api/events").status_code == 200
    b.post("/api/moments", json={"title": "kept", "person_id": acc["person_id"]})
    assert client.delete(f"/api/people/{acc['person_id']}").status_code == 409
    client.delete(f"/api/auth/accounts/{acc['id']}")
    assert b.get("/api/events").status_code == 401
    assert client.get("/api/moments").json()[0]["person_name"] == "mem"


def test_changing_password_keeps_only_this_device(client):
    b = other(client)
    b.post("/api/auth/login", json={"username": "tester", "password": PASSWORD})
    assert client.post("/api/auth/password", json={"current": "nope-nope", "new": "new-pass-22"}).status_code == 400
    assert client.post("/api/auth/password", json={"current": PASSWORD, "new": "short"}).status_code == 400
    assert client.post("/api/auth/password", json={"current": PASSWORD, "new": "new-pass-22"}).status_code == 200
    assert client.get("/api/events").status_code == 200
    assert b.get("/api/events").status_code == 401


def test_api_key(client):
    made = client.post("/api/auth/keys", json={"name": "Home Assistant"}).json()
    ha = TestClient(client.app, headers={"Authorization": f"Bearer {made['key']}"})
    assert ha.post("/api/events", json={"chore_type": "bath"}).status_code == 200  # no browser header needed
    assert ha.get("/api/status").status_code == 200
    # even an admin's key can't manage accounts or take everything at once
    for method, path in [("GET", "/api/backup"), ("GET", "/api/auth/accounts"), ("POST", "/api/auth/keys"), ("GET", "/api/auth/tokens")]:
        assert ha.request(method, path, json={"name": "x"} if method == "POST" else None).status_code == 403, path
    wrong = TestClient(client.app, headers={"Authorization": "Bearer mck_nope"}, cookies=dict(client.cookies))
    assert wrong.get("/api/status").status_code == 401
    listed = client.get("/api/auth/tokens").json()
    assert {t["kind"] for t in listed} == {"session", "key"} and "key" not in listed[0]
    client.delete(f"/api/auth/tokens/{made['id']}")
    assert ha.get("/api/status").status_code == 401


def test_cannot_touch_someone_elses_devices(client):
    _, b = add_account(client, "mem", "member")
    mine = next(t for t in client.get("/api/auth/tokens").json() if t["current"])
    assert b.delete(f"/api/auth/tokens/{mine['id']}").status_code == 404


def test_signing_out_stops_notifications(client):
    _, b = add_account(client, "mem", "member")
    sub = {"endpoint": "https://push.example/1", "keys": {"p256dh": "a", "auth": "b"}}
    b.post("/api/push/subscribe", json=sub)
    assert client.get("/api/auth/state").status_code == 200
    b.post("/api/auth/logout")
    from app.db import SessionLocal
    from app.models import PushSubscription

    with SessionLocal() as db:
        assert db.query(PushSubscription).count() == 0


def test_idle_session_expires(client):
    from datetime import datetime

    from app.db import SessionLocal
    from app.models import AuthToken

    with SessionLocal() as db:
        db.query(AuthToken).update({"last_used_at": datetime(2020, 1, 1)})
        db.commit()
    assert client.get("/api/events").status_code == 401


def test_nothing_usable_in_database_or_backup(client, tmp_path):
    key = client.post("/api/auth/keys", json={"name": "HA"}).json()["key"]
    client.post("/api/push/subscribe", json={"endpoint": "https://push.example/secret", "keys": {"p256dh": "a", "auth": "b"}})
    raw = (client.folder / "babymonitor.db").read_bytes()
    for secret in (PASSWORD, key, client.cookies["mychild_session"]):
        assert secret.encode() not in raw
    import io
    import zipfile

    data = zipfile.ZipFile(io.BytesIO(client.get("/api/backup").content)).read("mychild.db")
    for trace in (b"scrypt$", b"push.example", b"private"):
        assert trace not in data, trace
    (tmp_path / "x.db").write_bytes(data)
    conn = sqlite3.connect(tmp_path / "x.db")
    assert conn.execute("SELECT count(*) FROM people").fetchone() == (1,)
    conn.close()


@pytest.mark.parametrize("bad", [
    {"username": "a b", "password": PASSWORD}, {"username": "x", "password": PASSWORD},
    {"username": "fine", "password": "short"}, {"username": "tester", "password": PASSWORD},
    {"username": "fine", "password": PASSWORD, "role": "king"},
])
def test_bad_accounts(client, bad):
    assert client.post("/api/auth/accounts", json={"name": "N", **bad}).status_code in (400, 409)


def test_password_reset_on_the_server(client, monkeypatch):
    import getpass

    from app.auth import _reset_from_terminal

    monkeypatch.setattr(getpass, "getpass", lambda _: "from-terminal")
    assert _reset_from_terminal("nobody") == 1
    assert _reset_from_terminal("Tester") == 0
    assert client.get("/api/events").status_code == 401
    assert client.post("/api/auth/login", json={"username": "tester", "password": "from-terminal"}).status_code == 200
