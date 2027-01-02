"""
Accounts, sign-in and access rules.

`AuthMiddleware` wraps the whole app and refuses everything that isn't on its
short public list, so a route added later is protected without anyone having
to remember to do it.

Three roles:
  * admin  - everything, including accounts, import and the full backup;
  * member - records, edits and changes settings;
  * viewer - sees everything, changes nothing (grandparents).

Two kinds of credential, both random 256-bit tokens stored only as a hash:
  * a browser session, in an HttpOnly cookie;
  * an API key for Home Assistant and scripts, sent as `Authorization: Bearer`.
    Keys never have admin rights, whoever made them.

The first account is created in the browser while none exist. A forgotten
password is reset by an admin, or on the server: `python -m app.auth <username>`.
"""
import asyncio
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sys
import threading
import time
from dataclasses import dataclass
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import SessionLocal, get_db
from app.models import Account, AuthToken, Person, PushSubscription, as_utc, utcnow

router = APIRouter(prefix="/api/auth")

COOKIE = "mychild_session"
# Browsers don't let another site send a custom header here without asking
# first, and this server never says yes: that is the protection against
# forged requests riding on the cookie.
CSRF_HEADER = b"x-requested-with"
CSRF_VALUE = b"mychild"
SESSION_DAYS = 180  # since last use
TOUCH_EVERY = timedelta(hours=1)
ROLES = ("admin", "member", "viewer")
USERNAME_RE = re.compile(r"^[^\s/\\]{2,40}$")
MIN_PASSWORD = 8

PUBLIC_PATHS = {"/", "/sw.js", "/healthz", "/api/auth/state", "/api/auth/login", "/api/auth/setup"}
PUBLIC_PREFIXES = ("/static/", "/calendar/", "/shared/")  # the last two check the token in their address
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
# the only things a viewer may change: their own sign-in and notifications
VIEWER_WRITES = ("/api/auth/", "/api/push/")
# (method or None for any, path)
ADMIN_ONLY = {(None, "/api/backup"), (None, "/api/import"), (None, "/api/restore"), (None, "/api/nightly")}
ADMIN_PREFIXES = ("/api/restore/", "/api/nightly/")


@dataclass(frozen=True)
class Identity:
    account_id: int
    person_id: Optional[int]
    username: str
    role: str  # effective: an admin's API key acts as a member
    token_id: int
    is_key: bool


# ---------- passwords & tokens ----------

_SCRYPT = {"n": 2**15, "r": 8, "p": 3}  # OWASP's 32 MB setting
_hashing = threading.BoundedSemaphore(2)  # each hash needs 32 MB: never many at once


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    with _hashing:
        digest = hashlib.scrypt(password.encode(), salt=salt, maxmem=2**26, dklen=32, **_SCRYPT)
    b64 = lambda raw: base64.b64encode(raw).decode()  # noqa: E731
    return f"scrypt${_SCRYPT['n']}${_SCRYPT['r']}${_SCRYPT['p']}${b64(salt)}${b64(digest)}"


def verify_password(password: str, stored: str) -> bool:
    _, n, r, p, salt, digest = stored.split("$")
    with _hashing:
        got = hashlib.scrypt(
            password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), maxmem=2**26, dklen=32
        )
    return hmac.compare_digest(got, base64.b64decode(digest))


_dummy_hash: str | None = None


def _waste_time(password: str) -> None:
    """Unknown usernames take as long as wrong passwords, so the response time
    doesn't reveal which names exist."""
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = hash_password(secrets.token_hex(8))
    verify_password(password, _dummy_hash)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _issue(db: Session, account: Account, kind: str, name: str) -> tuple[AuthToken, str]:
    token = ("mck_" if kind == "key" else "") + secrets.token_urlsafe(32)
    row = AuthToken(account_id=account.id, kind=kind, name=name[:120], token_hash=_token_hash(token), last_used_at=utcnow())
    db.add(row)
    db.flush()
    return row, token


