"""
Photos that live in Immich (https://immich.app), a photo server many families
run next to this one. They are linked, not copied: the original stays in
Immich, and only a preview is kept here (the same two sizes as for an uploaded
photo), so the story still works when Immich is off or the photo is deleted
there.

An admin enters the address once; every person adds their own API key, so
nobody can browse anyone else's library. Keys never leave the server and are
not part of backups. What somebody has added to a moment is visible to the
whole family, originals included - those are fetched with the key of whoever
added them.

Only requests that exist since Immich 1.136 and still work in 4.0 are used
(later versions mark some search fields as deprecated, in favor of a newer
form that older servers don't know).
"""
import hashlib
import io
import logging
import re
import socket
import ssl
import uuid
from datetime import date, timedelta
from typing import Literal, Optional
from urllib.parse import urlsplit

import certifi
import requests
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from PIL import Image
from pydantic import BaseModel, Field
from requests.adapters import HTTPAdapter
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import media as media_store
from app.auth import Identity, admin, signed_in
from app.children import child_key, current_child, find_setting
from app.db import get_db
from app.moments import _hidden
from app.occasions import OCCASION_PATTERN, OCCASIONS
from app.traditions import all_years
from app.models import HealthRecord, Media, Moment, Setting, new_uid

log = logging.getLogger("babymonitor.immich")
router = APIRouter(prefix="/api/immich")

URL_KEY = "immich_url"
CA_KEY = "immich_ca"  # PEM of the household's own certificate authority: whatever it issues is accepted
CERT_KEY = "immich_cert"  # SHA-256 of a certificate an admin has confirmed, if it is not publicly trusted
KEY_PREFIX = "immich_key:"  # + account id
PAGE = 100
TIMEOUT = (5, 30)
MAX_PREVIEW_BYTES = 60 * 1024 * 1024
CHUNK = 256 * 1024
NO_PHOTO_KEY = "immich_no_photo"  # per child: moments somebody wants to leave without one
DAYS_PER_CALL = 20  # one search in Immich for each
ENOUGH = 8
EXTS = {mime: ext for ext, (_, mime) in media_store.TYPES.items()} | {"image/heif": "heic"}
# what each permission of the key is for; the first two are needed for anything to work
NEEDED = ("asset.read", "asset.view")
OPTIONAL = ("asset.download", "album.read", "person.read")


class UrlIn(BaseModel):
    url: str = Field(default="", max_length=300)
    fingerprint: Optional[str] = Field(default=None, pattern="^[0-9a-f]{64}$")  # "yes, this certificate"
    ca: Optional[str] = Field(default=None, max_length=200_000)  # PEM; empty = remove, left out = as it is


class KeyIn(BaseModel):
    key: str = Field(default="", max_length=300)


class LinkIn(BaseModel):
    id: uuid.UUID
    uid: Optional[str] = Field(default=None, pattern="^[0-9a-f]{32}$")  # as X-Upload-Id for uploads


# ---------- settings ----------


def _value(db: Session, key: str) -> str | None:
    row = find_setting(db, key)
    return (row.value or {}).get("value") if row else None


def _store(db: Session, key: str, value: str | None) -> None:
    row = find_setting(db, key)
    if value is None:
        if row is not None:
            db.delete(row)
    elif row is None:
        db.add(Setting(key=key, value={"value": value}))
    else:
        row.value = {"value": value}


def forget_account(db: Session, account_id: int) -> None:
    """The login is being deleted; its number may be given out again."""
    _store(db, f"{KEY_PREFIX}{account_id}", None)


def _clean_url(raw: str) -> str:
    raw = raw.strip()
    if "://" not in raw:
        raw = f"http://{raw}"
    parts = urlsplit(raw)
    try:
        port = parts.port
    except ValueError:
        port = -1
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or port == -1:
        raise HTTPException(400, "Enter the address you open Immich with, e.g. http://192.168.1.10:2283")
    path = re.sub(r"/(api|photos|albums|explore|people)?/*$", "", parts.path)
    return f"{parts.scheme}://{parts.netloc}{path}"


