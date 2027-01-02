"""
Merging a kind of the family's own into another one, usually the built-in that
came later ("Vitamin D" made by hand before the app had it). All its entries
move over, for every child; what the other kind has no question for is kept as
text in the notes. Its reminder is taken along unless the other one has its own.

The old key is remembered: a phone that was offline, a script or an old backup
may still send entries under it.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import products
from app.api import MERGED_KINDS, _all_chore_type_metas, _custom_chore_type, _get_chore_type, _set_setting
from app.children import all_children, as_child, disabled_types, find_setting, own_types, set_disabled_types
from app.chore_types.base import REGISTRY, ChoreType, FieldDef, format_duration_minutes
from app.db import get_db
from app.models import CustomChoreType, Event, PushSubscription, QuickActionDef, Setting, as_utc, utcnow

router = APIRouter(prefix="/api/chore-types")

MOVED_SETTINGS = ("schedule", "interval", "reminder", "nudge")
TEXT = ("text", "textarea")


def _as_text(f: FieldDef, value) -> str:
    if f.type == "boolean":
        return f.label
    if f.type == "select":
        value = next((o.label for o in f.options or [] if o.value == value), value)
    elif f.display == "duration" and isinstance(value, (int, float)):
        value = format_duration_minutes(value)
    elif isinstance(value, list):
        value = ", ".join(map(str, value))
    return f"{f.label}: {value}{f' {f.unit}' if f.unit and f.display != 'duration' else ''}"


def converted(data: dict, source: ChoreType, target: ChoreType) -> tuple[dict, str]:
    """(data for the other kind, what didn't fit there)"""
    fields = {f.name: f for f in target.fields}
    out: dict = {}
    left = []
    for f in source.fields:
        value = data.get(f.name)
        if value is None or value == "" or value is False or value == []:
            continue
        to = fields.get(f.name)
        fits = to and (to.type == f.type or (to.type in TEXT and f.type in TEXT))
        if fits and (f.type != "select" or any(o.value == value for o in to.options or [])):
            out[f.name] = value
        elif f.name != "ended_at" or not source.has_start_end:  # its duration says it
            left.append(_as_text(f, value))
    return out, ", ".join(left)


def move_event(event: Event, source: ChoreType, target: ChoreType) -> None:
    if not event.data.get("from_event"):
        data, left = converted(event.data, source, target)
        if left and any(f.name == "notes" for f in target.fields):
            data["notes"] = "\n".join(x for x in (data.get("notes"), left) if x)
        elif left:
            event.notes = "\n".join(x for x in (event.notes, left) if x)
        event.data = target.compute_derived(data, as_utc(event.timestamp))
    event.chore_type = target.key


def _can_take(source: ChoreType, target: ChoreType) -> bool:
    return (
        target.per_child
        and not any(f.type == "entries" for f in target.fields)
        and (source.has_start_end or not target.has_start_end)
    )


class MergeIn(BaseModel):
    into: str


@router.get("/{key}/merge")
def merge_targets(key: str, db: Session = Depends(get_db)):
    """Where its entries could go, the likeliest first."""
    row = db.get(CustomChoreType, key)
    if row is None:
        raise HTTPException(400, "Only a kind of your own can be merged into another one")
    source = _custom_chore_type(row)
    own = own_types(db)
    metas = _all_chore_type_metas(db)
    found = [ct for ct in REGISTRY.values() if ct.key not in own or ct.key == key]
    found += [_custom_chore_type(c) for c in db.execute(select(CustomChoreType).where(CustomChoreType.key != key)).scalars()]

    def words(text: str) -> set[str]:
        return set(text.lower().replace("_", " ").split())

    def alike(ct: ChoreType) -> float:
        mine, other = words(source.label), words(ct.label)
        return 2 if ct.key == key else len(mine & other) / max(1, len(mine | other))

    out = [
        {
            "key": ct.key, "is_builtin": ct.is_builtin, "likely": alike(ct) >= 0.5,
            # one of the same key hides the built-in, whose own name is meant then
            "label": (ct.key != key and ct.key in metas and metas[ct.key].label_override) or ct.label,
            "icon": (ct.key != key and ct.key in metas and metas[ct.key].icon_override) or ct.icon,
        }
        for ct in sorted(found, key=alike, reverse=True)
        if _can_take(source, ct)
    ]
    return out


@router.post("/{key}/merge")
def merge(key: str, body: MergeIn, db: Session = Depends(get_db)):
    """`into` may be the same key, when a built-in kind of that name came later."""
    row = db.get(CustomChoreType, key)
    if row is None:
        raise HTTPException(400, "Only a kind of your own can be merged into another one")
    source = _custom_chore_type(row)
    same = body.into == key
    if same and key not in REGISTRY:
        raise HTTPException(400, "Choose another kind")
    target = REGISTRY[key] if same else _get_chore_type(body.into, db)
    if not _can_take(source, target):
        raise HTTPException(400, "These two are recorded too differently")

    children = all_children(db)
    off = {c.id: disabled_types(db, c.id) for c in children}
    used = {c.id: db.execute(select(Event.id).where(Event.chore_type == target.key, Event.child_id == c.id).limit(1)).first() for c in children}
    metas = _all_chore_type_metas(db)

    events = db.execute(select(Event).where(Event.chore_type == key)).scalars().all()
    moved_to = {c.id for c in children if any(e.child_id == c.id for e in events)}
    for e in events:
        move_event(e, source, target)

    for c in children:
        now_off = off[c.id] - {key}
        if key not in off[c.id]:
            with as_child(c.id):
                # a child that had neither keeps the built-in off
                if target.key in off[c.id] and (c.id in moved_to or len(children) == 1):
                    now_off -= {target.key}
                    _set_setting(db, f"child:{c.id}:resumed:{target.key}", {"at": utcnow().isoformat()})
        elif same:
            now_off |= {key}
        off[c.id] = now_off

    if not same:
        for c in children:
            for name in MOVED_SETTINGS:
                mine = find_setting(db, f"child:{c.id}:{name}:{key}")
                new_key = f"child:{c.id}:{name}:{target.key}"
                if mine is not None and find_setting(db, new_key) is None and not used[c.id]:
                    _set_setting(db, new_key, mine.value)
        for s in db.execute(select(Setting).where(Setting.key.endswith(f":{key}", autoescape=True))).scalars().all():
            db.delete(s)
        mine, other = metas.get(key), metas.get(target.key)
        if mine and other and not any(used.values()):
            other.sort_order = mine.sort_order  # it takes its place on the page
        if mine:
            db.delete(mine)
        products.replace_contained(db, key, target.key)
        for p in db.execute(select(PushSubscription)).scalars():
            if key in (p.muted_types or []):
                p.muted_types = [k for k in p.muted_types if k != key]
    elif key in metas:
        metas[key].label_override = metas[key].icon_override = None
    for qa in db.execute(select(QuickActionDef).where(QuickActionDef.chore_type_key == key)).scalars().all():
        db.delete(qa)
    db.delete(row)
    known = find_setting(db, MERGED_KINDS)
    _set_setting(db, MERGED_KINDS, {**{k: target.key if v == key else v for k, v in ((known.value or {}) if known else {}).items()}, key: target.key})
    db.flush()  # from here on it is no longer one of the family's own types
    for c in children:
        set_disabled_types(db, c.id, off[c.id])
        db.flush()
    db.commit()
    return {"ok": True, "moved": len(events), "into": target.key}