def _revoke(db: Session, rows: list[AuthToken]) -> None:
    """A signed-out device must not keep receiving the reminders either."""
    ids = [r.id for r in rows]
    if ids:
        for sub in db.execute(select(PushSubscription).where(PushSubscription.token_id.in_(ids))).scalars().all():
            db.delete(sub)
    for r in rows:
        db.delete(r)


def _tokens(db: Session, account_id: int, kind: str | None = None) -> list[AuthToken]:
    stmt = select(AuthToken).where(AuthToken.account_id == account_id).order_by(AuthToken.last_used_at.desc())
    if kind:
        stmt = stmt.where(AuthToken.kind == kind)
    return list(db.execute(stmt).scalars())


def identify(token: str, kind: str) -> Identity | None:
    db = SessionLocal()
    try:
        found = db.execute(
            select(AuthToken, Account)
            .join(Account, Account.id == AuthToken.account_id)
            .where(AuthToken.token_hash == _token_hash(token), AuthToken.kind == kind)
        ).first()
        if found is None:
            return None
        row, account = found
        now, last = utcnow(), as_utc(row.last_used_at)
        if kind == "session" and last < now - timedelta(days=SESSION_DAYS):
            _revoke(db, [row])
            db.commit()
            return None
        identity = Identity(
            account_id=account.id,
            person_id=account.person_id,
            username=account.username,
            role="member" if kind == "key" and account.role == "admin" else account.role,
            token_id=row.id,
            is_key=kind == "key",
        )
        if last < now - TOUCH_EVERY:
            row.last_used_at = now
            db.commit()
        return identity
    finally:
        db.close()


# ---------- the gate ----------