# ---------- talking to Immich ----------


class Untrusted(HTTPException):
    def __init__(self, reason: str = ""):
        # issued by somebody trusted, but for another name or address
        self.wrong_name = "mismatch" in reason.lower() or "doesn't match" in reason.lower()
        super().__init__(
            502, "The certificate of Immich is not trusted or has changed. An admin has to check it: press Save in Settings → Immich."
        )


class _Pinned(HTTPAdapter):
    """Accepts exactly one certificate, whoever issued it and whatever name is
    in it. That is as safe as a trusted one, once somebody has confirmed it;
    just switching the check off would hand the API key to any impostor."""

    def __init__(self, fingerprint: str):
        self.fingerprint = fingerprint
        super().__init__()

    def init_poolmanager(self, *args, **kwargs):
        super().init_poolmanager(*args, assert_fingerprint=self.fingerprint, **kwargs)


def _authority(pem: str) -> ssl.SSLContext:
    """Trusts what this authority issues, besides the public ones."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)  # checks the issuer and the name
    context.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN  # an intermediate one will do
    context.load_verify_locations(cadata=pem)
    return context


def _authority_name(pem: str | None) -> str | None:
    if not pem:
        return None
    subject = dict(pair for part in _authority(pem).get_ca_certs()[0]["subject"] for pair in part)
    return subject.get("commonName") or subject.get("organizationName") or "?"


def _clean_ca(raw: str) -> str:
    """Only the certificates: a private key in the same file is none of our business."""
    pem = "\n".join(re.findall(r"-----BEGIN CERTIFICATE-----[A-Za-z0-9+/=\s]+-----END CERTIFICATE-----", raw))
    try:
        usable = bool(pem) and bool(_authority(pem).get_ca_certs())
    except (ssl.SSLError, ValueError):
        usable = False
    if not usable:
        raise HTTPException(400, "This is not the certificate of an authority. Choose its root certificate, e.g. root.crt or rootCA.pem.")
    return pem


class _OwnAuthority(HTTPAdapter):
    def __init__(self, pem: str):
        self.context = _authority(pem)
        self.context.load_verify_locations(certifi.where())
        super().__init__()

    def init_poolmanager(self, *args, **kwargs):
        super().init_poolmanager(*args, ssl_context=self.context, **kwargs)


def _certificate(url: str) -> str:
    """Fingerprint of what the server shows, without trusting it. Nothing is
    sent to it."""
    parts = urlsplit(url)
    context = ssl._create_unverified_context()
    try:
        with socket.create_connection((parts.hostname, parts.port or 443), timeout=TIMEOUT[0]) as plain:
            with context.wrap_socket(plain, server_hostname=parts.hostname) as secure:
                return hashlib.sha256(secure.getpeercert(binary_form=True)).hexdigest()
    except (OSError, ValueError) as err:
        raise HTTPException(502, "No secure connection is possible at this address. Does it start with http:// instead?") from err


class Immich:
    def __init__(self, url: str, key: str | None = None, fingerprint: str | None = None, ca: str | None = None):
        self.url, self.key = url, key
        self.http = requests.Session()
        if fingerprint:
            self.http.trust_env = False  # a proxy or CA setting would bypass the adapter
            self.http.verify = False  # instead, the adapter compares the fingerprint
            self.http.mount("https://", _Pinned(fingerprint))
        elif ca:
            self.http.trust_env = False
            self.http.mount("https://", _OwnAuthority(ca))

    def call(self, method: str, path: str, permission: str = "", **options) -> requests.Response:
        """Always a successful response; anything else becomes an error that says
        what to do. Never answers 401: that would sign the user out of MyChild."""
        headers = {"Accept-Encoding": "identity", **options.pop("headers", {})}
        if self.key:
            headers["x-api-key"] = self.key
        try:
            res = self.http.request(
                method, f"{self.url}/api{path}", headers=headers, timeout=TIMEOUT, allow_redirects=False, **options
            )
        except requests.exceptions.SSLError as err:
            log.warning("Immich: %s %s: certificate not accepted", method, path)
            raise Untrusted(str(err)) from err
        except requests.RequestException as err:
            log.warning("Immich: %s %s: %s", method, path, type(err).__name__)
            raise HTTPException(502, "Immich can't be reached") from err
        if res.status_code in (200, 201, 206):
            return res
        res.close()
        if 300 <= res.status_code < 400:
            raise HTTPException(502, "This address leads to another one. Enter the address Immich itself shows in the browser.")
        if res.status_code == 401:
            raise HTTPException(409, "Immich doesn't accept the API key. Create a new one there and enter it in Settings.")
        if res.status_code == 403:
            raise HTTPException(409, f"The Immich API key lacks the permission {permission}")
        if res.status_code == 404 or (res.status_code == 400 and method == "GET"):  # no such thing, or not yours
            raise HTTPException(404, "Not found in Immich")
        log.warning("Immich: %s %s: %s", method, path, res.status_code)
        raise HTTPException(502, "Immich answered with an error")

    def json(self, method: str, path: str, permission: str = "", **options):
        res = self.call(method, path, permission, **options)
        try:
            return res.json()
        except ValueError as err:
            raise HTTPException(502, "There is no Immich at this address") from err

    def search(self, permission: str = "asset.read", **filters) -> dict:
        body = {k: v for k, v in filters.items() if v is not None}
        found = self.json("POST", "/search/metadata", permission, json=body)
        return found["assets"]

    def picture(self, path: str, permission: str, **params) -> tuple[bytes, str]:
        res = self.call("GET", path, permission, params=params, stream=True)
        with res:
            kind = res.headers.get("content-type", "").split(";")[0].strip().lower()
            data = b""
            for chunk in res.iter_content(CHUNK):
                data += chunk
                if len(data) > MAX_PREVIEW_BYTES:
                    raise HTTPException(502, "Immich answered with an error")
        return data, kind


def _connect(db: Session, key: str) -> Immich:
    return Immich(_value(db, URL_KEY), key, _value(db, CERT_KEY), _value(db, CA_KEY))


def own_library(who: Identity = Depends(signed_in), db: Session = Depends(get_db)) -> Immich:
    """The library of the person who is signed in."""
    url, key = _value(db, URL_KEY), _value(db, f"{KEY_PREFIX}{who.account_id}")
    if who.role == "viewer" or not url or not key:
        raise HTTPException(409, "Connect Immich in Settings first")
    return _connect(db, key)


def _missing_permissions(immich: Immich) -> list[str]:
    """Tries each thing once. Raises when the key doesn't work at all."""
    missing = []

    def attempt(permission: str, ask):
        try:
            return ask()
        except HTTPException as err:
            if "lacks the permission" not in str(err.detail):
                raise
            missing.append(permission)

    found = attempt("asset.read", lambda: immich.search(size=1))
    if found and found["items"]:
        asset = found["items"][0]["id"]
        attempt("asset.view", lambda: immich.picture(f"/assets/{asset}/thumbnail", "asset.view", size="thumbnail"))
        attempt("asset.download", lambda: immich.call("GET", f"/assets/{asset}/original", "asset.download", stream=True).close())
    attempt("album.read", lambda: immich.json("GET", "/albums", "album.read"))
    attempt("person.read", lambda: immich.json("GET", "/people", "person.read", params={"size": 1}))
    return missing


