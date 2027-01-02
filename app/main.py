import asyncio
import logging

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.api import router as api_router
from app.auth import AuthMiddleware
from app.auth import router as auth_router
from app.backup import router as backup_router
from app.chore_types.base import REGISTRY, load_builtin_types
from app.db import SessionLocal, init_db
from app.immich import router as immich_router
from app.media import router as media_router
from app.models import ChoreTypeMeta, QuickActionDef
from app.moments import purge_expired
from app.moments import router as moments_router
from app.calendar_feed import router as calendar_router
from app.children import ChildMiddleware
from app.children import router as children_router
from app.habits import router as habits_router
from app.foods import router as foods_router
from app.meal_plan import router as meal_plan_router
from app.health import router as health_router
from app.merge_kinds import router as merge_kinds_router
from app.products_api import router as products_router
from app.looking_back import router as looking_back_router
from app.ebook import router as ebook_router
from app.share import router as share_router
from app import nightly
from app.restore import clean_up
from app.restore import router as restore_router
from app.totals import router as totals_router
from app.traditions import router as traditions_router
from app.push import ensure_vapid_keys, reminder_loop
from app.push import router as push_router
from app.web import CompressMiddleware, asset_version

load_builtin_types()

app = FastAPI(title="MyChild")
app.add_middleware(CompressMiddleware)
app.add_middleware(ChildMiddleware)
app.add_middleware(AuthMiddleware)  # added last = runs first
app.include_router(auth_router)
app.include_router(children_router)
app.include_router(api_router)
app.include_router(push_router)
app.include_router(moments_router)
app.include_router(media_router)
app.include_router(immich_router)
app.include_router(calendar_router)
app.include_router(health_router)
app.include_router(habits_router)
app.include_router(foods_router)
app.include_router(meal_plan_router)
app.include_router(merge_kinds_router)
app.include_router(products_router)
app.include_router(looking_back_router)
app.include_router(ebook_router)
app.include_router(share_router)
app.include_router(traditions_router)
app.include_router(backup_router)
app.include_router(restore_router)
app.include_router(totals_router)
app.include_router(nightly.router)
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

# Part of the address of every script and style: browsers keep them for good
# and still pick up a new version at once.
ASSET_VERSION = asset_version()


def _seed_chore_type_order() -> None:
    """Give every builtin chore type a stable sort_order on first run, so
    later custom chore types (which pick sort_order = max + 1) append
    after them instead of jumping to the front."""
    db = SessionLocal()
    try:
        existing = {m.key for m in db.query(ChoreTypeMeta).all()}
        next_order = db.query(ChoreTypeMeta).count()
        for key in REGISTRY:
            if key not in existing:
                db.add(ChoreTypeMeta(key=key, sort_order=next_order, enabled=True))
                next_order += 1
        db.commit()
    finally:
        db.close()


def _seed_feeding_quick_actions() -> None:
    """One-tap "Breast" / "Formula" / "Pumped" buttons on the feeding card -
    each just appends a new checkpoint entry stamped with that method (mode
    "log": no target field/value, unlike the increment/absolute quick
    actions a user can configure themselves). Seeded once; if the user later
    deletes or edits them, an empty table for feeding means "no quick
    actions", not "reseed" - only seed when there are truly none yet."""
    if "feeding" not in REGISTRY:
        return
    db = SessionLocal()
    try:
        has_any = db.query(QuickActionDef).filter(QuickActionDef.chore_type_key == "feeding").count()
        if has_any:
            return
        defaults = [
            ("🤱 Breast", "breast"),
            ("🍼 Formula", "formula"),
            ("🍶 Pumped", "pumped"),
        ]
        for i, (label, method) in enumerate(defaults):
            db.add(
                QuickActionDef(
                    chore_type_key="feeding",
                    label=label,
                    mode="log",
                    entries_field="entries",
                    match_field="method",
                    match_value=method,
                    target_field="",
                    value=0.0,
                    sort_order=i,
                )
            )
        db.commit()
    finally:
        db.close()


def _purge() -> None:
    db = SessionLocal()
    try:
        purge_expired(db)
    finally:
        db.close()
    clean_up()


async def _purge_loop() -> None:
    while True:
        try:
            await asyncio.to_thread(_purge)
        except Exception:
            logging.getLogger("babymonitor").exception("cleanup of old deleted items failed")
        await asyncio.sleep(24 * 3600)


def prepare_database() -> None:
    """At the start, and after another database took this one's place."""
    init_db()
    _seed_chore_type_order()
    _seed_feeding_quick_actions()
    ensure_vapid_keys()


@app.on_event("startup")
async def on_startup():
    prepare_database()
    # keep a reference so the loop isn't garbage-collected
    app.state.reminder_task = asyncio.create_task(reminder_loop())
    app.state.purge_task = asyncio.create_task(_purge_loop())
    app.state.nightly_task = asyncio.create_task(nightly.loop())


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(
        request, "index.html", {"asset_version": ASSET_VERSION}, headers={"Cache-Control": "no-cache"}
    )


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/sw.js")
def service_worker():
    # served from the root (not /static/) so its default scope covers the
    # whole app, including "/" - required for install prompts to fire
    with open("app/static/sw.js", encoding="utf-8") as f:
        script = f.read().replace("{{ asset_version }}", ASSET_VERSION)
    return Response(script, media_type="application/javascript", headers={"Cache-Control": "no-cache"})
