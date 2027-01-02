from auth_helpers import PASSWORD, all_routes, other
from helpers import old_db


def test_everything_needs_a_login(make_app):
    c = make_app(sign_in=False)
    c.post("/api/auth/setup", json={"name": "A", "username": "anna", "password": PASSWORD})
    stranger = other(c)
    public = {"/", "/sw.js", "/healthz", "/api/auth/state", "/api/auth/login", "/api/auth/setup"}
    # calendar apps and grandparents can't sign in: the address holds a secret
    own_check = {"/calendar/{token}.ics", "/shared/{token}/book", "/shared/{token}/media/{uid}",
                 "/shared/{token}/media/{uid}/thumb", "/shared/{token}/media/{uid}/view"}
    public.add("/shared/{token}")  # an empty page; what it shows comes from /book
    checked = 0
    for method, path in all_routes(c.app):
        if path in public:
            continue
        url = path.replace("{", "").replace("}", "")
        r = stranger.request(method, url)
        assert r.status_code == (404 if path in own_check else 401), (method, path, r.status_code)
        checked += 1
    assert checked > 60
    assert stranger.get("/api/media/../events").status_code == 401
    assert stranger.get("/static/../api/events").status_code == 401
    assert stranger.get("/calendar/../api/events").status_code == 401
    assert stranger.get("/calendar/%2e%2e/api/events").status_code in (401, 404)
    assert stranger.get("/shared/%2e%2e/api/events").status_code in (401, 404)
    assert stranger.get("/shared/../api/events").status_code == 401
    assert stranger.get("/").status_code == 200
    assert stranger.get("/static/app.js").status_code == 200


def test_locked_before_setup_even_with_old_data(make_app):
    c = make_app(prepare=old_db, sign_in=False)
    assert c.get("/api/auth/state").json() == {"setup_needed": True, "me": None}
    assert c.get("/api/events").status_code == 401
    # taking the name of someone already in the data links to that person
    me = c.post("/api/auth/setup", json={"name": "ann", "username": "Ann.K", "password": PASSWORD}).json()
    assert (me["person_id"], me["username"], me["role"]) == (1, "ann.k", "admin")
    assert len(c.get("/api/events").json()) == 4
    assert other(c).post("/api/auth/setup", json={"name": "x", "username": "evil", "password": PASSWORD}).status_code == 409


def test_login_logout(client):
    b = other(client)
    for bad in ({"username": "tester", "password": "wrong-pass"}, {"username": "nobody", "password": PASSWORD}):
        r = b.post("/api/auth/login", json=bad)
        assert (r.status_code, r.json()["detail"]) == (401, "Wrong username or password")
    r = b.post("/api/auth/login", json={"username": " Tester ", "password": PASSWORD})
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "secure" not in cookie
    saved = b.cookies["mychild_session"]
    b.post("/api/auth/logout")
    b.cookies.set("mychild_session", saved)
    assert b.get("/api/events").status_code == 401  # ended on the server, not just forgotten by the browser
    https = other(client, **{"X-Forwarded-Proto": "https"}).post("/api/auth/login", json={"username": "tester", "password": PASSWORD})
    assert "secure" in https.headers["set-cookie"].lower()


def test_password_guessing_is_slowed_down(client):
    b = other(client)
    codes = [b.post("/api/auth/login", json={"username": "tester", "password": f"guess-{i}"}).status_code for i in range(6)]
    assert codes == [401] * 5 + [429]
    assert b.post("/api/auth/login", json={"username": "tester", "password": PASSWORD}).status_code == 429


def test_forged_requests_are_refused(client):
    client.headers.pop("X-Requested-With")
    assert client.post("/api/events", json={"chore_type": "bath"}).status_code == 403
    assert client.post("/api/auth/logout").status_code == 403
    assert client.post("/api/auth/login", json={"username": "tester", "password": PASSWORD}).status_code == 403
    assert client.get("/api/events").json() == []


def test_real_password_hash(make_app):
    c = make_app(sign_in=False, fast_hashing=False)
    c.post("/api/auth/setup", json={"name": "A", "username": "anna", "password": "пароль-123"})
    b = other(c)
    assert b.post("/api/auth/login", json={"username": "anna", "password": "пароль-124"}).status_code == 401
    assert b.post("/api/auth/login", json={"username": "anna", "password": "пароль-123"}).status_code == 200
    from app.auth import hash_password

    assert hash_password("x").startswith("scrypt$32768$8$3$") and hash_password("x") != hash_password("x")