@router.get("")
def status(who: Identity = Depends(signed_in), db: Session = Depends(get_db)):
    connected = bool(_value(db, f"{KEY_PREFIX}{who.account_id}"))
    return {"url": _value(db, URL_KEY), "connected": connected and who.role != "viewer", "certificate": _value(db, CERT_KEY), "authority": _authority_name(_value(db, CA_KEY))}


@router.put("/url")
def set_url(body: UrlIn, _: Identity = Depends(admin), db: Session = Depends(get_db)):
    """A certificate that is not publicly trusted has to be confirmed: the
    answer then is `untrusted` with its fingerprint, and nothing is saved until
    the same is sent again with that `fingerprint`. With the certificate of
    your own authority (`ca`) everything it issues is accepted instead."""
    ca = _value(db, CA_KEY) if body.ca is None else _clean_ca(body.ca) if body.ca.strip() else None
    url, pin = _clean_url(body.url) if body.url.strip() else None, None
    if url:
        try:
            answer = Immich(url).json("GET", "/server/ping")
        except Untrusted:
            answer = None
            try:
                if ca:
                    answer = Immich(url, ca=ca).json("GET", "/server/ping")
            except Untrusted as err:
                if body.ca:  # just entered, so this is what should have worked
                    raise HTTPException(
                        409,
                        "The certificate of Immich is from your authority, but made out to another address. Enter the address it is made out to."
                        if err.wrong_name
                        else "The certificate of Immich was not issued by this authority.",
                    ) from err
            if answer is None:
                pin, before = _certificate(url), _value(db, CERT_KEY) if url == _value(db, URL_KEY) else None
                if pin not in (body.fingerprint, before):
                    return {"untrusted": pin, "changed": before is not None}
                answer = Immich(url, fingerprint=pin).json("GET", "/server/ping")
        if not isinstance(answer, dict) or answer.get("res") != "pong":
            raise HTTPException(502, "There is no Immich at this address")
    if url != _value(db, URL_KEY):
        # a key is a secret between its owner and one server: never try it on another
        for row in db.execute(select(Setting).where(Setting.key.startswith(KEY_PREFIX, autoescape=True))).scalars():
            db.delete(row)
    _store(db, URL_KEY, url)
    _store(db, CERT_KEY, pin)
    _store(db, CA_KEY, ca)
    db.commit()
    return {"url": url}


