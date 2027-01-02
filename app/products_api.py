"""The products of a kind (see app/products.py): adding and changing them, and
saying afterwards which one it was for a stretch of time."""
from datetime import date, datetime, time, timedelta
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import products as store
from app.api import _all_chore_type_metas, _disabled_keys, _get_chore_type, _get_profile_dict, _profile_timezone, _switch
from app.children import child_events
from app.db import get_db
from app.models import Event, new_uid

router = APIRouter(prefix="/api/products")


def _kind(db: Session, kind: str):
    ct = _get_chore_type(kind, db)
    if not (ct.has_products and ct.is_builtin):
        raise HTTPException(400, "This kind has no products")
    return ct


def _rows(db: Session, kind: str) -> list[Event]:
    """This child's own entries of it, without those that come from something else."""
    rows = db.execute(select(Event).where(Event.chore_type == kind, child_events(db)).order_by(Event.timestamp)).scalars().all()
    return [e for e in rows if not (e.data or {}).get("from_event")]


@router.get("/{kind}")
def list_products(kind: str, db: Session = Depends(get_db)):
    """With how often each was given to this child, and from when to when."""
    _kind(db, kind)
    tz = _profile_timezone(_get_profile_dict(db))
    use: dict[str | None, dict] = {}
    known = {p["id"] for p in store.products(db, kind)}
    for e in _rows(db, kind):
        which = e.data.get("product")
        day = e.timestamp.astimezone(tz).date()
        u = use.setdefault(which if which in known else None, {"records": 0, "first": day})
        u["records"] += 1
        u["last"] = day
    none = {"records": 0, "first": None, "last": None}
    used = store.in_use(db, kind)
    items = [{**p, "in_use": p["id"] in used, **use.get(p["id"], none)} for p in store.products(db, kind)]
    items.sort(key=lambda p: (not p["in_use"], -(p["last"].toordinal() if p["last"] else 0)))
    return {"items": items, "unmarked": use.get(None, none)}


class ProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    amount: Optional[float] = Field(default=None, gt=0, le=10000)
    unit: Literal["drops", "ml", "tablets", "capsules", "sachets", "puffs"] = "drops"
    contains: list[str] = Field(default=[], max_length=10)
    in_use: bool = True
    replaces: bool = False  # the others are no longer in use


def _save(db: Session, kind: str, body: ProductIn, product_id: str) -> None:
    name = body.name.strip()
    items = store.products(db, kind)
    if not name:
        raise HTTPException(400, "Enter a name")
    if any(p["name"].lower() == name.lower() and p["id"] != product_id for p in items):
        raise HTTPException(409, "There is one with this name already")
    for key in body.contains:
        ct = _get_chore_type(key, db)
        if key == kind or not ct.per_child or ct.has_start_end or any(f.type == "entries" for f in ct.fields):
            raise HTTPException(400, "It can't contain that")
    before = next((p for p in items if p["id"] == product_id), None)
    product = {"id": product_id, "name": name, "amount": body.amount, "unit": body.unit, "contains": sorted(set(body.contains))}
    store.save_products(db, kind, [product if p["id"] == product_id else p for p in items] + ([] if before else [product]))
    used = [i for i in store.in_use(db, kind) if i != product_id and not (body.in_use and body.replaces)]
    store.save_in_use(db, kind, used + ([product_id] if body.in_use else []))
    added = set(product["contains"]) - set(before["contains"] if before else [])
    off = _disabled_keys(db, _all_chore_type_metas(db))
    _switch(db, sorted(added & off), [], None)
    db.flush()
    if before and before["contains"] != product["contains"]:
        store.follow_all(db, kind, product_id)


@router.post("/{kind}")
def add_product(kind: str, body: ProductIn, db: Session = Depends(get_db)):
    _kind(db, kind)
    product_id = new_uid()[:12]
    _save(db, kind, body, product_id)
    db.commit()
    return {"id": product_id}


@router.put("/{kind}/{product_id}")
def change_product(kind: str, product_id: str, body: ProductIn, db: Session = Depends(get_db)):
    """A new amount counts from now on; what it contains, for past entries too."""
    _kind(db, kind)
    if not any(p["id"] == product_id for p in store.products(db, kind)):
        raise HTTPException(404, "Unknown product")
    _save(db, kind, body, product_id)
    db.commit()
    return {"id": product_id}


@router.delete("/{kind}/{product_id}")
def delete_product(kind: str, product_id: str, db: Session = Depends(get_db)):
    """Only one without entries, added by mistake. Others are just no longer in use."""
    _kind(db, kind)
    if any((d or {}).get("product") == product_id for d in db.execute(select(Event.data).where(Event.chore_type == kind)).scalars()):
        raise HTTPException(409, "There are entries with it. Take it out of use instead")
    store.save_products(db, kind, [p for p in store.products(db, kind) if p["id"] != product_id])
    store.save_in_use(db, kind, [i for i in store.in_use(db, kind) if i != product_id])
    db.commit()
    return {"ok": True}


class MarkIn(BaseModel):
    product: Optional[str] = None  # null: none
    amount: Optional[float] = Field(default=None, gt=0, le=10000)
    since: Optional[date] = None  # null: from the first entry
    until: Optional[date] = None  # the last day; null: until now
    overwrite: bool = False  # also entries that name another product


@router.post("/{kind}/mark")
def mark_past(kind: str, body: MarkIn, db: Session = Depends(get_db)):
    """Says which product it was in this child's past entries."""
    _kind(db, kind)
    known = {p["id"] for p in store.products(db, kind)}
    if body.product is not None and body.product not in known:
        raise HTTPException(404, "Unknown product")
    if body.since and body.until and body.until < body.since:
        raise HTTPException(400, "The end is before the start")
    tz = _profile_timezone(_get_profile_dict(db))
    since = datetime.combine(body.since, time(), tz) if body.since else None
    until = datetime.combine(body.until + timedelta(days=1), time(), tz) if body.until else None
    marked = 0
    for e in _rows(db, kind):
        if (since and e.timestamp < since) or (until and e.timestamp >= until):
            continue
        if e.data.get("product") in known and not body.overwrite:
            continue
        data = {k: v for k, v in e.data.items() if k not in ("product", "amount")}
        if body.product:
            data |= {"product": body.product, "amount": body.amount}
        if data != e.data:
            e.data = data
            store.follow(db, e)
            marked += 1
    db.commit()
    return {"marked": marked}
