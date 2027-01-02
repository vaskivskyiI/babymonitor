import copy
from collections import Counter, defaultdict
import math
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.chore_types.base import REGISTRY, ChoreType, FieldDef, FieldOption
from app import schedule as sched
from app import food_names, products, relevance
from app.children import (
    all_children,
    child_events,
    child_key,
    choose_types_by_age,
    current_child,
    disabled_types,
    find_setting,
    get_child,
    is_shared,
    own_types,
    pause_end,
    pause_key,
    pause_over,
    set_disabled_types,
    types_chosen,
)
from app.chore_types.feeding import split_foods
from app.custom_types import DynamicChoreType
from app.db import get_db
from app.feeding_guidance import feeding_guidance
from app.models import Account, ChoreTypeMeta, CustomChoreType, Event, HealthRecord, Moment, Person, QuickActionDef, Setting, as_utc
from app.reference_ranges import (
    growth_band,
    growth_field,
    growth_value_at_z,
    growth_z,
    reference_range,
    z_to_percentile,
)
from app.schemas import (
    ButtonUpdate,
    ChoreTypeMetaUpdate,
    CompetitionHiddenUpdate,
    CompetitionWeightsUpdate,
    CustomChoreTypeCreate,
    CustomChoreTypeUpdate,
    EventCreate,
    EventOut,
    EventUpdate,
    HintDismissed,
    NextDueUpdate,
    PersonCreate,
    PersonOut,
    PersonUpdate,
    ProfileOut,
    NudgeUpdate,
    ScheduleUpdate,
    ProfileUpdate,
    QuickActionCreate,
    QuickActionUpdate,
    ReorderRequest,
    SettingsUpdate,
    StatusOut,
    SwitchRequest,
)

router = APIRouter(prefix="/api")

PROFILE_KEY = "profile"
MERGED_KINDS = "merged_kinds"  # old key -> the kind it was merged into


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _custom_chore_type(row: CustomChoreType) -> DynamicChoreType:
    fields = []
    for f in row.fields_json:
        f = dict(f)
        if f.get("options"):
            f["options"] = [FieldOption(**o) for o in f["options"]]
        fields.append(FieldDef(**f))
    return DynamicChoreType(row.key, row.label, row.icon, fields, row.interval_minutes, bool(row.has_start_end))


def _get_chore_type(key: str, db: Session | None = None):
    return db.remembered(("type", key), lambda: _find_chore_type(key, db)) if db is not None else _find_chore_type(key)


def _find_chore_type(key: str, db: Session | None = None):
    """Look up a chore type by key: the family's own (DB-defined) types, then
    the builtin Python plugins. Works regardless of enabled/sort state -
    that's only applied when *listing* types."""
    ct = None if db is not None and key in own_types(db) else REGISTRY.get(key)
    if ct is not None:
        ct = copy.copy(ct)
    elif db is not None:
        row = db.get(CustomChoreType, key)
        if row is not None:
            ct = _custom_chore_type(row)
    if ct is None:
        raise HTTPException(404, f"Unknown chore type '{key}'")
    if db is not None:
        m = db.get(ChoreTypeMeta, key)
        if m:
            if m.label_override:
                ct.label = m.label_override
            if m.icon_override:
                ct.icon = m.icon_override
        products.attach(db, ct)
    return ct


def merged_kinds(db: Session) -> dict[str, str]:
    row = find_setting(db, MERGED_KINDS)
    return {k: v for k, v in (row.value or {}).items() if k not in own_types(db)} if row else {}


def _all_chore_type_metas(db: Session) -> dict[str, ChoreTypeMeta]:
    return {m.key: m for m in db.execute(select(ChoreTypeMeta)).scalars().all()}


def _disabled_keys(db: Session, metas: dict[str, ChoreTypeMeta]) -> set[str]:
    """Types switched off for the current child; shared ones for everybody."""
    return disabled_types(db, current_child(db).id) | _shared_off(db, metas)


def _shared_off(db: Session, metas: dict[str, ChoreTypeMeta]) -> set[str]:
    return {k for k, m in metas.items() if is_shared(k) and not m.enabled and not pause_over(db, 0, k)}


def _effective_chore_types(db: Session, enabled_only: bool = True) -> list[ChoreType]:
    """Builtin + custom chore types, merged, with label/icon overrides
    applied and sorted/filtered per ChoreTypeMeta."""
    metas = _all_chore_type_metas(db)
    # shallow-copy builtins so label/icon overrides never leak into the
    # shared REGISTRY singletons used elsewhere in the process
    own = own_types(db)
    items: list[ChoreType] = [copy.copy(ct) for ct in REGISTRY.values() if ct.key not in own]
    items += [_custom_chore_type(c) for c in db.execute(select(CustomChoreType)).scalars().all()]

    def sort_key(ct: ChoreType):
        m = metas.get(ct.key)
        return (m.sort_order if m else 10_000, ct.key)

    items.sort(key=sort_key)
    off = _disabled_keys(db, metas) if enabled_only else set()

    result = []
    for ct in items:
        if ct.key in off:
            continue
        m = metas.get(ct.key)
        if m:
            if m.label_override:
                ct.label = m.label_override
            if m.icon_override:
                ct.icon = m.icon_override
        products.attach(db, ct)
        result.append(ct)
    return result


def _interval_minutes(db: Session, ct) -> int | None:
    setting = find_setting(db, child_key(db, "interval", ct.key))
    if setting and setting.value and "interval_minutes" in setting.value:
        return setting.value["interval_minutes"]
    return ct.default_interval_minutes


def _reminder_enabled(db: Session, key: str) -> bool:
    """Master on/off for a chore type's reminder, independent of its interval
    (so turning it off keeps the configured interval for when it's turned
    back on). Defaults to on."""
    setting = find_setting(db, child_key(db, "reminder", key))
    if setting and setting.value and "enabled" in setting.value:
        return bool(setting.value["enabled"])
    return True


def _push_lead_minutes(db: Session, key: str) -> int:
    """How many minutes before the due time the push notification goes out
    (0 = at the due time). Shares the `reminder:{key}` row with the on/off flag."""
    setting = find_setting(db, child_key(db, "reminder", key))
    if setting and setting.value:
        return int(setting.value.get("lead_minutes") or 0)
    return 0


def _update_reminder_setting(db: Session, key: str, **changes) -> None:
    setting = find_setting(db, child_key(db, "reminder", key))
    value = dict(setting.value) if setting and setting.value else {}
    value.update(changes)
    _set_setting(db, child_key(db, "reminder", key), value)


def _resumed_at(db: Session, key: str) -> datetime | None:
    """When it was last switched on again after a pause, or came back by itself."""
    setting = find_setting(db, child_key(db, "resumed", key))
    times = [as_utc(datetime.fromisoformat(setting.value["at"]))] if setting and setting.value else []
    child_id = current_child(db).id
    if pause_over(db, child_id, key):
        times.append(pause_end(db, child_id, key)[0])
    return max(times, default=None)


def _last_event(db: Session, key: str) -> Event | None:
    stmt = select(Event).where(Event.chore_type == key, child_events(db)).order_by(Event.timestamp.desc(), Event.id.desc()).limit(1)
    return db.execute(stmt).scalars().first()


def _next_due_override(db: Session, key: str, last: Event | None) -> tuple[datetime, datetime | None] | None:
    """A one-off "remind me at X instead" for the current cycle (e.g. a
    longer gap after a night feed) as (due, when it was set). It's tied to
    the event it was set for, so logging the next event drops it and the
    normal interval applies again."""
    setting = find_setting(db, child_key(db, "next_due_override", key))
    if not setting or not setting.value:
        return None
    if setting.value.get("event_id") != (last.id if last else None):
        return None
    try:
        due = as_utc(datetime.fromisoformat(setting.value["due_at"]))
    except (KeyError, ValueError):
        return None
    set_at = setting.value.get("set_at")
    try:
        return due, (as_utc(datetime.fromisoformat(set_at)) if set_at else None)
    except ValueError:
        return due, None


def _schedule_for(db: Session, ct) -> dict:
    """The chore type's reminder schedule: what was configured in the app, or -
    for anything never touched - exactly what it did before schedules existed
    (its interval setting / default, or once-per-calendar-day)."""
    s = find_setting(db, child_key(db, "schedule", ct.key))
    if s and s.value and s.value.get("mode"):
        return sched.normalize(s.value)
    return sched.from_legacy(_interval_minutes(db, ct), ct.daily_reminder)


USUAL_DAYS = 14  # history used to learn when a once-a-day item is usually done
USUAL_MIN_DAYS = 3


def _once_a_day(schedule: dict) -> bool:
    """Items done once per calendar day: that mode, or a single aimed time every day."""
    return schedule.get("mode") == "calendar_day" or (
        schedule.get("mode") == "times" and schedule.get("every_days", 1) == 1 and len(schedule.get("times", [])) == 1
    )


def _usual_minute(db: Session, ct, tz: ZoneInfo) -> int | None:
    """Minute of the local day this once-a-day item is usually logged, from the
    last two weeks (circular mean - 23:50 and 00:10 average to midnight), or
    None while there are too few days or the times are all over the clock."""
    since = _now() - timedelta(days=USUAL_DAYS)
    first_of_day: dict[date, int] = {}
    for (ts,) in db.execute(
        select(Event.timestamp).where(Event.chore_type == ct.key, child_events(db), Event.timestamp >= since).order_by(Event.timestamp)
    ):
        local = as_utc(ts).astimezone(tz)
        first_of_day.setdefault(local.date(), local.hour * 60 + local.minute)
    if len(first_of_day) < USUAL_MIN_DAYS:
        return None
    angles = [2 * math.pi * m / 1440 for m in first_of_day.values()]
    x = sum(math.cos(a) for a in angles) / len(angles)
    y = sum(math.sin(a) for a in angles) / len(angles)
    if math.hypot(x, y) < 0.5:
        return None
    return round(math.atan2(y, x) / (2 * math.pi) * 1440) % 1440


