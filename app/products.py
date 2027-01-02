"""
Which product it was: a family switches from one probiotic to another, each
given in its own amount, and some contain vitamin D as well.

Products belong to the household (setting `products:<kind>`), which of them are
in use to a child. An entry names its product and the amount given, so history
stays right whatever is changed later.

What a product contains counts for that kind too: an entry of it is kept beside
the one it comes from (`data.from_event`) and follows it - changed, moved and
deleted with it, never by itself. Being ordinary entries, they count for
reminders, statistics and everything else without any of it knowing about this.
"""
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.children import child_key, find_setting
from app.chore_types.base import ChoreType, FieldDef, FieldOption
from app.models import Event, Setting

UNITS = {"drops": "drop", "ml": "ml", "tablets": "tablet", "capsules": "capsule", "sachets": "sachet", "puffs": "puff"}


def _key(kind: str) -> str:
    return f"products:{kind}"


def _save(db: Session, key: str, value: dict) -> None:
    row = find_setting(db, key)
    if row is None:
        row = Setting(key=key)
        db.add(row)
    row.value = value


def products(db: Session, kind: str) -> list[dict]:
    row = find_setting(db, _key(kind))
    return list((row.value or {}).get("items", [])) if row else []


def save_products(db: Session, kind: str, items: list[dict]) -> None:
    _save(db, _key(kind), {"items": items})


def in_use(db: Session, kind: str) -> list[str]:
    row = find_setting(db, child_key(db, "products_in_use", kind))
    return list((row.value or {}).get("ids", [])) if row else []


def save_in_use(db: Session, kind: str, ids: list[str]) -> None:
    _save(db, child_key(db, "products_in_use", kind), {"ids": ids})


def attach(db: Session, ct: ChoreType) -> None:
    """Gives a copy of a kind its products, and the two questions in its form."""
    if not ct.has_products or not ct.is_builtin:
        return
    used = in_use(db, ct.key)
    ct.products = [{**p, "in_use": p["id"] in used} for p in products(db, ct.key)]
    ct.products.sort(key=lambda p: not p["in_use"])
    if not ct.products:
        return
    usual = ct.products[0] if ct.products[0]["in_use"] else {}
    ct.fields = [
        FieldDef(
            name="product", label="Product", type="select", default=usual.get("id", ""),
            options=[FieldOption(value="", label="–"), *(FieldOption(value=p["id"], label=p["name"]) for p in ct.products)],
        ),
        FieldDef(name="amount", label="Amount", type="number", default=usual.get("amount")),
        *ct.fields,
    ]


def amount_text(product: dict | None, amount) -> str:
    if not isinstance(amount, (int, float)) or isinstance(amount, bool):
        return ""
    unit = (product or {}).get("unit") or ""
    return f"{amount:g} {UNITS.get(unit, unit) if amount == 1 else unit}".strip()


def find(ct: ChoreType, data: dict) -> dict | None:
    return next((p for p in ct.products if p["id"] == data.get("product")), None) if data.get("product") else None


def given(ct: ChoreType, data: dict) -> str:
    """"💊 BioGaia: 5 drops" """
    product = find(ct, data)
    return f"{ct.icon} " + (": ".join(x for x in (product and product["name"], amount_text(product, data.get("amount"))) if x) or "Given")


def buttons(ct: ChoreType) -> list[dict]:
    """One for each product in use."""
    now = [p for p in ct.products if p["in_use"]]
    if not now:
        return [{"label": f"{ct.icon} Given", "data": {"product": None} if ct.products else {}}]
    return [
        {
            "key": f"product:{p['id']}",
            "label": " ".join(x for x in (ct.icon, p["name"], amount_text(p, p.get("amount"))) if x),
            "data": {"product": p["id"], "amount": p.get("amount")},
        }
        for p in now
    ]


def filled_in(ct: ChoreType, data: dict, just_now: bool) -> dict:
    """What an entry that doesn't say it leaves open: the product, if it is made
    now and there is only one in use, and its usual amount."""
    now = [p for p in ct.products if p["in_use"]]
    if "product" not in data and just_now and len(now) == 1:
        data = {**data, "product": now[0]["id"]}
    product = find(ct, data)
    return {**data, "amount": product.get("amount")} if product and "amount" not in data else data


# ---------- what it contains ----------

CAME_FROM = text("json_extract(events.data, '$.from_event') = :source")  # as in the index, see init_db


def coming_from(db: Session, event_id: int) -> list[Event]:
    return list(db.execute(select(Event).where(CAME_FROM).params(source=event_id)).scalars())


def follow(db: Session, event: Event) -> None:
    """Brings what comes from this (already saved) entry in line with it."""
    data = event.data or {}
    product = next((p for p in products(db, event.chore_type) if p["id"] == data.get("product")), {}) if data.get("product") else {}
    wanted = set(product.get("contains", []))
    for e in coming_from(db, event.id):
        if e.chore_type not in wanted:
            db.delete(e)
            continue
        wanted.discard(e.chore_type)
        for name, value in _like(event).items():
            if getattr(e, name) != value:
                setattr(e, name, value)
    for kind in wanted:
        db.add(Event(chore_type=kind, **_like(event)))


def _like(event: Event) -> dict:
    return {
        "child_id": event.child_id, "timestamp": event.timestamp, "person_id": event.person_id,
        "data": {"from_event": event.id, "from": event.chore_type, "product": event.data["product"]},
    }


def follow_all(db: Session, kind: str, product_id: str) -> None:
    """After what a product contains was changed: for every child."""
    for e in db.execute(select(Event).where(Event.chore_type == kind)).scalars().all():
        if (e.data or {}).get("product") == product_id:
            follow(db, e)


def replace_contained(db: Session, old: str, new: str | None) -> None:
    """A kind was merged into another one, or deleted (None)."""
    for row in db.execute(select(Setting).where(Setting.key.startswith("products:"))).scalars().all():
        items = (row.value or {}).get("items", [])
        if any(old in p.get("contains", []) for p in items):
            row.value = {"items": [
                {**p, "contains": sorted({new if c == old else c for c in p.get("contains", [])} - {None, row.key.split(":", 1)[1]})}
                for p in items
            ]}


def merge_products(db: Session, key: str, imported: dict) -> None:
    """From a backup: the ones not known here are added."""
    kind = key.split(":", 1)[1]
    mine = products(db, kind)
    known = {p["id"] for p in mine}
    save_products(db, kind, mine + [p for p in imported.get("items", []) if p.get("id") not in known])