class AuthMiddleware:
    """Plain ASGI, so uploads and downloads stream through untouched."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            return await self.app(scope, receive, send)
        if scope["type"] != "http":
            return  # no websockets here; closes the connection
        path, method = scope["path"], scope["method"]
        headers = dict(scope["headers"])
        bearer = headers.get(b"authorization", b"").decode("latin-1")
        by_key = bearer[:7].lower() == "bearer "
        if by_key:
            token = bearer[7:].strip()
        else:
            token = _session_cookie(headers)
        identity = await asyncio.to_thread(identify, token, "key" if by_key else "session") if token else None
        scope.setdefault("state", {})["identity"] = identity

        public = path in PUBLIC_PATHS or path.startswith(PUBLIC_PREFIXES)
        writes = method not in SAFE_METHODS
        problem = None
        if writes and not by_key and headers.get(CSRF_HEADER, b"").lower() != CSRF_VALUE:
            problem = (403, "Missing X-Requested-With header")
        elif public:
            pass
        elif identity is None:
            problem = (401, "Please sign in")
        elif (
            (None, path.rstrip("/")) in ADMIN_ONLY or path.startswith(ADMIN_PREFIXES)
        ) and identity.role != "admin":
            problem = (403, "Only an admin can do this")
        elif writes and identity.role == "viewer" and not path.startswith(VIEWER_WRITES):
            problem = (403, "This account can look but not change anything")
        if problem is None:
            return await self.app(scope, receive, send)
        status, detail = problem
        extra = [(b"www-authenticate", b"Bearer")] if status == 401 and by_key else []
        await send(
            {"type": "http.response.start", "status": status, "headers": [(b"content-type", b"application/json"), *extra]}
        )
        await send({"type": "http.response.body", "body": json.dumps({"detail": detail}).encode()})


def _session_cookie(headers: dict) -> str | None:
    """Not http.cookies: that gives up on the whole header at the first
    malformed cookie, and other apps on the same host share this header."""
    match = re.search(rf"(?:^|;\s*){COOKIE}=([\w-]+)", headers.get(b"cookie", b"").decode("latin-1"))
    return match.group(1) if match else None


def current(request: Request) -> Identity:
    identity = request.state.identity
    if identity is None:
        raise HTTPException(401, "Please sign in")
    return identity


def signed_in(who: Identity = Depends(current)) -> Identity:
    """For account management: a person at a browser, never an API key."""
    if who.is_key:
        raise HTTPException(403, "Not available with an API key")
    return who


def admin(who: Identity = Depends(signed_in)) -> Identity:
    if who.role != "admin":
        raise HTTPException(403, "Only an admin can do this")
    return who


# ---------- slowing down password guessing ----------

FREE_TRIES = 5
_failures: dict[tuple[str, str], tuple[int, float]] = {}  # (address, username) -> (count, blocked until)
_failures_lock = threading.Lock()


def _check_throttle(key: tuple[str, str]) -> None:
    with _failures_lock:
        wait = _failures.get(key, (0, 0))[1] - time.monotonic()
    if wait > 0:
        raise HTTPException(
            429, f"Too many attempts. Try again in {int(wait) + 1} s", headers={"Retry-After": str(int(wait) + 1)}
        )


def _note_failure(key: tuple[str, str]) -> None:
    with _failures_lock:
        now = time.monotonic()
        if len(_failures) > 5000:  # forget the ones long past
            for k in [k for k, (_, until) in _failures.items() if until < now - 3600]:
                del _failures[k]
        count = _failures.get(key, (0, 0))[0] + 1
        delay = min(900, 15 * 2 ** (count - FREE_TRIES)) if count >= FREE_TRIES else 0
        _failures[key] = (count, now + delay)


# ---------- API ----------


class LoginIn(BaseModel):
    username: str = Field(max_length=100)
    password: str = Field(max_length=200)


class SetupIn(LoginIn):
    name: str = Field(max_length=64)


class AccountIn(LoginIn):
    role: str = "member"
    person_id: Optional[int] = None  # an existing person without a login
    name: Optional[str] = Field(default=None, max_length=64)  # ...or a new one


class AccountPatch(BaseModel):
    role: Optional[str] = None
    password: Optional[str] = Field(default=None, max_length=200)


class PasswordIn(BaseModel):
    current: str = Field(max_length=200)
    new: str = Field(max_length=200)


class KeyIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)


def _username(raw: str) -> str:
    name = raw.strip().lower()
    if not USERNAME_RE.match(name):
        raise HTTPException(400, "The username needs 2 to 40 characters, without spaces")
    return name


def _check_password(password: str) -> None:
    if len(password) < MIN_PASSWORD:
        raise HTTPException(400, f"The password needs at least {MIN_PASSWORD} characters")


def _check_role(role: str) -> None:
    if role not in ROLES:
        raise HTTPException(400, f"role must be one of: {', '.join(ROLES)}")


def _person_named(db: Session, name: str) -> Person:
    """The household member with this name who has no login yet, or a new one."""
    name = name.strip()
    if not name:
        raise HTTPException(400, "Enter a name")
    linked = set(db.execute(select(Account.person_id)).scalars())
    for p in db.execute(select(Person)).scalars():
        if p.name.strip().casefold() == name.casefold() and p.id not in linked:
            return p
    last = db.execute(select(func.max(Person.sort_order))).scalar()
    person = Person(name=name, sort_order=0 if last is None else last + 1)
    db.add(person)
    db.flush()
    return person


def _device_name(request: Request) -> str:
    ua = request.headers.get("user-agent", "")
    system = next(
        (label for mark, label in (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"), ("Windows", "Windows"),
                                   ("Mac OS", "Mac"), ("Linux", "Linux")) if mark in ua), "")
    browser = next(
        (label for mark, label in (("Edg", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"), ("FxiOS", "Firefox"),
                                   ("CriOS", "Chrome"), ("Chrome/", "Chrome"), ("Safari/", "Safari")) if mark in ua), "")
    return " · ".join(x for x in (system, browser) if x) or "?"


def _sign_in(db: Session, request: Request, response: Response, account: Account) -> dict:
    _, token = _issue(db, account, "session", _device_name(request))
    db.commit()
    https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto", "").split(",")[0].strip() == "https"
    response.set_cookie(
        COOKIE, token, max_age=400 * 86400, httponly=True, secure=https, samesite="lax", path="/"
    )  # the server decides when it really ends, see SESSION_DAYS
    return _me(db, account)


def _me(db: Session, account: Account) -> dict:
    person = db.get(Person, account.person_id) if account.person_id else None
    return {
        "id": account.id,
        "username": account.username,
        "role": account.role,
        "person_id": account.person_id,
        "name": person.name if person else account.username,
    }


@router.get("/state")
def auth_state(request: Request, db: Session = Depends(get_db)):
    """Public: whether to show the app, the sign-in page or the first-run page."""
    who = request.state.identity
    if who is not None:
        return {"setup_needed": False, "me": _me(db, db.get(Account, who.account_id))}
    return {"setup_needed": db.execute(select(Account.id).limit(1)).first() is None, "me": None}


_setup_lock = threading.Lock()


@router.post("/setup")
def setup(body: SetupIn, request: Request, response: Response, db: Session = Depends(get_db)):
    """Create the first account (an admin). Only while there are none."""
    username = _username(body.username)
    _check_password(body.password)
    with _setup_lock:  # two people pressing the button at once: one wins
        if db.execute(select(Account.id).limit(1)).first() is not None:
            raise HTTPException(409, "An account already exists - please sign in")
        account = Account(
            username=username,
            password_hash=hash_password(body.password),
            role="admin",
            person_id=_person_named(db, body.name).id,
        )
        db.add(account)
        db.flush()
        return _sign_in(db, request, response, account)


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    username = body.username.strip().lower()
    key = (request.client.host if request.client else "", username)
    _check_throttle(key)
    account = db.execute(select(Account).where(Account.username == username)).scalars().first()
    if account is None:
        _waste_time(body.password)
    if account is None or not verify_password(body.password, account.password_hash):
        _note_failure(key)
        raise HTTPException(401, "Wrong username or password")
    with _failures_lock:
        _failures.pop(key, None)
    return _sign_in(db, request, response, account)


@router.post("/logout")
def logout(response: Response, who: Identity = Depends(signed_in), db: Session = Depends(get_db)):
    _revoke(db, [db.get(AuthToken, who.token_id)])
    db.commit()
    response.delete_cookie(COOKIE, path="/")
    response.headers["Clear-Site-Data"] = '"cache"'  # photos this browser kept (HTTPS only)
    return {"ok": True}


@router.post("/password")
def change_password(body: PasswordIn, who: Identity = Depends(signed_in), db: Session = Depends(get_db)):
    """Also signs out the account's other devices."""
    key = ("password", who.username)
    _check_throttle(key)
    account = db.get(Account, who.account_id)
    if not verify_password(body.current, account.password_hash):
        _note_failure(key)
        raise HTTPException(400, "The current password is wrong")
    _check_password(body.new)
    account.password_hash = hash_password(body.new)
    _revoke(db, [t for t in _tokens(db, account.id, "session") if t.id != who.token_id])
    db.commit()
    return {"ok": True}