NUDGE_DEFAULT = {"enabled": True, "before_minutes": 45, "after_minutes": 150}


def _nudge_cfg(db: Session, key: str) -> dict:
    """"Usually done about now" reminders for once-a-day items: on/off and the
    window around the usual time (minutes before / after) in which logging
    something else triggers the question."""
    s = find_setting(db, child_key(db, "nudge", key))
    cfg = dict(NUDGE_DEFAULT)
    if s and s.value:
        cfg.update({k: s.value[k] for k in NUDGE_DEFAULT if k in s.value})
    return cfg


@router.put("/chore-types/{key}/nudge")
def update_nudge(key: str, body: NudgeUpdate, db: Session = Depends(get_db)):
    ct = _get_chore_type(key, db)
    cfg = _nudge_cfg(db, ct.key)
    if body.enabled is not None:
        cfg["enabled"] = body.enabled
    if body.before_minutes is not None:
        cfg["before_minutes"] = body.before_minutes
    if body.after_minutes is not None:
        cfg["after_minutes"] = body.after_minutes
    _set_setting(db, child_key(db, "nudge", ct.key), cfg)
    db.commit()
    return cfg


def _schedule_interval(schedule: dict) -> int | None:
    return schedule.get("interval_minutes") if schedule.get("mode") == "interval" else None


def _next_due_info(db: Session, ct, last: Event | None, tz: ZoneInfo) -> dict:
    """{"due", "overridden", "armed_at"}: when the reminder is due, whether
    that was set by hand, and when this due time came into being (the last
    event, or the moment it was overridden) - push uses that to avoid
    announcing a due time the instant it was set. `due` is None when the
    reminder is switched off or there is nothing to count from."""
    if not _reminder_enabled(db, ct.key):
        return {"due": None, "overridden": False, "armed_at": None}
    override = _next_due_override(db, ct.key, last)
    if override is not None:
        due, set_at = override
        return {"due": due, "overridden": True, "armed_at": set_at}
    resumed = _resumed_at(db, ct.key)
    if last is not None and resumed and as_utc(last.timestamp) < resumed:
        last = None  # from before a pause: nothing is overdue since then
    last_ts = as_utc(last.timestamp) if last else None
    if last is not None and ct.has_start_end:
        # counted from when it ended (e.g. waking up); nothing due while it is still going
        last_ts = ct.reminder_anchor(last.data, last_ts)
        if last_ts is None:
            return {"due": None, "overridden": False, "armed_at": None}
    return {
        "due": sched.next_due(_schedule_for(db, ct), last_ts, _now(), tz),
        "overridden": False,
        "armed_at": last_ts,
    }


def _compute_next_due(db: Session, ct, last: Event | None, tz: ZoneInfo) -> tuple[datetime | None, bool]:
    """(next_due, is_overridden). None when the reminder is switched off."""
    info = _next_due_info(db, ct, last, tz)
    return info["due"], info["overridden"]


def _session_window_minutes(db: Session, ct) -> int | None:
    if not ct.session_window_configurable:
        return None
    setting = find_setting(db, child_key(db, "session_window", ct.key))
    if setting and setting.value and "session_window_minutes" in setting.value:
        return setting.value["session_window_minutes"]
    return ct.default_session_window_minutes


def _set_setting(db: Session, key: str, value: dict) -> None:
    setting = find_setting(db, key)
    if setting is None:
        setting = Setting(key=key, value={})
        db.add(setting)
    setting.value = value


def _event_out(ct, event: Event, db: Session | None = None) -> EventOut:
    event.timestamp = as_utc(event.timestamp)
    event.created_at = as_utc(event.created_at)
    event.updated_at = as_utc(event.updated_at)
    out = EventOut.model_validate(event)
    out.summary = ct.summarize(event.data)
    if db is not None and event.data.get("from"):  # e.g. vitamin D in a probiotic
        source = _get_chore_type(event.data["from"], db)
        product = products.find(source, event.data)
        out.summary = f"{ct.icon} from {source.label}" + (f": {product['name']}" if product else "")
    if db is not None and event.person_id is not None:
        names = db.remembered("people", lambda: dict(db.execute(select(Person.id, Person.name)).tuples().all()))
        out.person_name = names.get(event.person_id)
    return out


# ---------- people ----------


@router.get("/people", response_model=list[PersonOut])
def list_people(db: Session = Depends(get_db)):
    return db.execute(select(Person).order_by(Person.sort_order, Person.id)).scalars().all()


@router.post("/people", response_model=PersonOut)
def create_person(body: PersonCreate, db: Session = Depends(get_db)):
    max_order = db.execute(select(Person)).scalars().all()
    next_order = (max((p.sort_order for p in max_order), default=-1)) + 1
    row = Person(name=body.name.strip(), color=body.color, sort_order=next_order)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.put("/people/{person_id}", response_model=PersonOut)
def update_person(person_id: int, body: PersonUpdate, db: Session = Depends(get_db)):
    row = db.get(Person, person_id)
    if row is None:
        raise HTTPException(404, "Person not found")
    if body.name is not None:
        row.name = body.name.strip()
    if "color" in body.model_fields_set:
        row.color = body.color
    db.commit()
    return row


@router.delete("/people/{person_id}")
def delete_person(person_id: int, db: Session = Depends(get_db)):
    row = db.get(Person, person_id)
    if row is None:
        raise HTTPException(404, "Person not found")
    if db.execute(select(Account.id).where(Account.person_id == person_id)).first():
        raise HTTPException(409, "This person has a login - an admin has to remove that first")
    # events keep their history - just drop the attribution rather than
    # deleting logged chores when a person is removed
    for e in db.execute(select(Event).where(Event.person_id == person_id)).scalars().all():
        e.person_id = None
    for m in db.execute(select(Moment).where(Moment.person_id == person_id)).scalars().all():
        m.person_id = None
    for h in db.execute(select(HealthRecord).where(HealthRecord.person_id == person_id)).scalars().all():
        h.person_id = None
    db.delete(row)
    db.commit()
    return {"ok": True}


# ---------- profile (baby's birth date / name / timezone) ----------


def _get_profile_dict(db: Session) -> dict:
    """The current child's details plus the household's timezone."""
    setting = find_setting(db, PROFILE_KEY)
    child = current_child(db)
    return {
        "name": child.name,
        "birth_date": child.birth_date.isoformat() if child.birth_date else None,
        "birth_time": child.birth_time,
        "birth_weight_g": child.birth_weight_g,
        "birth_length_cm": child.birth_length_cm,
        "sex": child.sex,
        "timezone": (setting.value or {}).get("timezone") if setting else None,
    }


def _profile_timezone(profile: dict) -> ZoneInfo:
    name = profile.get("timezone") or "UTC"
    try:
        return ZoneInfo(name)
    except Exception:
        return ZoneInfo("UTC")


def local_days(tz: ZoneInfo):
    """A function giving the local calendar day of a UTC time, for going
    through years of entries: the offset is looked up once an hour."""
    offsets: dict[int, timedelta] = {}

    def day(ts: datetime) -> date:
        hour = ts.toordinal() * 24 + ts.hour
        offset = offsets.get(hour)
        if offset is None:
            offset = offsets[hour] = ts.astimezone(tz).utcoffset()
        return (ts + offset).date()

    return day


def _age_days(profile: dict, at: datetime) -> int | None:
    bd = profile.get("birth_date")
    if not bd:
        return None
    birth = date.fromisoformat(bd)
    return (at.date() - birth).days


@router.get("/profile", response_model=ProfileOut)
def get_profile(db: Session = Depends(get_db)):
    profile = _get_profile_dict(db)
    tz = _profile_timezone(profile)
    age = _age_days(profile, _now().astimezone(tz))
    return ProfileOut(
        name=profile.get("name"),
        birth_date=date.fromisoformat(profile["birth_date"]) if profile.get("birth_date") else None,
        birth_time=profile.get("birth_time"),
        birth_weight_g=profile.get("birth_weight_g"),
        birth_length_cm=profile.get("birth_length_cm"),
        sex=profile.get("sex"),
        timezone=profile.get("timezone") or "UTC",
        age_days=age,
        stage=_stage(db),
    )


def _stage(db: Session) -> dict | None:
    """The set to suggest now that the child has reached a new stage."""
    months = _months_old(db)
    row = find_setting(db, child_key(db, "stages_seen"))
    reached = relevance.stage_reached(months, (row.value or {}).get("keys", []) if row else [])
    if not reached:
        return None
    off = _disabled_keys(db, _all_chore_type_metas(db))
    p = relevance.preset_out(reached, _effective_chore_types(db, enabled_only=False), off, months)
    return {k: p[k] for k in ("key", "label", "icon")} if p["start"] or p["pause"] else None


def _months_old(db: Session) -> float | None:
    return relevance.months_old(current_child(db).birth_date, _now().astimezone(_profile_timezone(_get_profile_dict(db))).date())


def _stage_seen(db: Session, key: str) -> None:
    name = child_key(db, "stages_seen")
    row = find_setting(db, name)
    _set_setting(db, name, {"keys": sorted({*((row.value or {}).get("keys", []) if row else []), key})})


@router.put("/chore-types/presets/{key}/seen")
def dismiss_stage(key: str, db: Session = Depends(get_db)):
    """"Not now": this set isn't suggested again."""
    if key not in {p["key"] for p in relevance.PRESETS}:
        raise HTTPException(404, "Unknown set")
    _stage_seen(db, key)
    db.commit()
    return {"ok": True}