@router.put("/key")
def set_key(body: KeyIn, who: Identity = Depends(signed_in), db: Session = Depends(get_db)):
    key, missing = body.key.strip() or None, []
    if key:
        url = _value(db, URL_KEY)
        if not url:
            raise HTTPException(409, "An admin has to enter the address of Immich first")
        if not key.isascii() or not key.isprintable():
            raise HTTPException(400, "This is not an API key")
        missing = _missing_permissions(_connect(db, key))
        if needed := [p for p in NEEDED if p in missing]:
            raise HTTPException(409, f"The Immich API key lacks the permission {', '.join(needed)}")
    _store(db, f"{KEY_PREFIX}{who.account_id}", key)
    db.commit()
    return {"connected": bool(key), "missing": missing}


# ---------- browsing ----------


def _kind(asset: dict) -> str | None:
    return {"IMAGE": "image", "VIDEO": "video"}.get(asset.get("type"))


def _taken_at(asset: dict) -> str | None:
    at = asset.get("localDateTime") or ""  # the photographer's own clock
    return at[:16] if re.match(r"\d{4}-\d\d-\d\dT\d\d:\d\d", at) else None


def _seconds(asset: dict) -> int | None:
    """Length of a video: milliseconds in new versions, "0:01:05.250" before."""
    raw = asset.get("duration")
    if _kind(asset) != "video" or not raw:
        return None
    try:
        if isinstance(raw, str) and ":" in raw:
            h, m, s = raw.split(":")
            total = int(h) * 3600 + int(m) * 60 + float(s)
        else:
            total = float(raw) / 1000
        return max(1, round(total)) if total > 0 else None
    except (ValueError, OverflowError):
        return None


def _size(asset: dict) -> int:
    return (asset.get("exifInfo") or {}).get("fileSizeInByte") or 0


