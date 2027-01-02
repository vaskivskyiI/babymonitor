"""
Web Push reminders.

Two halves:
  * a small API (`/api/push/...`) for devices to register their push
    subscription, choose which chore types they want notifications for, and
    see what the server has done on their behalf;
  * a background loop (`reminder_loop`) that sends a notification when a
    child's medicine dose, vaccination or appointment (app/health.py) or a chore
    type's reminder comes due - the same due time the dashboard shows,
    incl. a reminder switched off or a one-off override - optionally a few
    minutes early (the chore's "push lead time"). It also sends a memory of this
    day in earlier years, first holidays and traditions a week ahead, the
    summaries of a week, a month and, on the birthday, a year of life
    (app/looking_back.py) and, where asked for, when the next feed or sleep is
    to be expected (app/habits.py).

Delivery is meant to survive a sleeping phone:
  * messages go out with `Urgency: high` (Android wakes the device for them
    even in Doze) and a TTL that lasts until the reminder stops being useful,
    so a push service holds one for a phone that is briefly unreachable;
  * a send that fails (push service down, timeout) is retried every minute;
  * the service worker acknowledges every push it receives; if none arrives
    shortly after a send, it is sent once more (replacing, never stacking);
  * the outcome of every send is kept in a small in-memory log the Settings
    page shows, so "it didn't come" can be diagnosed instead of guessed at.

VAPID keys are generated on first start and kept in the database (settings
table), so they survive restarts/redeploys with the rest of the data and
need no configuration. Browsers only allow push on HTTPS (or localhost).
"""
import asyncio
import base64
import json
import logging
import os
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from datetime import time as clock
from typing import Callable

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import APIRouter, Depends, HTTPException, Request
from py_vapid import Vapid
from pywebpush import WebPushException, webpush
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api import (
    _effective_chore_types,
    _get_profile_dict,
    _last_event,
    _next_due_info,
    _profile_timezone,
    _push_lead_minutes,
    _reminder_enabled,
    _schedule_for,
    _set_setting,
    _usual_minute,
)
from app.auth import current
from app.children import _photo_uid, all_children, as_child, current_child
from app.db import SessionLocal, get_db
from app import habits, looking_back
from app.health import due_reminders
from app.models import Account, AuthToken, PushSubscription, Setting, as_utc
from app.schemas import PushAck, PushEndpoint, PushPreferences, PushResubscribe, PushSubscribe, PushTest

log = logging.getLogger("babymonitor.push")
# uvicorn only configures its own loggers; without this the INFO lines below
# (every send, retry and receipt) would never reach `podman logs`
_app_log = logging.getLogger("babymonitor")
if not _app_log.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(levelname)s:     [push] %(message)s"))
    _app_log.addHandler(_handler)
_app_log.setLevel(logging.INFO)

router = APIRouter(prefix="/api/push")

VAPID_KEY = "vapid"
# Push services (esp. Apple's) want a contact URI in the VAPID claims.
VAPID_SUBJECT = os.environ.get("VAPID_SUBJECT", "mailto:babymonitor@example.com")

CHECK_EVERY_SECONDS = 30
# Only notify for a due time that passed recently. This covers a restart or a
# slow tick, but stops a long-overdue chore (say a monthly weigh-in) from
# firing the moment reminders are first turned on or the server comes back
# after days offline - the dashboard already shows those as overdue.
MAX_LATE = timedelta(minutes=30)
# Only devices that asked for it get these. What a device switched off is in its
# `muted_types`; what is off until asked for is in there as "on:<name>".
OPT_IN = "on:"
LIKELY_LEAD = timedelta(minutes=15)
LIKELY_HOURS = (clock(7), clock(22))  # a habit is no reason to wake the parents
ANY_TIME_MINUTE = 10 * 60  # once-a-day items without a usual time yet: 10:00
RETRY_AFTER_SECONDS = 60  # a send the push service rejected/timed out on is tried again
MAX_ATTEMPTS = 6
RESEND_AFTER_SECONDS = 240  # no receipt from the device this long after a send -> one more
MAX_UNACKED_SENDS = 2  # the original plus one resend
MIN_TTL_SECONDS = 120
MAX_TTL_SECONDS = 3600