@router.put("/profile", response_model=ProfileOut)
def update_profile(body: ProfileUpdate, db: Session = Depends(get_db)):
    child = current_child(db)
    sent = body.model_fields_set
    first_birth_date = child.birth_date is None and body.birth_date is not None
    if "sex" in sent and body.sex not in (None, "", "boy", "girl"):
        raise HTTPException(400, "sex must be 'boy', 'girl' or empty")
    for field in ("name", "birth_date", "birth_time", "birth_weight_g", "birth_length_cm", "sex"):
        if field in sent:
            setattr(child, field, getattr(body, field) or None)
    if "timezone" in sent:
        _set_setting(db, PROFILE_KEY, {"timezone": body.timezone or "UTC"})
    if first_birth_date and not types_chosen(db, child.id):
        if not db.execute(select(Event.id).where(Event.child_id == child.id).limit(1)).first():
            choose_types_by_age(db, child)
    db.commit()
    return get_profile(db)


@router.get("/calculators/feeding")
def calculator_feeding(
    age_days: int | None = None,
    weight_g: float | None = None,
    db: Session = Depends(get_db),
):
    profile = _get_profile_dict(db)
    tz = _profile_timezone(profile)
    if age_days is None:
        age_days = _age_days(profile, _now().astimezone(tz))
    if weight_g is None:
        stmt = select(Event).where(Event.chore_type == "weight", child_events(db)).order_by(Event.timestamp.desc(), Event.id.desc()).limit(1)
        last_weight = db.execute(stmt).scalars().first()
        if last_weight:
            weight_g = last_weight.data.get("weight_g")
    result = feeding_guidance(age_days, weight_g)
    if result is None:
        raise HTTPException(400, "Set a birth date in Settings, or pass ?age_days= explicitly")
    result["weight_g"] = weight_g
    return result


def _quick_action_dict(row: QuickActionDef) -> dict:
    return {
        "id": row.id,
        "label": row.label,
        "mode": row.mode,
        "entries_field": row.entries_field,
        "match_field": row.match_field,
        "match_value": row.match_value,
        "target_field": row.target_field,
        "value": row.value,
    }


def _configured_quick_actions(db: Session, key: str) -> list[dict]:
    rows = db.remembered(
        "quick_actions",
        lambda: db.execute(select(QuickActionDef).order_by(QuickActionDef.sort_order, QuickActionDef.id)).scalars().all(),
    )
    return [_quick_action_dict(r) for r in rows if r.chore_type_key == key]


# ---------- most-used values ("smart presets") ----------

COMMON_LOOKBACK_DAYS = 5
USAGE_KEEP = 60


def _rank_by_use(values: list) -> list:
    """Distinct values, most frequent first; ties go to the more recent one.
    `values` is in chronological order (oldest first)."""
    counts = Counter(values)
    last_seen = {v: i for i, v in enumerate(values)}
    return sorted(counts, key=lambda v: (-counts[v], -last_seen[v]))


def _event_amounts(db: Session, chore_type: str, field: str) -> list:
    """Amounts actually logged recently, oldest first: the top-level `field`
    of each event, or - for entries-based types - each checkpoint's
    amount_ml (or its weight difference, rounded to 5 ml/g)."""
    since = _now() - timedelta(days=COMMON_LOOKBACK_DAYS)
    stmt = (
        select(Event)
        .where(Event.chore_type == chore_type, child_events(db), Event.timestamp >= since)
        .order_by(Event.timestamp.asc())
    )
    out = []
    for e in db.execute(stmt).scalars():
        v = e.data.get(field)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
            out.append(v)
        for en in e.data.get("entries") or []:
            if not isinstance(en, dict):
                continue
            a = en.get("amount_ml")
            wb, wa = en.get("weight_before_g"), en.get("weight_after_g")
            if isinstance(a, (int, float)) and a > 0:
                out.append(a)
            elif isinstance(wb, (int, float)) and isinstance(wa, (int, float)) and wa - wb > 0:
                out.append(round((wa - wb) / 5) * 5)
    return out


def _usage_raw(db: Session, scope: str) -> list:
    s = find_setting(db, f"usage:{scope}")
    return list(s.value.get("values", [])) if s and s.value else []


def _recent_usage(raw: list) -> list:
    """Picked values from the last COMMON_LOOKBACK_DAYS, oldest first. Entries
    are [value, iso time]; bare numbers (older format) count as recent."""
    cutoff = (_now() - timedelta(days=COMMON_LOOKBACK_DAYS)).isoformat()
    out = []
    for item in raw:
        if isinstance(item, list) and len(item) == 2:
            if item[1] >= cutoff:
                out.append(item[0])
        else:
            out.append(item)
    return out


def _ranked_amounts(db: Session, ct) -> list:
    """ct.default_amounts replaced by what's been used lately, same length as
    the defaults: the most common values, defaults fill the rest, ascending."""
    n = len(ct.default_amounts)
    ranked = [v for v in _rank_by_use(_event_amounts(db, ct.key, ct.adaptive_amount_field))]
    ranked = [int(v) if float(v).is_integer() else v for v in ranked][:n]
    for d in ct.default_amounts:
        if len(ranked) >= n:
            break
        if d not in ranked:
            ranked.append(d)
    return sorted(ranked)  # the most used values, shown smallest to largest


FOODS_LOOKBACK_DAYS = 60


def _foods(db: Session) -> list[str]:
    """What was eaten lately, as written down, most common first."""
    since = _now() - timedelta(days=FOODS_LOOKBACK_DAYS)
    stmt = (
        select(Event.data)
        .where(Event.chore_type == "feeding", child_events(db), Event.timestamp >= since)
        .order_by(Event.timestamp)
    )
    called = food_names.namer(db)
    written: dict[str, str] = {}  # in the latest spelling
    eaten = []
    for data in db.execute(stmt).scalars():
        for e in data.get("entries") or []:
            for food in split_foods(isinstance(e, dict) and e.get("food")):
                food = called(food)
                written[food.lower()] = food
                eaten.append(food.lower())
    return [written[f] for f in _rank_by_use(eaten)[:20]]


@router.get("/common-values")
def common_values(db: Session = Depends(get_db)):
    """Most-used values per scope, most common first, for presets in the UI:
    `feeding` (ml per checkpoint), `water`, `foods` (names), and `due:<chore type>` (reminder
    intervals in minutes that were picked). Scopes with no history are omitted."""
    result = {}
    for key, field in (("feeding", "amount_ml"), ("water", "amount_ml")):
        ranked = _rank_by_use(_event_amounts(db, key, field))
        if ranked:
            result[key] = [int(v) if float(v).is_integer() else v for v in ranked]
    foods = _foods(db)
    if foods:
        result["foods"] = foods
    for s in db.execute(select(Setting).where(Setting.key.like("usage:%"))).scalars():
        ranked = _rank_by_use(_recent_usage(list((s.value or {}).get("values", []))))
        if ranked:
            result[s.key[len("usage:"):]] = ranked
    return result


class UsageIn(BaseModel):
    scope: str
    value: float


@router.post("/usage")
def record_usage(body: UsageIn, db: Session = Depends(get_db)):
    """Remember a value picked from a preset list (e.g. a reminder interval)
    so it can be offered first next time."""
    values = _usage_raw(db, body.scope)
    values.append([int(body.value) if float(body.value).is_integer() else body.value, _now().isoformat()])
    _set_setting(db, f"usage:{body.scope}", {"values": values[-USAGE_KEEP:]})
    db.commit()
    return {"ok": True}


def _type_use(db: Session) -> dict[str, dict]:
    rows = db.execute(
        select(Event.chore_type, func.count(Event.id), func.min(Event.timestamp), func.max(Event.timestamp))
        .where(child_events(db))
        .group_by(Event.chore_type)
    )
    return {key: {"n": n, "first": as_utc(first), "last": as_utc(last)} for key, n, first, last in rows}


def _recent_data(db: Session, key: str, use: dict | None) -> list[dict]:
    if not use:
        return []
    since = use["last"] - relevance.BUTTON_IDLE
    return list(
        db.execute(select(Event.data).where(Event.chore_type == key, child_events(db), Event.timestamp >= since)).scalars()
    )


@router.put("/chore-types/{key}/buttons")
def update_button(key: str, body: ButtonUpdate, db: Session = Depends(get_db)):
    """Keep a button, hide it, or let it follow use (`auto`)."""
    ct = _get_chore_type(key, db)
    name = child_key(db, "buttons", ct.key)
    row = find_setting(db, name)
    choices = dict(row.value or {}) if row else {}
    choices.pop(body.key, None)
    if body.show != "auto":
        choices[body.key] = body.show
    _set_setting(db, name, choices)
    db.commit()
    return choices


@router.put("/chore-types/{key}/hint")
def dismiss_hint(key: str, body: HintDismissed, db: Session = Depends(get_db)):
    """"Not now": starting it isn't suggested again, pausing it not for two months."""
    ct = _get_chore_type(key, db)
    _set_setting(db, child_key(db, "hint_off", ct.key), {"do": body.do, "at": _now().isoformat()})
    db.commit()
    return {"ok": True}