def _here_already(db: Session, assets: list[dict]) -> set[str]:
    """Those that are in a moment or health record: linked, or uploaded from
    the same file."""
    rows = db.execute(
        select(Media.immich_id, Media.filename, Media.size)
        .outerjoin(Moment, Moment.id == Media.moment_id)
        .outerjoin(HealthRecord, HealthRecord.id == Media.health_id)
        .where(
            or_(
                Media.moment_id.is_not(None) & Moment.deleted_at.is_(None),
                Media.health_id.is_not(None) & HealthRecord.deleted_at.is_(None),
            ),
            or_(
                Media.immich_id.in_([a["id"] for a in assets]),
                Media.filename.in_([a.get("originalFileName") for a in assets]),
            ),
        )
    ).all()
    linked = {r.immich_id for r in rows if r.immich_id}
    files = {(r.filename, r.size) for r in rows}
    return {a["id"] for a in assets if a["id"] in linked or (_size(a) and (a.get("originalFileName"), _size(a)) in files)}


def _search(
    immich: Immich,
    db: Session,
    page: int = 1,
    album: uuid.UUID | None = None,
    person: uuid.UUID | None = None,
    since: date | None = None,
    until: date | None = None,
    kind: str | None = None,
) -> tuple[list[dict], int | None]:
    """Newest first. `since` and `until` are days, both included, by the clock
    of the place where the photo was taken. Immich compares in UTC, so ask for
    a day more on either side and leave those out here."""
    first = str(since or date.min)
    last = str(until or date.max)
    found = immich.search(
        page=max(1, page),
        size=PAGE,
        order="desc",
        withExif=True,
        type=kind and kind.upper(),
        albumIds=[str(album)] if album else None,
        personIds=[str(person)] if person else None,
        takenAfter=f"{since - timedelta(days=1)}T00:00:00.000Z" if since and since.year > 1 else None,
        takenBefore=f"{until + timedelta(days=1)}T23:59:59.999Z" if until and until.year < 9999 else None,
    )
    usable = [
        a for a in found["items"]
        if _kind(a)
        and not a.get("isTrashed")
        and a.get("visibility") not in ("hidden", "locked")
        and (not (since or until) or first <= (_taken_at(a) or "")[:10] <= last)
    ]
    here = _here_already(db, usable) if usable else set()
    items = [
        {
            "id": a["id"],
            "kind": _kind(a),
            "filename": a.get("originalFileName"),
            "taken_at": _taken_at(a),
            "seconds": _seconds(a),
            "here": a["id"] in here,
        }
        for a in usable
    ]
    following = found.get("nextPage")
    return items, int(following) if following else None


@router.get("/assets")
def assets(
    page: int = 1,
    album: uuid.UUID | None = None,
    person: uuid.UUID | None = None,
    since: date | None = None,
    until: date | None = None,
    kind: Literal["image", "video"] | None = None,
    immich: Immich = Depends(own_library),
    db: Session = Depends(get_db),
):
    items, following = _search(immich, db, page, album, person, since, until, kind)
    return {"items": items, "next": following}


# ---------- suggestions ----------


def _dated(db: Session):
    """The child's moments of which the exact day is known."""
    return select(Moment).where(
        Moment.child_id == current_child(db).id, Moment.deleted_at.is_(None), Moment.date_precision == "day"
    )


def _not_wanted(db: Session, what: str) -> None:
    key = child_key(db, NO_PHOTO_KEY)
    uids = [u for u in _no_photo(db) if u != what] + [what]
    row = find_setting(db, key)
    if row is None:
        db.add(Setting(key=key, value={"uids": uids}))
    else:
        row.value = {"uids": uids}
    db.commit()


def _no_photo(db: Session) -> list[str]:
    """Moments (uid) and occasions ("easter:2026") that are fine without."""
    row = find_setting(db, child_key(db, NO_PHOTO_KEY))
    return list((row.value or {}).get("uids", [])) if row else []