_vapid: Vapid | None = None
_public_key: str | None = None

# in-memory diagnostics (lost on restart, which is fine - they are for "what
# just happened?", not for history)
_recent: deque = deque(maxlen=40)
_loop_state = {"last_run": None, "last_error": None}
_log_lock = threading.Lock()


def _record(kind: str, key: str | None = None, sid: int | None = None, detail: str = "") -> None:
    with _log_lock:
        _recent.appendleft(
            {"t": datetime.now(timezone.utc).isoformat(), "kind": kind, "key": key, "sid": sid, "detail": detail}
        )
    log.info("%s key=%s device=%s %s", kind, key, sid, detail)


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def ensure_vapid_keys() -> None:
    global _vapid, _public_key
    db = SessionLocal()
    try:
        setting = db.get(Setting, VAPID_KEY)
        if setting and setting.value.get("private_pem"):
            pem = setting.value["private_pem"]
            private_key = serialization.load_pem_private_key(pem.encode(), password=None)
        else:
            private_key = ec.generate_private_key(ec.SECP256R1())
            pem = private_key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            ).decode()
            _set_setting(db, VAPID_KEY, {"private_pem": pem})
            db.commit()
        _public_key = _b64url(
            private_key.public_key().public_bytes(
                serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
            )
        )
        _vapid = Vapid.from_pem(pem.encode())
    finally:
        db.close()


# ---------- message text ----------
#
# The UI's translations live in app.js, which the service worker can't use,
# so the server composes the notification text itself, in the language the
# device registered with. Built-in type labels only - custom types show
# whatever the user named them, same as in the UI.

_TITLE_UK = {
    "Diaper Change": "Зміна підгузка",
    "Feeding": "Годування",
    "Bath": "Купання",
    "Water": "Вода",
    "Height": "Зріст",
    "Head circumference": "Обвід голови",
    "Probiotic": "Пробіотик",
    "Pumping": "Зціджування",
    "Sleep": "Сон",
    "Weight": "Вага",
}


def _fmt_ago(minutes: float, lang: str) -> str:
    minutes = round(minutes)
    h, m = divmod(minutes, 60)
    if lang == "uk":
        return f"{h}г {m}хв" if h and m else (f"{h}г" if h else f"{m}хв")
    return f"{h}h {m}m" if h and m else (f"{h}h" if h else f"{m}m")


def _message(
    lang: str, label: str, icon: str, last_ts: datetime | None, now: datetime, due: datetime | None = None
) -> tuple[str, str]:
    shown = _TITLE_UK.get(label, label) if lang == "uk" else label
    title = f"{icon} {shown}"
    minutes_left = round((due - now).total_seconds() / 60) if due is not None else 0
    if minutes_left >= 1:
        body = f"Через {minutes_left} хв" if lang == "uk" else f"Due in {minutes_left} min"
    else:
        body = "Час настав" if lang == "uk" else "Due now"
    if last_ts is not None:
        ago = _fmt_ago((now - last_ts).total_seconds() / 60, lang)
        body += f" · востаннє {ago} тому" if lang == "uk" else f" · last {ago} ago"
    return title, body


# ---------- sending ----------