# ----- own devices and API keys -----


@router.get("/tokens")
def list_tokens(who: Identity = Depends(signed_in), db: Session = Depends(get_db)):
    return [
        {
            "id": r.id,
            "kind": r.kind,
            "name": r.name,
            "created_at": as_utc(r.created_at),
            "last_used_at": as_utc(r.last_used_at),
            "current": r.id == who.token_id,
        }
        for r in _tokens(db, who.account_id)
    ]


@router.post("/keys")
def create_key(body: KeyIn, who: Identity = Depends(signed_in), db: Session = Depends(get_db)):
    """The key itself is in this answer only; it can't be shown again."""
    row, token = _issue(db, db.get(Account, who.account_id), "key", body.name.strip() or "API")
    db.commit()
    return {"id": row.id, "name": row.name, "key": token}


@router.post("/calendar")
def create_calendar_link(who: Identity = Depends(signed_in), db: Session = Depends(get_db)):
    """For a calendar app to subscribe to (app/calendar_feed.py). Like a key,
    it is shown only once, but it opens nothing except that list."""
    row, token = _issue(db, db.get(Account, who.account_id), "calendar", "Calendar")
    db.commit()
    return {"id": row.id, "path": f"/calendar/{token}.ics"}


@router.delete("/tokens/{token_id}")
def revoke_token(token_id: int, who: Identity = Depends(signed_in), db: Session = Depends(get_db)):
    row = db.get(AuthToken, token_id)
    if row is None or row.account_id != who.account_id:
        raise HTTPException(404, "Not found")
    _revoke(db, [row])
    db.commit()
    return {"ok": True}


