"""
Private links: the electronic book, a year or a month of it for somebody
without an account (grandparents). Whoever has the link can look and download,
nothing else, until it runs out or is switched off.

The address is the credential: 256 random bits. Unlike other tokens it is kept
readable, so that it can be copied again later - it opens a part of what
somebody with access to this database sees anyway. Backups leave it out, like
all credentials (SKIP_SETTINGS).
"""
import re
import secrets
import threading
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import media as media_store
from app.api import _set_setting
from app.auth import Identity, signed_in
from app.children import as_child, current_child, find_setting
from app.db import get_db
from app.ebook import PART, choices, in_part, part_days, volume
from app.models import Child, Media, Moment, new_uid, utcnow

router = APIRouter()

KEY = "share_links"
SEEN = "share_seen"  # by themselves: a visit must never bring back a link just switched off
MOST = 50
TOKEN_RE = re.compile(r"^[\w-]{43}$")
_lock = threading.Lock()


class ShareIn(BaseModel):
    part: str | None = Field(default=None, pattern=PART)  # None: everything, also what is still to come
    name: str = Field(default="", max_length=60)  # for whom
    days: int | None = Field(default=365, ge=1, le=3660)  # None: until it is switched off
    like_book: bool = True  # without what was left out of the photo book


def _links(db: Session) -> list[dict]:
    row = find_setting(db, KEY)
    return list(row.value.get("links", [])) if row else []


def _seen(db: Session) -> dict[str, str]:
    row = find_setting(db, SEEN)
    return dict(row.value) if row else {}


def _over(x: dict) -> bool:
    return bool(x["until"]) and x["until"] < utcnow().isoformat()


def may_share(who: Identity = Depends(signed_in)) -> Identity:
    if who.role == "viewer":
        raise HTTPException(403, "This account can look but not change anything")
    return who


@router.get("/api/shares")
def shares(_: Identity = Depends(may_share), db: Session = Depends(get_db)):
    uid = current_child(db).uid
    seen = _seen(db)
    return [{**x, "over": _over(x), "seen": seen.get(x["id"]), "path": f"/shared/{x['token']}"} for x in _links(db) if x["child"] == uid]


@router.post("/api/shares")
def share(body: ShareIn, _: Identity = Depends(may_share), db: Session = Depends(get_db)):
    child = current_child(db)
    if body.part:
        part_days(child.birth_date, body.part)
    with _lock:
        links = [x for x in _links(db) if not _over(x)]
        if len(links) >= MOST:
            raise HTTPException(409, "There are too many links. Switch off some of them first.")
        now = utcnow()
        new = {
            "id": new_uid(), "token": secrets.token_urlsafe(32), "child": child.uid, "part": body.part, "name": body.name.strip(),
            "like_book": body.like_book, "created": now.isoformat(),
            "until": (now + timedelta(days=body.days)).isoformat() if body.days else None,
        }
        _set_setting(db, KEY, {"links": [*links, new]})
        db.commit()
    return {**new, "over": False, "seen": None, "path": f"/shared/{new['token']}"}


@router.delete("/api/shares/{link_id}")
def stop_sharing(link_id: str, _: Identity = Depends(may_share), db: Session = Depends(get_db)):
    with _lock:
        links = _links(db)
        left = [x for x in links if x["id"] != link_id]
        if len(left) == len(links):
            raise HTTPException(404, "This link is gone already")
        _set_setting(db, KEY, {"links": left})
        _set_setting(db, SEEN, {k: v for k, v in _seen(db).items() if k != link_id})
        db.commit()
    return {"ok": True}


# ---------- for the guests ----------

def _gone() -> HTTPException:
    return HTTPException(404, "This link no longer works. Ask for a new one.")


def _link(token: str, db: Session) -> tuple[dict, Child]:
    found = None
    if TOKEN_RE.match(token):
        for x in _links(db):
            if secrets.compare_digest(x["token"], token):
                found = x
    if found is None or _over(found):
        raise _gone()
    child = db.execute(select(Child).where(Child.uid == found["child"])).scalars().first()
    if child is None:
        raise _gone()
    return found, child


PAGE_HEADERS = {
    "Cache-Control": "no-cache",
    "Referrer-Policy": "no-referrer",  # the address is the key
    "X-Robots-Tag": "noindex, nofollow",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "media-src 'self'; connect-src 'self'; font-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
}


@router.get("/shared/{token}", response_class=HTMLResponse)
def page(token: str, request: Request):
    """The same page for every address: the book comes with the next request."""
    from app.main import ASSET_VERSION, templates

    return templates.TemplateResponse(request, "shared.html", {"asset_version": ASSET_VERSION}, headers=PAGE_HEADERS)


@router.get("/shared/{token}/book")
def shared_book(token: str, part: str | None = Query(default=None, pattern=PART), db: Session = Depends(get_db)):
    link, child = _link(token, db)
    now = utcnow().isoformat()
    if _seen(db).get(link["id"], "")[:13] != now[:13]:  # once an hour is enough
        with _lock:
            _set_setting(db, SEEN, {**_seen(db), link["id"]: now})
            db.commit()
    with as_child(child.id):
        return volume(db, part, only=link["part"], guest=True, leave_out=link["like_book"])


def _shared_file(token: str, uid: str, db: Session) -> None:
    """Only what the book behind this link shows."""
    link, child = _link(token, db)
    moment = db.execute(
        select(Moment.uid).join(Media, Media.moment_id == Moment.id).where(
            Media.uid == uid, Media.kind.in_(("image", "video")), Moment.child_id == child.id, *in_part(child.birth_date, link["part"])
        )
    ).scalar()
    if moment is None:
        raise HTTPException(404, "File not found")
    if link["like_book"]:
        with as_child(child.id):
            hidden = choices(db)["hidden"]
        if uid in hidden or moment in hidden:
            raise HTTPException(404, "File not found")


@router.get("/shared/{token}/media/{uid}")
def shared_original(token: str, uid: str, request: Request, download: bool = False, db: Session = Depends(get_db)):
    _shared_file(token, uid, db)
    return media_store.original(uid, request, download, db)


@router.get("/shared/{token}/media/{uid}/thumb")
def shared_thumb(token: str, uid: str, db: Session = Depends(get_db)):
    _shared_file(token, uid, db)
    return media_store.thumb(uid, db)


@router.get("/shared/{token}/media/{uid}/view")
def shared_view(token: str, uid: str, db: Session = Depends(get_db)):
    _shared_file(token, uid, db)
    return media_store.view(uid, db)