@router.get("/suggestions")
def suggestions(
    before: date | None = None,
    person: uuid.UUID | None = None,
    immich: Immich = Depends(own_library),
    db: Session = Depends(get_db),
):
    """Moments and milestones without a photo, newest first, with what was
    taken on that day. Looks at a limited number of days per call; `next` is
    the `before` to go on with."""
    empty = _dated(db).where(~select(Media.id).where(Media.moment_id == Moment.id).exists())
    if before:
        empty = empty.where(Moment.date < before)
    unwanted = set(_no_photo(db))
    days: dict[date, list[int]] = {}
    for m in db.execute(empty.order_by(Moment.date.desc(), Moment.time, Moment.id)).scalars():
        if m.uid not in unwanted:
            days.setdefault(m.date, []).append(m.id)
    found, looked = [], 0
    for day, ids in days.items():
        if looked == DAYS_PER_CALL or len(found) >= ENOUGH:
            break
        looked += 1
        photos = [p for p in _search(immich, db, person=person, since=day, until=day)[0] if not p["here"]]
        photos.sort(key=lambda p: p["taken_at"])
        if photos:
            found += [{"moment_id": i, "photos": photos} for i in ids]
    last = list(days)[looked - 1] if looked < len(days) and looked else None
    return {"items": found, "next": last}


@router.post("/suggestions/{moment_id}/dismiss")
def dismiss(moment_id: int, _: Immich = Depends(own_library), db: Session = Depends(get_db)):
    """This moment is fine without a photo."""
    m = db.get(Moment, moment_id)
    if m is None or m.child_id != current_child(db).id:
        raise HTTPException(404, "Moment not found")
    _not_wanted(db, m.uid)
    return {"ok": True}


class OccasionIn(BaseModel):
    key: str = Field(pattern=OCCASION_PATTERN)
    year: int = Field(ge=1900, le=2200)


@router.get("/occasions")
def occasions(
    before: str | None = None,
    person: uuid.UUID | None = None,
    immich: Immich = Depends(own_library),
    db: Session = Depends(get_db),
):
    """Birthdays, holidays and traditions of which nothing is recorded in some
    year, newest first, with what was taken on those days. `next` is the
    `before` to go on with."""
    hidden, unwanted = set(_hidden(db)), set(_no_photo(db))
    first_time = {key: milestone for key, milestone, *_ in OCCASIONS}
    birth = current_child(db).birth_date
    empty = {}
    for x in all_years(db):
        if first_time.get(x["key"]) in hidden:
            continue  # "not for us"
        for y in x["years"]:
            born = x["key"] == "birthday" and y["date"] == birth
            if y["spans"] and not y["moments"] and not born and f"{x['key']}:{y['year']}" not in unwanted:
                empty[f"{y['date']}~{x['key']}"] = (x, y)
    order = sorted((k for k in empty if not before or k < before), reverse=True)
    found, looked, done = [], 0, 0
    for mark in order:
        if looked >= DAYS_PER_CALL or len(found) >= ENOUGH:
            break
        x, y = empty[mark]
        done += 1
        photos = []
        for since, until in y["spans"]:
            looked += 1
            photos += _search(immich, db, person=person, since=since, until=until)[0]
        # the best for a yearly photo may well be in another moment of that day
        photos = [p for p in photos if x["idea"] or not p["here"]]
        if photos:
            photos.sort(key=lambda p: p["taken_at"])
            what = {k: x[k] for k in ("key", "icon", "en", "uk", "idea")}
            first = x["milestone"] if x.get("milestone_year") == y["year"] else None
            found.append({**what, "year": y["year"], "date": y["date"], "milestone": first, "photos": photos})
    return {"items": found, "next": order[done - 1] if done < len(order) and done else None}