# ----- other people's accounts (admins) -----


def _keep_an_admin(db: Session, account: Account) -> None:
    others = select(func.count(Account.id)).where(Account.role == "admin", Account.id != account.id)
    if account.role == "admin" and not db.execute(others).scalar():
        raise HTTPException(409, "There must be at least one admin")


def _account(db: Session, account_id: int) -> Account:
    row = db.get(Account, account_id)
    if row is None:
        raise HTTPException(404, "Account not found")
    return row


@router.get("/accounts")
def list_accounts(_: Identity = Depends(admin), db: Session = Depends(get_db)):
    return [_me(db, a) for a in db.execute(select(Account).order_by(Account.id)).scalars()]


@router.post("/accounts")
def create_account(body: AccountIn, _: Identity = Depends(admin), db: Session = Depends(get_db)):
    username = _username(body.username)
    _check_password(body.password)
    _check_role(body.role)
    if db.execute(select(Account.id).where(Account.username == username)).first():
        raise HTTPException(409, "This username is taken")
    if body.person_id is not None:
        person = db.get(Person, body.person_id)
        if person is None:
            raise HTTPException(404, "Person not found")
        if db.execute(select(Account.id).where(Account.person_id == person.id)).first():
            raise HTTPException(409, "This person already has a login")
    else:
        person = _person_named(db, body.name or "")
    account = Account(username=username, password_hash=hash_password(body.password), role=body.role, person_id=person.id)
    db.add(account)
    db.commit()
    return _me(db, account)


@router.put("/accounts/{account_id}")
def update_account(account_id: int, body: AccountPatch, who: Identity = Depends(admin), db: Session = Depends(get_db)):
    account = _account(db, account_id)
    if body.role is not None:
        _check_role(body.role)
        if body.role != "admin":
            _keep_an_admin(db, account)
        account.role = body.role
    if body.password is not None:
        if account.id == who.account_id:
            raise HTTPException(400, "Change your own password under your account")
        _check_password(body.password)
        account.password_hash = hash_password(body.password)
        _revoke(db, _tokens(db, account.id))  # whoever knew the old one is out
    db.commit()
    return _me(db, account)


@router.delete("/accounts/{account_id}")
def delete_account(account_id: int, _: Identity = Depends(admin), db: Session = Depends(get_db)):
    """Removes the login; the person and everything they recorded stay."""
    account = _account(db, account_id)
    _keep_an_admin(db, account)
    _revoke(db, _tokens(db, account.id))
    from app.immich import forget_account  # it builds on this module

    forget_account(db, account.id)
    db.delete(account)
    db.commit()
    return {"ok": True}


# ---------- forgotten password, on the server ----------


def _reset_from_terminal(username: str) -> int:
    import getpass

    db = SessionLocal()
    try:
        account = db.execute(select(Account).where(Account.username == username.strip().lower())).scalars().first()
        if account is None:
            names = ", ".join(db.execute(select(Account.username)).scalars()) or "none yet"
            print(f"No account '{username}'. Accounts: {names}")
            return 1
        password = getpass.getpass("New password: ")
        if len(password) < MIN_PASSWORD:
            print(f"The password needs at least {MIN_PASSWORD} characters")
            return 1
        account.password_hash = hash_password(password)
        _revoke(db, _tokens(db, account.id))
        db.commit()
        print("Password changed. All devices and API keys of this account were signed out.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m app.auth <username>")
    sys.exit(_reset_from_terminal(sys.argv[1]))
