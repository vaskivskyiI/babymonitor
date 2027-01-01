"""Every test gets its own server process state: a temp folder, a fresh
database and freshly imported app modules (DB_PATH is read at import time)."""
import sys

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def make_app(tmp_path, monkeypatch):
    clients = []

    def start(name="a", prepare=None, sign_in=True, fast_hashing=True):
        folder = tmp_path / name
        folder.mkdir(exist_ok=True)
        db = folder / "babymonitor.db"
        if prepare:
            prepare(db)
        monkeypatch.setenv("DB_PATH", str(db))
        for mod in [m for m in sys.modules if m == "app" or m.startswith("app.")]:
            del sys.modules[mod]
        from app.main import app

        if fast_hashing:  # the real setting is slow on purpose
            from app import auth

            monkeypatch.setitem(auth._SCRYPT, "n", 16)
            monkeypatch.setitem(auth._SCRYPT, "p", 1)
        client = TestClient(app, headers={"X-Requested-With": "MyChild"})
        client.__enter__()
        client.folder = folder
        clients.append(client)
        if sign_in:
            r = client.post("/api/auth/setup", json={"name": "Tester", "username": "tester", "password": "test-pass-1"})
            assert r.status_code == 200, r.text
        return client

    yield start
    for c in clients:
        c.__exit__(None, None, None)


@pytest.fixture
def client(make_app):
    return make_app()