@router.get("/chore-types")
def list_chore_types(include_disabled: bool = False, db: Session = Depends(get_db)):
    """Each with how it is recorded, its use so far (`records`, `first_at`,
    `last_at`), the buttons worth showing and possibly a `hint` to start or
    pause it - see app/relevance.py."""
    off = _disabled_keys(db, _all_chore_type_metas(db))
    types = _effective_chore_types(db, enabled_only=not include_disabled)
    use = _type_use(db)
    months = _months_old(db)
    resumed = {ct.key: _resumed_at(db, ct.key) for ct in types}
    dismissed = {ct.key: s.value for ct in types if (s := find_setting(db, child_key(db, "hint_off", ct.key)))}
    hints = relevance.hints(types, off, use, months, dismissed, resumed, _now())
    result = []
    for ct in types:
        schedule = _schedule_for(db, ct)
        d = ct.as_dict(_schedule_interval(schedule), _session_window_minutes(db, ct))
        d["schedule"] = schedule
        d["nudge"] = _nudge_cfg(db, ct.key)
        d["has_start_end"] = ct.has_start_end
        builtin_qa = list(d.get("quick_actions") or [])
        if ct.adaptive_amount_field:
            builtin_qa = ct.amount_quick_actions(_ranked_amounts(db, ct))
        own_qa = _configured_quick_actions(db, ct.key)
        # the first three of feeding are rows of the database since before the others existed
        there = {a["match_value"] for a in own_qa if a["mode"] == "log"}
        builtin_qa = [a for a in builtin_qa if a.get("match_value") not in there]
        u = use.get(ct.key)
        recent = _recent_data(db, ct.key, u) if ct.adaptive_actions else []
        buttons = find_setting(db, child_key(db, "buttons", ct.key))
        d["quick_actions"] = relevance.mark_buttons(ct, own_qa + builtin_qa, buttons.value if buttons else {}, u, recent, months)
        d["ranked_actions"] = bool(ct.adaptive_amount_field)  # amounts that change with use
        d["records"] = u["n"] if u else 0
        d["first_at"] = u["first"] if u else None
        d["last_at"] = u["last"] if u else None
        d["fits_age"] = relevance.fits(ct, months)
        d["hint"] = hints.get(ct.key)
        d["is_builtin"] = ct.is_builtin
        d["enabled"] = ct.key not in off
        end = pause_end(db, current_child(db).id, ct.key) if ct.key in off else None
        d["paused_until"] = end[1] if end else None
        d["per_child"] = ct.per_child
        d["reminder_enabled"] = _reminder_enabled(db, ct.key)
        d["push_lead_minutes"] = _push_lead_minutes(db, ct.key)
        result.append(d)
    return result


@router.post("/chore-types/{key}/quick-actions")
def create_quick_action(key: str, body: QuickActionCreate, db: Session = Depends(get_db)):
    _get_chore_type(key, db)  # 404s if unknown
    max_order = db.execute(
        select(QuickActionDef).where(QuickActionDef.chore_type_key == key)
    ).scalars().all()
    next_order = (max((r.sort_order for r in max_order), default=-1)) + 1
    values = body.model_dump()
    # mode="log" (just append a new checkpoint entry) has no target field/
    # value - the DB columns stay NOT NULL for the increment/absolute modes,
    # so store harmless sentinels rather than migrating column nullability.
    if values.get("target_field") is None:
        values["target_field"] = ""
    if values.get("value") is None:
        values["value"] = 0.0
    row = QuickActionDef(chore_type_key=key, sort_order=next_order, **values)
    db.add(row)
    db.flush()
    # made on purpose, so it stays even if that kind wasn't used lately
    name = child_key(db, "buttons", key)
    shown = find_setting(db, name)
    _set_setting(db, name, {**((shown.value or {}) if shown else {}), f"own:{row.id}": "always"})
    db.commit()
    db.refresh(row)
    return _quick_action_dict(row)