def _send(sub: PushSubscription, payload: dict, ttl: int = MAX_TTL_SECONDS) -> tuple[str, str]:
    """Returns (outcome, detail): outcome is "ok", "gone" (the push service
    says this subscription is dead - the user revoked permission or
    uninstalled) or "error"."""
    try:
        webpush(
            subscription_info={"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}},
            data=json.dumps(payload),
            vapid_private_key=_vapid,
            vapid_claims={"sub": VAPID_SUBJECT},
            ttl=ttl,
            # "high" is what lets a message through while the phone dozes
            headers={"Urgency": "high"},
            timeout=10,
        )
        return "ok", ""
    except WebPushException as e:
        status = e.response.status_code if e.response is not None else None
        if status in (404, 410):
            return "gone", f"HTTP {status}"
        log.warning("push failed (%s): %s", status, e)
        return "error", f"HTTP {status}" if status else str(e)[:120]
    except Exception as e:
        log.exception("push failed")
        return "error", str(e)[:120]


def notify_at_for(due: datetime, lead_minutes: int, armed_at: datetime | None) -> datetime:
    """When to push for a reminder due at `due`: `lead_minutes` early, but
    never earlier than halfway between when the due time was set and the due
    time itself - so a 10-minute lead on a reminder that was only just set for
    5 minutes from now doesn't fire the instant it's created."""
    at = due - timedelta(minutes=lead_minutes or 0)
    if armed_at is not None and armed_at < due:
        at = max(at, armed_at + (due - armed_at) / 2)
    return at


@dataclass
class Reminder:
    """Something to announce, whatever it is about. `id` names it across
    children ("2:feeding"); `mute` is what a device switches off in Settings."""

    id: str
    mute: str
    due: datetime
    notify_at: datetime
    text: Callable[[str, datetime], tuple[str, str]]  # (language, now) -> title, body
    url: str = "/"
    max_late: timedelta = MAX_LATE
    image: str | None = None
    photo: str | None = None  # of the child it is about; the device may show it as the icon
    quiet: bool = False  # nice to know: doesn't have to stay on the screen

    @property
    def nid(self) -> str:
        return f"{self.id}|{self.due.isoformat()}"


def _for_child(title: str, child, several: bool) -> str:
    return f"{title} · {child.name}" if several and child.name else title


def _chore_reminder_id(ct, child) -> str:
    return f"{child.id}:{ct.key}" if ct.per_child else ct.key


def _chore_reminder(db: Session, ct, child, several: bool, tz, now: datetime) -> Reminder | None:
    last = _last_event(db, ct.key)
    info = _next_due_info(db, ct, last, tz)
    due = info["due"]
    if due is None:
        return None
    if _schedule_for(db, ct).get("mode") == "calendar_day" and not info["overridden"]:
        # due "some time today", on every day it's missing: say so around the
        # time it is usually done instead of at midnight
        minute = _usual_minute(db, ct, tz)
        day = max(due, now).astimezone(tz).date()
        due = datetime.combine(day, clock(*divmod(ANY_TIME_MINUTE if minute is None else minute, 60)), tzinfo=tz)
        due = due.astimezone(timezone.utc)

    def text(lang: str, now: datetime) -> tuple[str, str]:
        title, body = _message(lang, ct.label, ct.icon, as_utc(last.timestamp) if last else None, now, due)
        return _for_child(title, child, several and ct.per_child), body

    return Reminder(
        id=_chore_reminder_id(ct, child),
        mute=ct.key,
        due=due,
        notify_at=notify_at_for(due, _push_lead_minutes(db, ct.key), info["armed_at"]),
        text=text,
        url=f"/?child={child.id}",
    )


def _health_reminder(item: dict, child, several: bool) -> Reminder:
    r, due = item["record"], item["due"]
    name, dose_no = r.name, r.data.get("dose_no")
    extra = r.data.get("dose") if r.kind == "medicine" else r.data.get("place")

    def text(lang: str, now: datetime) -> tuple[str, str]:
        uk = lang == "uk"
        if r.kind == "medicine":
            title, body = f"💊 {name}", "Можна дати наступну дозу" if uk else "The next dose can be given"
            ago = _fmt_ago((now - item["last"]).total_seconds() / 60, lang)
            tail = f"востаннє {ago} тому" if uk else f"last {ago} ago"
        elif r.kind == "appointment":
            title = f"🩺 {name}"
            body = ("Сьогодні" if uk else "Today") if item.get("soon") else ("Завтра" if uk else "Tomorrow")
            if r.data.get("time"):
                body += f" {'о' if uk else 'at'} {r.data['time']}"
            n = len([q for q in (r.data.get("questions") or "").splitlines() if q.strip()])
            tail = (f"питань до лікаря: {n}" if uk else f"{n} question{'s' if n != 1 else ''} to ask") if n else None
        else:
            title, body = f"💉 {name}", "Щеплення завтра" if uk else "Vaccination tomorrow"
            tail = (f"доза {dose_no}" if uk else f"dose {dose_no}") if dose_no else None
        return _for_child(title, child, several), " · ".join(x for x in (body, extra, tail) if x)

    return Reminder(
        id=f"{child.id}:health_{r.id}{'_soon' if item.get('soon') else ''}",
        mute=f"health_{r.kind}",
        due=due,
        notify_at=due,
        text=text,
        url=f"/?child={child.id}#health",
        # an evening's notice is still useful a few hours late
        max_late=timedelta(hours=1 if item.get("soon") else 4) if r.kind in ("vaccine", "appointment") else MAX_LATE,
    )


def _looking_back_reminder(x: dict, child, several: bool) -> Reminder:
    def text(lang: str, now: datetime) -> tuple[str, str]:
        title, body = x["text"](lang)
        return _for_child(title, child, several and not x.get("family")), body

    due = x["at"].astimezone(timezone.utc)
    return Reminder(
        id=f"{'family' if x.get('family') else child.id}:{x['kind']}", mute=x["kind"], due=due, notify_at=due, text=text,
        url=f"/?child={child.id}{x['page']}", max_late=x["late"], image=x.get("image"), quiet=True,
    )


def _likely_reminders(db: Session, child, several: bool, tz, now: datetime, wanted: set[str]) -> list[Reminder]:
    """Shortly before the next feed or sleep is to be expected by habit."""
    types = {ct.key: ct for ct in _effective_chore_types(db, enabled_only=True) if f"{OPT_IN}likely_{ct.key}" in wanted}
    if not types:
        return []
    out = []
    events = habits._recent(db, tz, now)
    if habits.asleep(events, now):
        return []
    usual = habits.usual_times(events, tz, now.astimezone(tz).date())
    for key, at in habits.likely_next(events, usual, tz, now).items():
        if key not in types or not LIKELY_HOURS[0] <= at.time() <= LIKELY_HOURS[1]:
            continue
        ct = types[key]

        def text(lang: str, now: datetime, ct=ct, at=at) -> tuple[str, str]:
            title, _ = _message(lang, ct.label, ct.icon, None, now)
            when = f"{at:%H:%M}"
            return _for_child(title, child, several), f"Зазвичай близько {when}" if lang == "uk" else f"Usually about {when}"

        due = at.astimezone(timezone.utc)
        out.append(Reminder(
            id=f"{child.id}:likely_{key}", mute=f"{OPT_IN}likely_{key}", due=due, notify_at=due - LIKELY_LEAD,
            text=text, url=f"/?child={child.id}", max_late=timedelta(0), quiet=True,
        ))
    return out


def _photo_url(db: Session, child) -> str | None:
    uid = _photo_uid(db, child.id)
    return f"/api/children/{child.id}/photo?v={uid}" if uid else None


def _all_reminders(db: Session, now: datetime) -> list[Reminder]:
    out: dict[str, Reminder] = {}  # by id: what the household shares comes up for every child
    children = all_children(db)
    wanted = {x for muted in db.execute(select(PushSubscription.muted_types)).scalars() for x in muted or []}
    for child in children:
        with as_child(child.id):
            tz = _profile_timezone(_get_profile_dict(db))
            for ct in _effective_chore_types(db, enabled_only=True):
                if _chore_reminder_id(ct, child) not in out:
                    r = _chore_reminder(db, ct, child, len(children) > 1, tz, now)
                    if r:
                        out[r.id] = r
            for item in due_reminders(db, tz):
                r = _health_reminder(item, child, len(children) > 1)
                out[r.id] = r
            for x in looking_back.notices(db, child, now.astimezone(tz)):
                r = _looking_back_reminder(x, child, len(children) > 1)
                out.setdefault(r.id, r)
            for r in _likely_reminders(db, child, len(children) > 1, tz, now, wanted):
                out[r.id] = r
            photo = _photo_url(db, child)
            for r in out.values():
                if r.id.startswith(f"{child.id}:"):
                    r.photo = photo
    return list(out.values())


def check_reminders(now: datetime | None = None) -> None:
    """One pass over everything that reminds: push what has come due, retry
    failed sends, and re-send once if the device never confirmed."""
    db = SessionLocal()
    try:
        now = now or datetime.now(timezone.utc)
        for reminder in _all_reminders(db, now):
            if reminder.notify_at <= now <= reminder.due + reminder.max_late:
                _deliver(db, reminder, now)
    finally:
        db.close()


def _deliver(db: Session, reminder: Reminder, now: datetime) -> None:
    due = reminder.due.isoformat()
    now_ts = now.timestamp()
    marker_key = f"push_notified:{reminder.id}"
    marker = db.get(Setting, marker_key)
    state = marker.value if marker and marker.value.get("due_at") == due else None
    sent: dict = dict(state["sent"]) if state else {}
    if state is None:
        _set_setting(db, marker_key, {"due_at": due, "sent": sent})
        db.commit()
    ttl = int(min(MAX_TTL_SECONDS, max(MIN_TTL_SECONDS, (reminder.due + reminder.max_late - now).total_seconds())))
    for sub in db.execute(select(PushSubscription)).scalars().all():
        if (reminder.mute in (sub.muted_types or [])) != reminder.mute.startswith(OPT_IN):
            continue
        ack = db.get(Setting, f"push_ack:{sub.id}:{reminder.id}")
        if ack and ack.value.get("nid") == reminder.nid:
            continue  # the device confirmed it has this one
        st = sent.get(str(sub.id))
        if st is None:
            kind = "sent"
        elif not st["ok"]:
            if st["n"] >= MAX_ATTEMPTS or now_ts - st["last"] < RETRY_AFTER_SECONDS:
                continue
            kind = "retry"
        else:
            if st["n"] >= MAX_UNACKED_SENDS or now_ts - st["last"] < RESEND_AFTER_SECONDS:
                continue
            kind = "resend"

        title, body = reminder.text(sub.lang, now)
        payload = {
            "title": title,
            "body": body,
            "tag": reminder.id,
            "url": reminder.url,
            "nid": reminder.nid,
            "sid": sub.id,
            # a re-send must not buzz again if the first one turns up
            # late - with the same tag it replaces it quietly - while a
            # first send should always alert, even over an old one
            "renotify": kind != "resend",
            "quiet": reminder.quiet,
        }
        if reminder.image:
            payload["image"] = reminder.image
        if reminder.photo:
            payload["photo"] = reminder.photo
        outcome, detail = _send(sub, payload, ttl)
        if outcome == "gone":
            _record("gone", reminder.mute, sub.id, "push service dropped this device - removed")
            db.delete(sub)
            db.commit()
            continue
        sent = {**sent, str(sub.id): {"n": (st["n"] if st else 0) + 1, "last": now_ts, "ok": outcome == "ok"}}
        _set_setting(db, marker_key, {"due_at": due, "sent": sent})
        db.commit()
        _record(kind if outcome == "ok" else "error", reminder.mute, sub.id, detail or f"due {due}")


def tell_admins(tag: str, text: Callable[[str], tuple[str, str]], url: str) -> None:
    """Something about the server itself, once, to the devices of admins."""
    with SessionLocal() as db:
        subs = db.execute(
            select(PushSubscription)
            .join(AuthToken, AuthToken.id == PushSubscription.token_id)
            .join(Account, Account.id == AuthToken.account_id)
            .where(Account.role == "admin")
        ).scalars().all()
        for sub in subs:
            title, body = text(sub.lang)
            outcome, detail = _send(sub, {"title": title, "body": body, "tag": tag, "url": url})
            _record("sent" if outcome == "ok" else "error", tag, sub.id, detail)


async def reminder_loop() -> None:
    while True:
        try:
            await asyncio.to_thread(check_reminders)
            _loop_state["last_error"] = None
        except Exception as e:
            log.exception("reminder check failed")
            _loop_state["last_error"] = f"{type(e).__name__}: {e}"[:200]
        _loop_state["last_run"] = time.time()
        await asyncio.sleep(CHECK_EVERY_SECONDS)


# ---------- API ----------


def _prefs(sub: PushSubscription) -> dict:
    return {"subscribed": True, "muted_types": list(sub.muted_types or []), "id": sub.id}


def _get_sub(db: Session, endpoint: str) -> PushSubscription | None:
    return db.execute(select(PushSubscription).where(PushSubscription.endpoint == endpoint)).scalars().first()


@router.get("/config")
def push_config():
    return {"public_key": _public_key}


@router.post("/subscribe")
def subscribe(body: PushSubscribe, request: Request, db: Session = Depends(get_db)):
    sub = _get_sub(db, body.endpoint)
    if sub is None:
        sub = PushSubscription(endpoint=body.endpoint, muted_types=[])
        db.add(sub)
    # a re-subscribe (keys rotated, permission re-granted) keeps the device's
    # category choices
    sub.p256dh = body.keys.p256dh
    sub.auth = body.keys.auth
    if body.lang:
        sub.lang = body.lang
    sub.token_id = current(request).token_id
    db.commit()
    return _prefs(sub)


@router.post("/resubscribe")
def resubscribe(body: PushResubscribe, request: Request, db: Session = Depends(get_db)):
    """The browser rotated this device's subscription (the service worker's
    `pushsubscriptionchange`): carry the device's choices over to the new one
    instead of silently going quiet."""
    sub = _get_sub(db, body.old_endpoint) if body.old_endpoint else None
    if sub is None:
        sub = _get_sub(db, body.endpoint)
    if sub is None:
        sub = PushSubscription(endpoint=body.endpoint, muted_types=[])
        db.add(sub)
    sub.endpoint = body.endpoint
    sub.p256dh = body.keys.p256dh
    sub.auth = body.keys.auth
    sub.token_id = current(request).token_id
    db.commit()
    _record("resubscribed", None, sub.id, "browser rotated the push subscription")
    return _prefs(sub)


@router.post("/state")
def state(body: PushEndpoint, request: Request, db: Session = Depends(get_db)):
    sub = _get_sub(db, body.endpoint)
    token_id = current(request).token_id
    if sub is not None and sub.token_id != token_id:  # signed in again, or from before logins
        sub.token_id = token_id
        db.commit()
    return _prefs(sub) if sub else {"subscribed": False, "muted_types": []}


@router.put("/preferences")
def update_preferences(body: PushPreferences, db: Session = Depends(get_db)):
    sub = _get_sub(db, body.endpoint)
    if sub is None:
        raise HTTPException(404, "This device is not subscribed")
    if body.muted_types is not None:
        sub.muted_types = sorted(set(body.muted_types))
    if body.lang:
        sub.lang = body.lang
    db.commit()
    return _prefs(sub)


@router.post("/unsubscribe")
def unsubscribe(body: PushEndpoint, db: Session = Depends(get_db)):
    sub = _get_sub(db, body.endpoint)
    if sub is not None:
        db.delete(sub)
        db.commit()
    return {"ok": True}


@router.post("/ack")
def ack(body: PushAck, db: Session = Depends(get_db)):
    """The service worker calls this the moment a push reaches the device -
    it proves delivery (and stops the automatic re-send)."""
    key = body.nid.split("|", 1)[0]
    if db.get(PushSubscription, body.sid) is None:
        return {"ok": False}
    _set_setting(db, f"push_ack:{body.sid}:{key}", {"nid": body.nid, "at": datetime.now(timezone.utc).isoformat()})
    db.commit()
    _record("received", key.split(":", 1)[-1], body.sid)
    return {"ok": True}


def _deferred_test(sub_id: int) -> None:
    db = SessionLocal()
    try:
        sub = db.get(PushSubscription, sub_id)
        if sub is None:
            return
        outcome, detail = _send(sub, _test_payload(db, sub))
        _record("test" if outcome == "ok" else "error", "test", sub.id, detail or "delayed test")
        if outcome == "gone":
            db.delete(sub)
            db.commit()
    finally:
        db.close()


def _test_payload(db: Session, sub: PushSubscription) -> dict:
    photo = next(filter(None, (_photo_url(db, c) for c in all_children(db))), None)
    title = "👶 MyChild"
    body = "Сповіщення працюють" if sub.lang == "uk" else "Notifications are working"
    return {"title": title, "body": body, "tag": "test", "url": "/", "nid": f"test|{time.time():.0f}", "sid": sub.id, "renotify": True, "photo": photo}


@router.post("/test")
def send_test(body: PushTest, db: Session = Depends(get_db)):
    sub = _get_sub(db, body.endpoint)
    if sub is None:
        raise HTTPException(404, "This device is not subscribed")
    if body.delay_seconds > 0:
        timer = threading.Timer(body.delay_seconds, _deferred_test, args=(sub.id,))
        timer.daemon = True
        timer.start()
        _record("test-scheduled", "test", sub.id, f"in {body.delay_seconds}s")
        return {"ok": True, "scheduled_in": body.delay_seconds}
    outcome, detail = _send(sub, _test_payload(db, sub))
    if outcome == "gone":
        db.delete(sub)
        db.commit()
        raise HTTPException(410, "The push service dropped this subscription - enable notifications again")
    if outcome != "ok":
        _record("error", "test", sub.id, detail)
        raise HTTPException(502, f"The push service rejected the message ({detail}) - check the server log")
    _record("test", "test", sub.id, "sent")
    return {"ok": True}


@router.get("/status")
def push_status(db: Session = Depends(get_db)):
    """Everything needed to see why a reminder did or didn't arrive: whether
    the background checker is alive, what is scheduled and when, and the most
    recent sends/receipts."""
    now = datetime.now(timezone.utc)
    child = current_child(db)
    tz = _profile_timezone(_get_profile_dict(db))
    schedule = []
    for ct in _effective_chore_types(db, enabled_only=True):
        reminder = _chore_reminder(db, ct, child, False, tz, now)
        due = reminder.due if reminder else None
        enabled = _reminder_enabled(db, ct.key)
        entry = {
            "key": ct.key,
            "reminder_enabled": enabled,
            "lead_minutes": _push_lead_minutes(db, ct.key),
            "next_due": due.isoformat() if due else None,
            "notify_at": None,
            "state": "off" if not enabled else ("none" if due is None else "scheduled"),
            "sent_at": None,
            "received": False,
        }
        if reminder is not None:
            entry["notify_at"] = reminder.notify_at.isoformat()
            marker = db.get(Setting, f"push_notified:{reminder.id}")
            if marker and marker.value.get("due_at") == due.isoformat():
                sent = marker.value.get("sent") or {}
                if sent:
                    entry["state"] = "sent"
                    entry["sent_at"] = datetime.fromtimestamp(max(s["last"] for s in sent.values()), timezone.utc).isoformat()
                    entry["received"] = any(
                        (a := db.get(Setting, f"push_ack:{sid}:{reminder.id}")) and a.value.get("nid") == reminder.nid
                        for sid in sent
                    )
            if entry["state"] == "scheduled" and now - due > MAX_LATE:
                entry["state"] = "missed"  # already overdue by the time nothing was sent - skipped on purpose
        schedule.append(entry)

    last_run = _loop_state["last_run"]
    with _log_lock:
        recent = list(_recent)
    return {
        "loop": {
            "running": last_run is not None and time.time() - last_run < CHECK_EVERY_SECONDS * 4,
            "seconds_since_check": None if last_run is None else round(time.time() - last_run),
            "last_error": _loop_state["last_error"],
            "check_every_seconds": CHECK_EVERY_SECONDS,
        },
        "devices": db.query(PushSubscription).count(),
        "schedule": schedule,
        "recent": recent,
    }