@router.post("/occasions/dismiss")
def dismiss_occasion(body: OccasionIn, _: Immich = Depends(own_library), db: Session = Depends(get_db)):
    _not_wanted(db, f"{body.key}:{body.year}")
    return {"ok": True}


@router.get("/days")
def days_without_moment(
    page: int = 1,
    person: uuid.UUID | None = None,
    immich: Immich = Depends(own_library),
    db: Session = Depends(get_db),
):
    """Photos since the birth from days for which nothing is recorded, newest
    first. A day can continue on the next page."""
    born = current_child(db).birth_date
    recorded = {str(m.date) for m in db.execute(_dated(db)).scalars()}
    items: list[dict] = []
    following: int | None = max(1, page)
    for _ in range(5):  # a page may be all known days
        found, following = _search(immich, db, following, person=person, since=born)
        items += [p for p in found if p["taken_at"] and p["taken_at"][:10] not in recorded and not p["here"]]
        if following is None or len(items) >= PAGE // 2:
            break
    return {"items": items, "next": following}


@router.get("/albums")
def albums(immich: Immich = Depends(own_library)):
    found = {a["id"]: a for a in immich.json("GET", "/albums", "album.read")}
    try:  # older versions leave out what others share with you
        found |= {a["id"]: a for a in immich.json("GET", "/albums", "album.read", params={"shared": "true"})}
    except HTTPException:
        pass
    rows = sorted(found.values(), key=lambda a: a.get("endDate") or a.get("updatedAt") or "", reverse=True)
    return [{"id": a["id"], "name": a.get("albumName") or "–", "count": a.get("assetCount", 0)} for a in rows]


@router.get("/people")
def people(immich: Immich = Depends(own_library)):
    found = immich.json("GET", "/people", "person.read", params={"size": 500})
    return [{"id": p["id"], "name": p["name"]} for p in found["people"] if p.get("name") and not p.get("isHidden")]


@router.get("/assets/{asset_id}/thumb")
def asset_thumb(asset_id: uuid.UUID, immich: Immich = Depends(own_library)):
    return _picture(immich, asset_id, "thumbnail")


@router.get("/assets/{asset_id}/preview")
def asset_preview(asset_id: uuid.UUID, immich: Immich = Depends(own_library)):
    """A screen-sized one, to look at before choosing."""
    return _picture(immich, asset_id, "preview")


@router.get("/assets/{asset_id}/video")
def asset_video(asset_id: uuid.UUID, request: Request, immich: Immich = Depends(own_library)):
    return _pass_on(immich.call("GET", f"/assets/{asset_id}/video/playback", "asset.view", headers=_range(request), stream=True))


def _picture(immich: Immich, asset_id: uuid.UUID, size: str) -> Response:
    data, kind = immich.picture(f"/assets/{asset_id}/thumbnail", "asset.view", size=size)
    if kind not in ("image/jpeg", "image/webp", "image/png"):
        raise HTTPException(404, "No preview")
    headers = {**media_store.HEADERS, "Cache-Control": "private, max-age=86400", "Vary": "Cookie"}
    return Response(data, media_type=kind, headers=headers)


# ---------- linking ----------


