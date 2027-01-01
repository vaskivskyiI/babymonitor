from starlette.testclient import TestClient

PASSWORD = "test-pass-1"


def other(c, **headers):
    """A second browser talking to the same server."""
    return TestClient(c.app, headers={"X-Requested-With": "MyChild", **headers})


def add_account(c, username, role):
    r = c.post("/api/auth/accounts", json={"name": username, "username": username, "password": PASSWORD, "role": role})
    assert r.status_code == 200, r.text
    browser = other(c)
    assert browser.post("/api/auth/login", json={"username": username, "password": PASSWORD}).status_code == 200
    return r.json(), browser


def all_routes(app):
    for route in app.routes:
        for method in getattr(route, "methods", None) or ():
            yield method, route.path