@router.put("/chore-types/{key}/quick-actions/{action_id}")
def update_quick_action(key: str, action_id: int, body: QuickActionUpdate, db: Session = Depends(get_db)):
    row = db.get(QuickActionDef, action_id)
    if row is None or row.chore_type_key != key:
        raise HTTPException(404, "Quick action not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    db.commit()
    return _quick_action_dict(row)


@router.delete("/chore-types/{key}/quick-actions/{action_id}")
def delete_quick_action(key: str, action_id: int, db: Session = Depends(get_db)):
    row = db.get(QuickActionDef, action_id)
    if row is None or row.chore_type_key != key:
        raise HTTPException(404, "Quick action not found")
    db.delete(row)
    db.commit()
    return {"ok": True}


@router.post("/chore-types")
def create_custom_chore_type(body: CustomChoreTypeCreate, db: Session = Depends(get_db)):
    if body.key in REGISTRY or db.get(CustomChoreType, body.key):
        raise HTTPException(409, f"Chore type '{body.key}' already exists")
    if not body.key.isidentifier() or not body.key.islower():
        raise HTTPException(400, "Key must be lowercase letters/numbers/underscores, e.g. 'tummy_time'")
    merged = merged_kinds(db)
    if merged.pop(body.key, None):  # the name is used for something new
        _set_setting(db, MERGED_KINDS, merged)
    row = CustomChoreType(
        key=body.key,
        label=body.label,
        icon=body.icon,
        fields_json=[f.model_dump() for f in body.fields],
        interval_minutes=body.interval_minutes,
        has_start_end=body.has_start_end,
    )
    db.add(row)
    # place new types at the end of the list
    max_order = db.execute(select(ChoreTypeMeta)).scalars().all()
    next_order = (max((m.sort_order for m in max_order), default=-1)) + 1
    db.add(ChoreTypeMeta(key=body.key, sort_order=next_order, enabled=True))
    db.commit()
    return _get_chore_type(body.key, db).as_dict(body.interval_minutes)


@router.put("/chore-types/{key}/definition")
def update_custom_chore_type(key: str, body: CustomChoreTypeUpdate, db: Session = Depends(get_db)):
    row = db.get(CustomChoreType, key)
    if row is None:
        raise HTTPException(404, f"'{key}' is not a custom chore type (built-in types can only have their "
                                  f"label/icon/order/enabled changed via PUT /api/chore-types/{{key}}/meta)")
    if body.label is not None:
        row.label = body.label
    if body.icon is not None:
        row.icon = body.icon
    if body.fields is not None:
        row.fields_json = [f.model_dump() for f in body.fields]
    if "interval_minutes" in body.model_fields_set:
        row.interval_minutes = body.interval_minutes
    if body.has_start_end is not None:
        row.has_start_end = body.has_start_end
    db.commit()
    return _get_chore_type(key, db).as_dict(row.interval_minutes)


def _switch(db: Session, start: list[str], pause: list[str], until: date | None) -> None:
    """Starts some kinds and pauses others, for good or until a day."""
    if set(start) & set(pause):
        raise HTTPException(400, "The same one can't be both started and paused")
    for key in [*start, *pause]:
        _get_chore_type(key, db)
    end = {}
    if until:
        tz = _profile_timezone(_get_profile_dict(db))
        today = _now().astimezone(tz).date()
        if not today < until <= today + timedelta(days=3 * 366):
            raise HTTPException(400, "Choose a day after today")
        end = {"at": datetime.combine(until, time(), tz).astimezone(timezone.utc).isoformat(), "date": until.isoformat()}
    metas = _all_chore_type_metas(db)
    child_id = current_child(db).id
    was_off = _disabled_keys(db, metas)
    last = max((m.sort_order for m in metas.values()), default=0)
    for key in [*start, *pause]:
        if is_shared(key) and key in metas:
            metas[key].enabled = key in start
        if (key in pause and end) or find_setting(db, pause_key(child_id, key)):
            _set_setting(db, pause_key(child_id, key), end if key in pause else {})
    off = disabled_types(db, child_id) - set(start) | set(pause)
    set_disabled_types(db, child_id, {k for k in off if not is_shared(k)})
    for key in start:
        if key not in was_off:
            continue
        before = _resumed_at(db, key)
        _set_setting(db, child_key(db, "resumed", key), {"at": _now().isoformat()})
        new = before is None and _get_chore_type(key, db).optional
        if new and key in metas and not db.execute(select(Event.id).where(Event.chore_type == key).limit(1)).first():
            last += 1
            metas[key].sort_order = last  # a new one: after the others


@router.get("/chore-types/presets")
def list_presets(db: Session = Depends(get_db)):
    """Sets of kinds for a stage of life: what each would start and pause now."""
    off = _disabled_keys(db, _all_chore_type_metas(db))
    types = _effective_chore_types(db, enabled_only=False)
    months = _months_old(db)
    return [relevance.preset_out(p, types, off, months) for p in relevance.PRESETS]


@router.post("/chore-types/switch")
def switch_chore_types(body: SwitchRequest, db: Session = Depends(get_db)):
    """Several at once: `{start: [...], pause: [...], until?}`."""
    _switch(db, body.start, body.pause, body.until)
    if body.preset:
        _stage_seen(db, body.preset)
    db.commit()
    return {"ok": True}


@router.put("/chore-types/{key}/meta")
def update_chore_type_meta(key: str, body: ChoreTypeMetaUpdate, db: Session = Depends(get_db)):
    _get_chore_type(key, db)  # 404s if the key doesn't exist at all
    m = db.get(ChoreTypeMeta, key)
    if m is None:
        m = ChoreTypeMeta(key=key, sort_order=0)
        db.add(m)
        db.flush()
    if body.enabled is not None:
        _switch(db, [key] if body.enabled else [], [] if body.enabled else [key], body.until)
    if "label_override" in body.model_fields_set:
        m.label_override = body.label_override
    if "icon_override" in body.model_fields_set:
        m.icon_override = body.icon_override
    db.commit()
    return {"ok": True}


@router.post("/chore-types/reorder")
def reorder_chore_types(body: ReorderRequest, db: Session = Depends(get_db)):
    metas = _all_chore_type_metas(db)
    for i, key in enumerate(body.keys):
        m = metas.get(key)
        if m is None:
            m = ChoreTypeMeta(key=key, sort_order=i, enabled=True)
            db.add(m)
        else:
            m.sort_order = i
    db.commit()
    return {"ok": True}


@router.delete("/chore-types/{key}")
def delete_custom_chore_type(key: str, db: Session = Depends(get_db)):
    row = db.get(CustomChoreType, key)
    if row is None:
        raise HTTPException(400, "Only custom chore types can be deleted (built-in types can be disabled instead)")
    deleted_events = db.execute(select(Event).where(Event.chore_type == key)).scalars().all()
    for e in deleted_events:
        db.delete(e)
    db.delete(row)
    meta = db.get(ChoreTypeMeta, key)
    if meta:
        db.delete(meta)
    for qa in db.execute(select(QuickActionDef).where(QuickActionDef.chore_type_key == key)).scalars().all():
        db.delete(qa)
    # its schedule and reminder settings, for every child
    for s in db.execute(select(Setting).where(Setting.key.endswith(f":{key}", autoescape=True))).scalars().all():
        db.delete(s)
    products.replace_contained(db, key, None)
    db.commit()
    return {"ok": True, "deleted_events": len(deleted_events)}


@router.put("/chore-types/{key}/settings")
def update_settings(key: str, body: SettingsUpdate, db: Session = Depends(get_db)):
    ct = _get_chore_type(key, db)
    # partial update: only fields the client actually sent are touched, so
    # e.g. toggling reminder_enabled never resets the interval
    fields_set = body.model_fields_set
    if "interval_minutes" in fields_set:
        if body.interval_minutes != _interval_minutes(db, ct):
            # a new interval should take effect right away, not be shadowed
            # by an older one-off next-due override
            override = find_setting(db, child_key(db, "next_due_override", ct.key))
            if override is not None:
                db.delete(override)
        _set_setting(db, child_key(db, "interval", ct.key), {"interval_minutes": body.interval_minutes})
        current = find_setting(db, child_key(db, "schedule", ct.key))
        if current and current.value and current.value.get("mode") == "interval" and body.interval_minutes:
            _set_setting(db, child_key(db, "schedule", ct.key), {"mode": "interval", "interval_minutes": body.interval_minutes})
    if ct.session_window_configurable and "session_window_minutes" in fields_set:
        _set_setting(
            db, child_key(db, "session_window", ct.key), {"session_window_minutes": body.session_window_minutes}
        )
    if body.reminder_enabled is not None:
        _update_reminder_setting(db, ct.key, enabled=body.reminder_enabled)
    if "push_lead_minutes" in fields_set:
        _update_reminder_setting(db, ct.key, lead_minutes=body.push_lead_minutes or 0)
    db.commit()
    schedule = _schedule_for(db, ct)
    d = ct.as_dict(_schedule_interval(schedule), _session_window_minutes(db, ct))
    d["schedule"] = schedule
    d["reminder_enabled"] = _reminder_enabled(db, ct.key)
    d["push_lead_minutes"] = _push_lead_minutes(db, ct.key)
    return d


@router.put("/chore-types/{key}/schedule")
def update_schedule(key: str, body: ScheduleUpdate, db: Session = Depends(get_db)):
    """Set how this chore type is scheduled: no reminder, every N minutes,
    aimed times of the day (optionally every N days), or once per calendar day."""
    ct = _get_chore_type(key, db)
    schedule = sched.normalize(body.model_dump())
    if body.mode != schedule["mode"] and body.mode != "off":
        raise HTTPException(400, "Incomplete schedule: an interval needs minutes, aimed times need at least one time")
    _set_setting(db, child_key(db, "schedule", ct.key), schedule)
    # keep the older per-type interval setting in step for anything still reading it
    if schedule["mode"] == "interval":
        _set_setting(db, child_key(db, "interval", ct.key), {"interval_minutes": schedule["interval_minutes"]})
    # a new schedule takes effect right away, not shadowed by an older one-off override
    override = find_setting(db, child_key(db, "next_due_override", ct.key))
    if override is not None:
        db.delete(override)
    db.commit()
    return {"schedule": schedule}


@router.put("/chore-types/{key}/next-due", response_model=StatusOut)
def update_next_due(key: str, body: NextDueUpdate, db: Session = Depends(get_db)):
    """Override when the next reminder fires, for this cycle only (`due_at`
    null clears the override). Reverts to the normal interval once the next
    event is logged."""
    ct = _get_chore_type(key, db)
    tz = _profile_timezone(_get_profile_dict(db))
    existing = find_setting(db, child_key(db, "next_due_override", ct.key))
    if body.due_at is None:
        if existing is not None:
            db.delete(existing)
    else:
        last = _last_event(db, ct.key)
        _set_setting(
            db,
            child_key(db, "next_due_override", ct.key),
            {
                "due_at": as_utc(body.due_at).isoformat(),
                "event_id": last.id if last else None,
                "set_at": _now().isoformat(),
            },
        )
    db.commit()
    return _status_for(ct, db, tz)


def _with_zone(value: datetime, tz: ZoneInfo) -> datetime:
    """A time without an offset means the household's clock, not UTC."""
    return (value if value.tzinfo else value.replace(tzinfo=tz)).astimezone(timezone.utc)


def _localize_data(ct, data: dict, tz: ZoneInfo) -> dict:
    """The same for the times inside an event, which are kept as text."""

    def fixed(raw):
        if not isinstance(raw, str) or not raw:
            return raw
        try:
            value = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            raise HTTPException(400, f"Not a date and time: {raw[:40]}")
        return raw if value.tzinfo else _with_zone(value, tz).isoformat()

    out = dict(data)
    for f in ct.fields:
        if f.type == "datetime" and f.name in out:
            out[f.name] = fixed(out[f.name])
        elif f.type == "entries" and isinstance(out.get(f.name), list):
            out[f.name] = [
                {**e, "timestamp": fixed(e.get("timestamp"))} if isinstance(e, dict) else e for e in out[f.name]
            ]
    return out


def _check_times(ct, data: dict, timestamp: datetime) -> None:
    # an event in the future would be "the last one" until then and hold back every reminder
    if timestamp > _now() + timedelta(minutes=5):
        raise HTTPException(400, "The time is in the future")
    if ct.has_start_end and data.get("ended_at"):
        if datetime.fromisoformat(data["ended_at"].replace("Z", "+00:00")) < timestamp - timedelta(minutes=1):
            raise HTTPException(400, "The end is before the start")


def _event_child(db: Session, ct, wanted: int | None) -> int | None:
    if not ct.per_child:
        return None
    return get_child(db, wanted).id if wanted is not None else current_child(db).id


def _sent_before(db: Session, client_uid: str) -> Event | None:
    """A phone with a bad connection can't tell whether an entry arrived, so
    it sends it again. The id it gave the entry makes that harmless."""
    return db.execute(select(Event).where(Event.client_uid == client_uid)).scalars().first()


@router.post("/events", response_model=EventOut)
def create_event(body: EventCreate, db: Session = Depends(get_db)):
    ct = _get_chore_type(merged_kinds(db).get(body.chore_type, body.chore_type), db)
    if body.client_uid and (known := _sent_before(db, body.client_uid)):
        return _event_out(_get_chore_type(known.chore_type, db), known, db)
    tz = _profile_timezone(_get_profile_dict(db))
    timestamp = _with_zone(body.timestamp, tz) if body.timestamp else _now()
    data = products.filled_in(ct, {k: v for k, v in body.data.items() if k not in ("from_event", "from")}, _now() - timestamp < timedelta(hours=12))
    data = ct.compute_derived(_localize_data(ct, data, tz), timestamp)
    timestamp = as_utc(ct.event_timestamp(data, timestamp))
    _check_times(ct, data, timestamp)
    event = Event(
        child_id=_event_child(db, ct, body.child_id),
        chore_type=ct.key,
        timestamp=timestamp,
        data=data,
        notes=body.notes,
        person_id=body.person_id,
        client_uid=body.client_uid,
    )
    db.add(event)
    try:
        db.flush()
        products.follow(db, event)
        db.commit()
    except IntegrityError:  # the same entry, sent twice at the same moment
        db.rollback()
        event = _sent_before(db, body.client_uid)
        if event is None:
            raise
    db.refresh(event)
    return _event_out(ct, event, db)


@router.get("/events", response_model=list[EventOut])
def list_events(
    chore_type: str | None = Query(None, description="one, or several separated by commas"),
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = Query(100, le=20000),
    person_id: int | None = Query(None, description="0: nobody"),
    q: str | None = Query(None, max_length=100, description="text in the notes"),
    before_id: int | None = Query(None, description="continue after this entry, the last one of the previous answer"),
    db: Session = Depends(get_db),
):
    stmt = select(Event).where(child_events(db)).order_by(Event.timestamp.desc(), Event.id.desc()).limit(limit)
    if chore_type:
        stmt = stmt.where(Event.chore_type.in_(chore_type.split(",")))
    if person_id is not None:
        stmt = stmt.where(Event.person_id == person_id if person_id else Event.person_id.is_(None))
    if q and q.strip():
        written = func.coalesce(Event.notes, "") + " " + func.coalesce(func.json_extract(Event.data, "$.notes"), "")
        stmt = stmt.where(func.lower_any(written).contains(q.strip().lower(), autoescape=True))
    if before_id is not None:
        last = db.get(Event, before_id)
        if last is None:
            raise HTTPException(404, "Event not found")
        stmt = stmt.where(
            or_(Event.timestamp < last.timestamp, and_(Event.timestamp == last.timestamp, Event.id < last.id))
        )
    if since:
        stmt = stmt.where(Event.timestamp >= since)
    if until:
        stmt = stmt.where(Event.timestamp <= until)
    events = db.execute(stmt).scalars().all()
    return [_event_out(_get_chore_type(e.chore_type, db), e, db) for e in events]


@router.get("/day-events")
def day_events(since: datetime, until: datetime, db: Session = Depends(get_db)):
    """Just enough of every entry to draw days as strips and add them up."""
    if until - since > timedelta(days=45):
        raise HTTPException(400, "At most 45 days at once")
    kept = {
        ct.key: {"ended_at", *(f.name for f in ct.fields if f.numeric_stat and f.stat_agg == "sum")}
        for ct in _effective_chore_types(db, enabled_only=False)
    }
    rows = db.execute(
        select(Event.id, Event.chore_type, Event.timestamp, Event.data)
        .where(child_events(db), Event.timestamp >= since, Event.timestamp <= until)
        .order_by(Event.timestamp, Event.id)
    )
    return [
        {
            "id": i,
            "chore_type": key,
            "timestamp": as_utc(ts).isoformat(),
            "data": {k: v for k, v in (data or {}).items() if k in kept.get(key, ()) and v is not None},
        }
        for i, key, ts, data in rows
    ]


@router.get("/events/{event_id}", response_model=EventOut)
def get_event(event_id: int, db: Session = Depends(get_db)):
    event = db.get(Event, event_id)
    if not event:
        raise HTTPException(404, "Event not found")
    return _event_out(_get_chore_type(event.chore_type, db), event, db)


def _not_from_another(event: Event) -> None:
    if event.data.get("from_event"):
        raise HTTPException(409, "This comes from another entry: change that one")


@router.put("/events/{event_id}", response_model=EventOut)
def update_event(event_id: int, body: EventUpdate, db: Session = Depends(get_db)):
    event = db.get(Event, event_id)
    if not event:
        raise HTTPException(404, "Event not found")
    _not_from_another(event)
    ct = _get_chore_type(event.chore_type, db)
    if body.timestamp is not None or body.data is not None:
        tz = _profile_timezone(_get_profile_dict(db))
        timestamp = _with_zone(body.timestamp, tz) if body.timestamp else as_utc(event.timestamp)
        # also when only the start moved: the duration follows from it
        data = ct.compute_derived(_localize_data(ct, event.data if body.data is None else body.data, tz), timestamp)
        timestamp = as_utc(ct.event_timestamp(data, timestamp))
        _check_times(ct, data, timestamp)
        event.data, event.timestamp = data, timestamp
    if body.notes is not None:
        event.notes = body.notes
    if "person_id" in body.model_fields_set:
        event.person_id = body.person_id
    if body.child_id is not None:  # logged for the wrong child
        event.child_id = _event_child(db, ct, body.child_id)
    products.follow(db, event)
    db.commit()
    db.refresh(event)
    return _event_out(ct, event, db)


@router.delete("/events/{event_id}")
def delete_event(event_id: int, db: Session = Depends(get_db)):
    event = db.get(Event, event_id)
    if not event:
        raise HTTPException(404, "Event not found")
    _not_from_another(event)
    for e in products.coming_from(db, event.id):
        db.delete(e)
    db.delete(event)
    db.commit()
    return {"ok": True}


def _agg_value(field, values: list[float]) -> float | None:
    """None means "no data" (as opposed to a real 0), so charts can leave a
    gap instead of drawing a misleading zero - important for stat_agg="last"
    fields like a weight reading, where 0 would be nonsensical."""
    if not values:
        return None
    if field.stat_agg == "avg":
        return sum(values) / len(values)
    if field.stat_agg == "last":
        return values[-1]
    return sum(values)


def _today_bounds(tz: ZoneInfo) -> tuple[datetime, datetime]:
    local_now = _now().astimezone(tz)
    local_midnight = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
    start = local_midnight.astimezone(timezone.utc)
    end = (local_midnight + timedelta(days=1)).astimezone(timezone.utc)
    return start, end


def _last_true(ct, db: Session) -> dict:
    if not ct.last_true_groups:
        return {}
    remaining = set(ct.last_true_groups)
    found: dict = {}
    stmt = (
        select(Event.timestamp, Event.data)
        .where(Event.chore_type == ct.key, child_events(db))
        .order_by(Event.timestamp.desc(), Event.id.desc())
        .limit(500)
    )
    for ts, data in db.execute(stmt):  # usually done after a few
        for group in list(remaining):
            if any(data.get(f) for f in ct.last_true_groups[group]):
                found[group] = ts
                remaining.discard(group)
        if not remaining:
            break
    return found


def _status_for(ct, db: Session, tz: ZoneInfo) -> StatusOut:
    last = _last_event(db, ct.key)
    schedule = _schedule_for(db, ct)
    interval = _schedule_interval(schedule)
    last_out = _event_out(ct, last, db) if last else None
    next_due, next_due_overridden = _compute_next_due(db, ct, last, tz)
    overdue = bool(next_due and next_due < _now())

    active_session_event_id = None
    window = _session_window_minutes(db, ct)
    if last_out and window:
        last_activity = ct.last_activity(last.data, last_out.timestamp)
        if _now() - last_activity <= timedelta(minutes=window):
            active_session_event_id = last.id

    open_event_id = None
    if last_out and ct.has_start_end and ct.is_open(last.data):
        open_event_id = last.id

    today_start, today_end = _today_bounds(tz)
    today_key = today_start.astimezone(tz).date().isoformat()
    # look back a few days too, so a chore type like sleep that started
    # yesterday (or earlier) but spans into today via split_across_days
    # still contributes its today-portion - everything else just gets
    # filtered back out below since it didn't start today and isn't split.
    lookback_start = today_start - timedelta(days=3)
    today_stmt = select(Event).where(
        Event.chore_type == ct.key, child_events(db), Event.timestamp >= lookback_start, Event.timestamp < today_end
    )
    candidate_events = db.execute(today_stmt).scalars().all()
    today: dict[str, float] = {}
    for f in ct.numeric_fields():
        values: list[float] = []
        for e in candidate_events:
            e_ts = as_utc(e.timestamp)
            split = ct.split_across_days(e.data, e_ts, tz)
            if split:
                contribution = split.get(today_key, {}).get(f.name)
                if contribution is not None:
                    values.append(contribution)
                continue
            if e_ts < today_start:
                continue  # didn't start today and isn't a split-eligible span
            val = e.data.get(f.name)
            if isinstance(val, (int, float)):
                values.append(val)
        agg = _agg_value(f, values)
        today[f.name] = round(agg, 1) if agg is not None else 0.0

    slots_today: list = []
    if schedule.get("mode") == "times" and schedule.get("every_days", 1) == 1:
        since = _now() - timedelta(days=2)
        stamps = db.execute(
            select(Event.timestamp).where(Event.chore_type == ct.key, child_events(db), Event.timestamp >= since)
        ).scalars().all()
        slots_today = sched.slots_today(schedule, [as_utc(x) for x in stamps], _now(), tz)

    usual_time = None
    done_today = False
    nudge = _nudge_cfg(db, ct.key)
    if _once_a_day(schedule):
        done_today = bool(last_out and last_out.timestamp.astimezone(tz).date() == _now().astimezone(tz).date())
        um = _usual_minute(db, ct, tz) if nudge["enabled"] else None
        if um is not None:
            usual_time = f"{um // 60:02d}:{um % 60:02d}"

    extra: dict = {}
    if ct.wants_status_extra:
        recent = db.execute(
            select(Event).where(Event.chore_type == ct.key, child_events(db)).order_by(Event.timestamp.desc(), Event.id.desc()).limit(8)
        ).scalars().all()
        extra = ct.status_extra(recent, _now())

    return StatusOut(
        chore_type=ct.key,
        label=ct.label,
        icon=ct.icon,
        last_event=last_out,
        next_due=next_due,
        next_due_overridden=next_due_overridden,
        reminder_enabled=_reminder_enabled(db, ct.key),
        interval_minutes=interval,
        overdue=overdue,
        active_session_event_id=active_session_event_id,
        open_event_id=open_event_id,
        today=today,
        last_true=_last_true(ct, db),
        schedule=schedule,
        slots_today=slots_today,
        extra=extra,
        usual_time=usual_time,
        usual_before=nudge["before_minutes"],
        usual_after=nudge["after_minutes"],
        done_today=done_today,
    )


@router.get("/status", response_model=list[StatusOut])
def status_all(db: Session = Depends(get_db)):
    tz = _profile_timezone(_get_profile_dict(db))
    return [_status_for(ct, db, tz) for ct in _effective_chore_types(db, enabled_only=True)]


# ---------- competition (per-person stats) ----------

COMPETITION_PERIODS = ("today", "7", "30", "all")
COMPETITION_HIDDEN_KEY = "competition_hidden"
COMPETITION_WEIGHTS_KEY = "competition_weights"


RECENT_DAYS = 31  # further back entries rarely change, so what they add up to is kept


def past_stamp(db: Session, until: datetime, *where) -> tuple:
    """Changes when any entry before `until` is added, edited or deleted."""
    return tuple(
        db.execute(
            select(func.count(Event.id), func.max(Event.updated_at), func.max(Event.id)).where(Event.timestamp < until, *where)
        ).one()
    )


def recent_start(tz: ZoneInfo) -> datetime:
    return _today_bounds(tz)[0] - timedelta(days=RECENT_DAYS)


_past_days: tuple = (None, None)  # the competition's days before that: (stamp, daily)


def _competition_weight_overrides(db: Session) -> dict[str, float]:
    setting = find_setting(db, COMPETITION_WEIGHTS_KEY)
    return dict(setting.value.get("weights", {})) if setting and setting.value else {}


def _derived_hit(d: dict, data: dict) -> bool:
    """Does this event count towards a derived board? Either any of the listed
    boolean fields is true, or any entry has one of the listed values."""
    if any(data.get(f) for f in d.get("any_of", [])):
        return True
    spec = d.get("entry_values")
    if spec:
        return any(
            isinstance(en, dict) and en.get(spec["key"]) in spec["values"] for en in data.get(spec["field"]) or []
        )
    return False


@router.put("/competition/weights")
def update_competition_weights(body: CompetitionWeightsUpdate, db: Session = Depends(get_db)):
    """Set the difficulty weight of boards for everyone: `{board_id: weight}`;
    a null weight resets that board to its built-in default."""
    weights = _competition_weight_overrides(db)
    for board, w in body.weights.items():
        if w is None:
            weights.pop(board, None)
        else:
            weights[board] = max(0.0, min(float(w), 20.0))
    _set_setting(db, COMPETITION_WEIGHTS_KEY, {"weights": weights})
    db.commit()
    return {"weights": weights}


def _competition_hidden(db: Session) -> list[str]:
    """Board ids the household has decided not to compete in. One list for
    everybody: what is worth competing over is a shared rule, so it must not
    differ from phone to phone."""
    setting = find_setting(db, COMPETITION_HIDDEN_KEY)
    return sorted(setting.value.get("boards", [])) if setting and setting.value else []


@router.put("/competition/hidden")
def update_competition_hidden(body: CompetitionHiddenUpdate, db: Session = Depends(get_db)):
    hidden = set(_competition_hidden(db))
    hidden.update(body.hide)
    hidden.difference_update(body.show)
    _set_setting(db, COMPETITION_HIDDEN_KEY, {"boards": sorted(hidden)})
    db.commit()
    return {"hidden": sorted(hidden)}


@router.get("/competition")
def competition(db: Session = Depends(get_db)):
    """Everything the Competition tab needs, for every period at once, so the
    UI can show today / last 7 days / last 30 days leaders side by side and
    switch periods without another round trip.

    A "board" is one ranking: either how many entries someone logged for a
    chore type (`<key>:count`) or the total of one of its summable numeric
    fields (`<key>:<field>`, e.g. `feeding:total_amount_ml`). `scores[period]
    [board_id][bucket]` is that total, where `bucket` is a person id or
    "unassigned". Periods: "today" (since local midnight), "7" and "30"
    (rolling days) and "all". Buckets with no score are omitted."""
    tz = _profile_timezone(_get_profile_dict(db))
    now = _now()
    since = {
        "today": _today_bounds(tz)[0],
        "7": now - timedelta(days=7),
        "30": now - timedelta(days=30),
        "all": None,
    }
    people = db.execute(select(Person).order_by(Person.sort_order, Person.id)).scalars().all()
    local = local_days(tz)
    iso: dict[date, str] = {}

    def day_of(ts: datetime) -> str:
        d = local(ts)
        return iso.get(d) or iso.setdefault(d, d.isoformat())

    chore_type_results = []
    weight_overrides = _competition_weight_overrides(db)
    # per local day: board -> bucket -> value. Points are earned per day (each
    # day is one round) and summed over the window, so a wider window can
    # only ever add points - see compStandings() in app.js.
    def by_day():
        return defaultdict(lambda: defaultdict(lambda: defaultdict(float)))

    daily: dict[str, dict[str, dict[str, float]]] = by_day()
    scores: dict[str, dict[str, dict[str, float]]] = {p: {} for p in COMPETITION_PERIODS}
    # across all children: a type counts as long as one of them uses it
    metas = _all_chore_type_metas(db)
    off_for_all = set.intersection(*(disabled_types(db, c.id) for c in all_children(db)))
    off_for_all |= _shared_off(db, metas)
    # what was done for a type that is paused by now still counts
    off_for_all -= (paused := off_for_all & set(db.execute(select(Event.chore_type).distinct()).scalars()))
    types = [ct for ct in _effective_chore_types(db, enabled_only=False) if ct.key not in off_for_all]
    cutoff = recent_start(tz)
    stamp = (past_stamp(db, cutoff), cutoff, str(tz), tuple(ct.key for ct in types))
    global _past_days
    known = _past_days[1] if _past_days[0] == stamp else None
    past = known if known is not None else by_day()
    for ct in types:
        events = db.execute(
            select(Event.timestamp, Event.person_id, Event.data).where(
                Event.chore_type == ct.key, *([Event.timestamp >= cutoff] if known is not None else [])
            )
        )

        # "last"-aggregated fields (e.g. weight_g, height_cm) are point-in-
        # time readings, not something to sum - summing several weight
        # readings across a period is meaningless. Competition is about
        # totals/counts, so only sum-aggregated numeric fields qualify.
        fields = [f for f in ct.numeric_fields() if f.stat_agg == "sum"]
        boards = [{"id": f"{ct.key}:count", "metric": "count", "label": "Events", "unit": "", "display": None}] + [
            {"id": f"{ct.key}:{f.name}", "metric": f.name, "label": f.label, "unit": f.unit or "", "display": f.display}
            for f in fields
        ] + [
            {"id": f"{ct.key}:{d['name']}", "metric": d["name"], "label": d["label"], "unit": "", "display": None}
            for d in ct.derived_counts
        ]
        for b in boards:
            default_w = float(ct.board_weights.get(b["metric"], 1))
            b["default_weight"] = default_w
            b["weight"] = float(weight_overrides.get(b["id"], default_w))
        for period in COMPETITION_PERIODS:
            for b in boards:
                scores[period][b["id"]] = defaultdict(float)

        derived = [(f"{ct.key}:{d['name']}", d) for d in ct.derived_counts]
        summed = [(f"{ct.key}:{f.name}", f.name) for f in fields]
        for ts, person_id, data in events:
            if data.get("from_event"):
                continue  # one thing done, counted once
            bucket = str(person_id) if person_id is not None else "unassigned"
            gained = [(f"{ct.key}:count", 1)] + [(board, 1) for board, d in derived if _derived_hit(d, data)]
            for board, name in summed:
                val = data.get(name)
                # bool is a subclass of int in Python, so True/False contribute 1/0
                if val and isinstance(val, (int, float)):
                    gained.append((board, val))
            day_scores = (past if ts < cutoff else daily)[day_of(ts)]
            for board, val in gained:
                day_scores[board][bucket] += val
            for period, lower in since.items():
                if lower is not None and ts >= lower:
                    for board, val in gained:
                        scores[period][board][bucket] += val

        chore_type_results.append({"key": ct.key, "label": ct.label, "icon": ct.icon, "boards": boards, "paused": ct.key in paused})
    _past_days = (stamp, past)
    daily.update(past)
    for boards_of_day in daily.values():
        for board, by in boards_of_day.items():
            for bucket, val in by.items():
                scores["all"][board][bucket] += val

    return JSONResponse({
        "people": [{"id": p.id, "name": p.name, "color": p.color} for p in people],
        "today": now.astimezone(tz).date().isoformat(),
        "periods": list(COMPETITION_PERIODS),
        # boards the household excluded from the competition (shared by all devices)
        "hidden": _competition_hidden(db),
        "chore_types": chore_type_results,
        "daily": {
            day: {board: {b: round(v, 1) for b, v in by.items() if v} for board, by in boards.items()}
            for day, boards in daily.items()
        },
        "scores": {
            period: {
                board: {bucket: round(v, 1) for bucket, v in by_bucket.items() if v}
                for board, by_bucket in boards.items()
            }
            for period, boards in scores.items()
        },
    })


@router.get("/status/{key}", response_model=StatusOut)
def status_one(key: str, db: Session = Depends(get_db)):
    ct = _get_chore_type(key, db)
    tz = _profile_timezone(_get_profile_dict(db))
    return _status_for(ct, db, tz)


STATS_LOOKBACK_DAYS = 30  # history always loaded, so a short view window still has data to forecast from
LAST_FIELD_LOOKBACK_DAYS = 120  # point-in-time readings (weight/height) are sparse - look further back
FORECAST_RECENT_DAYS = 7  # per-day metrics are forecast as the mean of this many recent full days


def _age_on(profile: dict, d: date) -> int | None:
    bd = profile.get("birth_date")
    return (d - date.fromisoformat(bd)).days if bd else None


def _linear_forecast(readings: list[tuple[date, float]], last_date: date) -> list[dict]:
    """Least-squares line through recent readings, continued to `last_date`.
    The fallback for point-in-time fields with no growth standard (or no
    birth date to look one up with)."""
    if len(readings) < 2:
        return []
    x0 = readings[0][0]
    xs = [(d - x0).days for d, _ in readings]
    ys = [v for _, v in readings]
    n = len(xs)
    mean_x, mean_y = sum(xs) / n, sum(ys) / n
    denom = sum((x - mean_x) ** 2 for x in xs)
    if denom == 0:
        return []
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / denom
    intercept = mean_y - slope * mean_x
    start = readings[-1][0]
    return [
        {"date": (start + timedelta(days=k)).isoformat(),
         "value": round(max(0.0, intercept + slope * ((start - x0).days + k)), 1)}
        for k in range((last_date - start).days + 1)
    ]


def _growth_forecast(
    ct_key: str, field, profile: dict, sex: str | None, reading: tuple[date, float], last_date: date
) -> list[dict] | None:
    """Where the baby will be if they keep tracking along the same WHO growth
    curve as at the last reading: same z-score if sex is known, otherwise the
    same relative position within the (both-sex) band. None if there's no
    standard for this field or no birth date."""
    growth = growth_field(ct_key, field.name)
    if not growth or not profile.get("birth_date"):
        return None
    metric, factor, decimals = growth
    r_date, r_val = reading
    age0 = _age_on(profile, r_date)
    if age0 is None or age0 < 0:
        return None
    kg = r_val / factor
    z = growth_z(metric, age0, sex, kg)
    band0 = growth_band(metric, age0, sex)
    if band0 is None:
        return None
    pos = (kg - band0[0]) / (band0[2] - band0[0]) if band0[2] > band0[0] else 0.5

    points = []
    for k in range((last_date - r_date).days + 1):
        d = r_date + timedelta(days=k)
        age = age0 + k
        if z is not None:
            v = growth_value_at_z(metric, age, sex, z)
        else:
            band = growth_band(metric, age, None)
            v = band[0] + pos * (band[2] - band[0]) if band else None
        if v is None:
            break  # ran past the end of the WHO tables (5 years)
        points.append({"date": d.isoformat(), "value": round(v * factor, decimals)})
    return points


GROWTH_FIELDS = (("weight", "weight_g"), ("height", "height_cm"), ("head", "head_cm"))


def _growth_percentiles(db: Session, profile: dict, sex: str, tz: ZoneInfo, since_date: date) -> dict:
    """WHO percentile of every weight, height and head reading (one per day, the
    last of the day) from `since_date` on, keyed by field - so each of
    their pages can draw them on one chart."""
    out: dict[str, list[dict]] = {}
    for key, field in GROWTH_FIELDS:
        growth = growth_field(key, field)
        if not growth:
            continue
        metric, factor, _ = growth
        by_day: dict[date, float] = {}
        stmt = select(Event).where(Event.chore_type == key, child_events(db)).order_by(Event.timestamp.asc())
        for e in db.execute(stmt).scalars():
            v = e.data.get(field)
            if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
                by_day[as_utc(e.timestamp).astimezone(tz).date()] = v
        points = []
        for d, v in sorted(by_day.items()):
            if d < since_date:
                continue
            age = _age_on(profile, d)
            if age is None or age < 0:
                continue
            z = growth_z(metric, age, sex, v / factor)
            if z is None:
                continue
            points.append({"date": d.isoformat(), "value": v, "percentile": round(z_to_percentile(z), 1)})
        if points:
            out[field] = points
    return out


@router.get("/stats/{key}")
def stats_page(
    key: str,
    days: int = Query(90, le=3650),
    all_time: bool = False,
    forecast_days: int = Query(0, ge=0, le=730),
    db: Session = Depends(get_db),
):
    """Per-day aggregation for charts, zero-filled for every calendar day.
    Each day carries the healthy range for the baby's age at that date
    (`<field>_ref_min/_ref_max[/_ref_mid]`), including days in the future when
    `forecast_days` > 0 (those have `future: true` and no values). Today is
    flagged `partial: true` - it isn't finished, so it shouldn't be judged.
    With a forecast horizon, `forecast[<field>]` is a projection of each metric.
    For a paused type the days lead up to its last entry (`paused_since`)
    instead of today: nothing was recorded since on purpose."""
    until = None
    if key in _disabled_keys(db, _all_chore_type_metas(db)):
        until = db.execute(select(func.max(Event.timestamp)).where(Event.chore_type == key, child_events(db))).scalar()
    return stats(key, days, all_time, 0 if until else forecast_days, db, as_utc(until))


def stats(key: str, days: int, all_time: bool, forecast_days: int, db: Session, until: datetime | None = None) -> dict:
    """`until`: the last entry of a type that is paused."""
    ct = _get_chore_type(key, db)
    profile = _get_profile_dict(db)
    tz = _profile_timezone(profile)
    sex = profile.get("sex")
    now = _now()
    today = now.astimezone(tz).date()

    if all_time:
        first_stmt = (
            select(Event).where(Event.chore_type == ct.key, child_events(db)).order_by(Event.timestamp.asc()).limit(1)
        )
        first = db.execute(first_stmt).scalars().first()
        since = as_utc(first.timestamp) if first else now
    else:
        since = (until or now) - timedelta(days=days)

    numeric_fields_defs = ct.numeric_fields()
    has_last_field = any(f.stat_agg == "last" for f in numeric_fields_defs)
    lookback = LAST_FIELD_LOOKBACK_DAYS if has_last_field else STATS_LOOKBACK_DAYS
    history_start = min(since, now - timedelta(days=lookback))

    stmt = (
        select(Event)
        .where(Event.chore_type == ct.key, child_events(db), Event.timestamp >= history_start)
        .order_by(Event.timestamp.asc())
    )
    events = db.execute(stmt).scalars().all()
    for e in events:
        e.timestamp = as_utc(e.timestamp)
    in_range = [e for e in events if e.timestamp >= since]

    numeric_fields = [f.name for f in numeric_fields_defs]
    daily_counts: dict[str, int] = defaultdict(int)
    daily_values: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    intervals_minutes: list[float] = []

    for e in events:
        # events belong to the day they *started* - except chore types with
        # a real duration that can cross midnight (sleep), whose split
        # values across the days it actually spans (see split_across_days).
        day = e.timestamp.astimezone(tz).date().isoformat()
        daily_counts[day] += 1

        split = ct.split_across_days(e.data, e.timestamp, tz)
        claimed_fields: set[str] = set()
        if split:
            for split_day, fields in split.items():
                for fname, contribution in fields.items():
                    daily_values[split_day][fname].append(contribution)
                    claimed_fields.add(fname)

        for f in numeric_fields_defs:
            if f.name in claimed_fields:
                continue
            val = e.data.get(f.name)
            if isinstance(val, (int, float)):
                daily_values[day][f.name].append(val)

    for prev, cur in zip(in_range, in_range[1:]):
        intervals_minutes.append((cur.timestamp - prev.timestamp).total_seconds() / 60)

    # zero-fill every calendar day in the window (not just days with events)
    # so charts have a true continuous date axis, then run on into the future
    # if a forecast was asked for
    hist_start_date = history_start.astimezone(tz).date()
    since_date = since.astimezone(tz).date()
    # nothing to show before the baby was born, or before this chore was first
    # logged - a long period would otherwise open with months of blank axis
    floor = profile.get("birth_date")
    if floor:
        since_date = max(since_date, date.fromisoformat(floor))
    first_ts = db.execute(select(func.min(Event.timestamp)).where(Event.chore_type == ct.key, child_events(db))).scalar()
    if first_ts is not None:
        since_date = max(since_date, as_utc(first_ts).astimezone(tz).date())
    last_date = until.astimezone(tz).date() if until else today + timedelta(days=forecast_days)
    since_date = min(since_date, today, last_date)
    references: dict[str, dict] = {}

    def add_ref(entry: dict, name: str, age: int | None) -> None:
        ref = reference_range(ct.key, name, age, sex)
        if not ref:
            return
        entry[f"{name}_ref_min"] = ref["min"]
        entry[f"{name}_ref_max"] = ref["max"]
        if "mid" in ref:
            entry[f"{name}_ref_mid"] = ref["mid"]
        references.setdefault(
            name, {"source_label": ref.get("source_label"), "source_url": ref.get("source_url")}
        )

    entries = []
    for i in range((last_date - hist_start_date).days + 1):
        d = hist_start_date + timedelta(days=i)
        ds = d.isoformat()
        age = _age_on(profile, d)
        is_future = d > today
        entry: dict = {"date": ds, "count": None if is_future else daily_counts[ds]}
        if age is not None:
            entry["age_days"] = age
        if is_future:
            entry["future"] = True
        elif d == today:
            entry["partial"] = True
        for f in numeric_fields_defs:
            if is_future:
                entry[f.name] = None
            else:
                agg = _agg_value(f, daily_values[ds][f.name])
                entry[f.name] = round(agg, 1) if agg is not None else None
            add_ref(entry, f.name, age)
        add_ref(entry, "count", age)
        entries.append(entry)

    forecast: dict[str, list[dict]] = {}
    if forecast_days > 0 and events:
        first_event_date = events[0].timestamp.astimezone(tz).date().isoformat()
        complete = [e for e in entries if not e.get("future") and not e.get("partial")]
        recent = [e for e in complete[-FORECAST_RECENT_DAYS:] if e["date"] >= first_event_date]
        ahead = [e["date"] for e in entries if e.get("future")]

        def flat(name: str, values: list[float]) -> None:
            # "if things carry on as lately": the recent mean, from today on
            if len(values) >= 2:
                mean = round(sum(values) / len(values), 1)
                forecast[name] = [{"date": today.isoformat(), "value": mean}] + [
                    {"date": ds, "value": mean} for ds in ahead
                ]

        flat("count", [e["count"] for e in recent])
        for f in numeric_fields_defs:
            if f.stat_agg == "last":
                readings = [
                    (date.fromisoformat(e["date"]), e[f.name])
                    for e in complete
                    if e[f.name] is not None
                ]
                if not readings:
                    continue
                points = _growth_forecast(ct.key, f, profile, sex, readings[-1], last_date)
                if points is None:
                    cutoff = today - timedelta(days=30)
                    points = _linear_forecast([r for r in readings if r[0] >= cutoff], last_date)
                if points:
                    forecast[f.name] = [p for p in points if p["date"] >= since_date.isoformat()]
            else:
                flat(f.name, [e[f.name] for e in recent if e[f.name] is not None])

    # latest point-in-time reading with its WHO percentile (needs sex + birth date)
    latest: dict[str, dict] = {}
    for f in numeric_fields_defs:
        if f.stat_agg != "last":
            continue
        reading = next(
            ((e["date"], e[f.name]) for e in reversed(entries) if not e.get("future") and e[f.name] is not None),
            None,
        )
        if not reading:
            continue
        info = {"date": reading[0], "value": reading[1]}
        growth = growth_field(ct.key, f.name)
        age = _age_on(profile, date.fromisoformat(reading[0]))
        if growth and age is not None:
            metric, factor, _ = growth
            z = growth_z(metric, age, sex, reading[1] / factor)
            if z is not None:
                info["z"] = round(z, 2)
                info["percentile"] = round(z_to_percentile(z), 1)
        latest[f.name] = info

    day_dicts = [e for e in entries if e["date"] >= since_date.isoformat()]

    growth_percentiles: dict[str, list[dict]] = {}
    if ct.key in dict(GROWTH_FIELDS) and sex in ("boy", "girl"):
        growth_percentiles = _growth_percentiles(db, profile, sex, tz, since_date)

    extra = ct.stats_extra(in_range, tz, profile)
    for rate in extra.get("growth_rate", []):
        age = _age_days(profile, datetime.fromisoformat(rate["timestamp"]).astimezone(tz))
        ref = reference_range(ct.key, "gain_g_per_day", age, sex)
        if ref:
            rate["ref_min"] = ref["min"]
            rate["ref_max"] = ref["max"]
            rate["ref_source_label"] = ref.get("source_label")
            rate["ref_source_url"] = ref.get("source_url")

    avg_interval = sum(intervals_minutes) / len(intervals_minutes) if intervals_minutes else None
    return {
        "chore_type": ct.key,
        "days": day_dicts,
        "numeric_fields": numeric_fields,
        "total_events": len(in_range),
        "avg_interval_minutes": round(avg_interval, 1) if avg_interval else None,
        "today": today.isoformat(),
        "paused_since": last_date.isoformat() if until else None,
        "age_days": _age_on(profile, today),
        "sex": sex,
        # whether *any* healthy-range guidance exists for this chore type, so
        # the UI can ask for a birth date when it's the only thing missing
        "has_guidance": any(reference_range(ct.key, n, 30, sex) for n in ["count", *numeric_fields]),
        "forecast_days": forecast_days,
        "growth_percentiles": growth_percentiles,
        "forecast": forecast,
        "references": references,
        "latest": latest,
        **extra,
    }