@router.post("/link")
def link(
    body: LinkIn,
    who: Identity = Depends(signed_in),
    immich: Immich = Depends(own_library),
    db: Session = Depends(get_db),
):
    """Like an upload, but the original stays where it is. Put the returned
    `uid` into the `media` of a moment or health record."""
    if body.uid and (known := media_store._find(body.uid, db)):
        return media_store.media_out(known)
    asset = immich.json("GET", f"/assets/{body.id}", "asset.read")
    kind = _kind(asset)
    if kind is None:
        raise HTTPException(415, "Only photos and videos can be added")
    data, _ = immich.picture(f"/assets/{body.id}/thumbnail", "asset.view", size="preview")
    ext = EXTS.get((asset.get("originalMimeType") or "").lower())
    if ext is None or media_store.TYPES[ext][0] != kind:
        ext = "jpg" if kind == "image" else "mp4"  # a RAW photo, say; its preview is a JPEG anyway
    m = Media(
        uid=body.uid or new_uid(),
        kind=kind,
        mime=media_store.TYPES[ext][1],
        ext=ext,
        filename=(asset.get("originalFileName") or "")[:300] or None,
        size=_size(asset),
        taken_at=_taken_at(asset),
        immich_id=str(body.id),
        immich_account=who.account_id,
        has_thumb=False,
        has_view=False,
    )
    try:
        with Image.open(io.BytesIO(data)) as img:
            m.width, m.height = img.size
            media_store._save_jpeg(img, media_store.THUMB_SIZE, media_store.thumb_path(m.uid), 82)
            m.has_thumb = True
            if kind == "image":
                media_store._save_jpeg(img, media_store.VIEW_SIZE, media_store.view_path(m.uid), 88)
                m.has_view = True
        db.add(m)
        db.commit()
    except IntegrityError:  # sent twice at the same moment
        db.rollback()
        return media_store.media_out(media_store.get_media(body.uid, db))
    except BaseException as err:
        media_store.delete_files(m)
        if isinstance(err, (OSError, ValueError)):
            raise HTTPException(502, "Immich has no preview of this file yet") from err
        raise
    return media_store.media_out(m)


def _libraries(m: Media, who: Identity | None, db: Session) -> list[Immich]:
    """Whose keys may open a linked file: of the person who added it, and when
    that is gone (or the data came from a backup) anyone's it works with."""
    url = _value(db, URL_KEY)
    rows = db.execute(select(Setting).where(Setting.key.startswith(KEY_PREFIX, autoescape=True))).scalars()
    keys = {int(r.key.removeprefix(KEY_PREFIX)): r.value["value"] for r in rows}
    first = [i for i in (m.immich_account, who.account_id if who else None) if i in keys]
    return [_connect(db, keys[i]) for i in dict.fromkeys([*first, *keys])] if url else []


def _range(request: Request) -> dict[str, str]:
    return {"Range": request.headers["range"]} if "range" in request.headers else {}


def _pass_on(res: requests.Response, save_as: str | None = None, fallback_name: str = "file") -> StreamingResponse:
    """Straight through, chunk by chunk. Shown in the page only if it is a
    picture or video; anything else can just be saved."""
    headers = dict(media_store.HEADERS)
    for name in ("Content-Length", "Content-Range", "Accept-Ranges"):
        if name in res.headers:
            headers[name] = res.headers[name]
    kind = res.headers.get("content-type", "").split(";")[0].strip().lower()
    if not re.fullmatch(r"(image|video)/[\w.+-]+", kind) or "svg" in kind:
        kind, save_as = "application/octet-stream", save_as or fallback_name
    if save_as:
        name = re.sub(r'[^\w.() -]', "_", save_as, flags=re.ASCII)
        headers["Content-Disposition"] = f'attachment; filename="{name}"'

    def body():
        with res:
            yield from res.iter_content(CHUNK)

    return StreamingResponse(body(), status_code=res.status_code, media_type=kind, headers=headers)


def original(m: Media, request: Request, download: bool, db: Session) -> Response:
    """The original, straight through from Immich."""
    path, permission = f"/assets/{m.immich_id}/original", "asset.download"
    if m.kind == "video" and not download:
        path, permission = f"/assets/{m.immich_id}/video/playback", "asset.view"  # in a format browsers play
    wanted = {} if download else _range(request)
    problem = HTTPException(502, "The original is in Immich, which is not connected")
    for library in _libraries(m, request.state.identity, db):
        try:
            res = library.call("GET", path, permission, headers=wanted, stream=True)
            break
        except HTTPException as err:
            problem = err
    else:
        raise problem
    name = m.filename or f"{m.uid}.{m.ext}"
    return _pass_on(res, name if download else None, name)
