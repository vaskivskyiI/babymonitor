"""Fill an empty folder with years of made-up entries, to try the app out or to
see how it behaves when there is a lot in it:

    python scripts/demo_data.py demo --days 1100
    DB_PATH=demo/babymonitor.db uvicorn app.main:app

Then sign in as `demo` / `demo-pass-1`. Refuses a folder that has a database.
"""
import argparse
import io
import os
import random
import sys
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

QUOTES = ["The moon is following us home", "I am not tired, my eyes are", "Is tomorrow still today?"]
TITLES = ["At the lake", "Grandma's garden", "First snow", "Painting the kitchen floor", "A very long walk", "Market day", "Fort of pillows"]
PALETTE = [(214, 140, 102), (122, 158, 126), (106, 137, 167), (226, 190, 120), (170, 120, 140), (90, 120, 110)]


def picture(rng) -> tuple[bytes, bytes, int, int]:
    from PIL import Image, ImageDraw

    w, h = rng.choice([(1200, 800), (800, 1200), (1000, 1000)])
    img = Image.new("RGB", (w, h), rng.choice(PALETTE))
    draw = ImageDraw.Draw(img)
    for _ in range(5):
        x, y, r = rng.randrange(w), rng.randrange(h), rng.randrange(80, 380)
        draw.ellipse((x - r, y - r, x + r, y + r), fill=rng.choice(PALETTE))
    out = []
    for size in (1200, 480):
        small, buf = img.copy(), io.BytesIO()
        small.thumbnail((size, size))
        small.save(buf, "JPEG", quality=70)
        out.append(buf.getvalue())
    return out[0], out[1], w, h


def main() -> None:
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("folder", type=Path)
    args.add_argument("--days", type=int, default=1100)
    args.add_argument("--photos", type=int, default=1500, help="moments with pictures")
    opts = args.parse_args()
    opts.folder.mkdir(parents=True, exist_ok=True)
    db_path = opts.folder / "babymonitor.db"
    if db_path.exists():
        sys.exit(f"{db_path} exists already - choose an empty folder")
    os.environ["DB_PATH"] = str(db_path)

    from app.auth import hash_password
    from app.chore_types.base import REGISTRY, load_builtin_types
    from app.db import MEDIA_DIR, SessionLocal, init_db
    from app.models import Account, Child, Event, HealthRecord, Media, Moment, Person, Setting, new_uid

    load_builtin_types()
    init_db()
    rng = random.Random(7)
    db = SessionLocal()
    now = datetime.now(timezone.utc).replace(microsecond=0)
    birth = (now - timedelta(days=opts.days)).date()

    people = [Person(name="Alex", color="#4f5f9e", sort_order=0), Person(name="Sam", color="#b8863b", sort_order=1)]
    db.add_all(people)
    child = db.query(Child).first()
    child.name, child.birth_date, child.birth_weight_g, child.sex, child.country = "Mia", birth, 3350, "girl", "SI"
    db.merge(Setting(key="profile", value={"timezone": "Europe/Ljubljana"}))
    db.flush()
    db.add(Account(username="demo", password_hash=hash_password("demo-pass-1"), role="admin", person_id=people[0].id))

    events = []

    foods = ["carrots", "apple", "pumpkin", "banana", "yogurt", "potato", "spinach", "pasta", "chicken", "egg", "rice", "peas", "salmon",
             "bread", "cheese", "pear", "tomato", "lentils", "blueberries", "cucumber", "broccoli"]

    def log(key, at, data, notes=None):
        if at > now:
            return
        ct = REGISTRY[key]
        data = ct.compute_derived(data, at)
        events.append({
            "child_id": child.id if ct.per_child else None, "chore_type": key, "timestamp": at, "created_at": at,
            "updated_at": at, "data": data, "notes": notes, "person_id": rng.choice(people).id,
        })

    for n in range(opts.days + 1):
        day = datetime.combine(birth + timedelta(days=n), time(0), tzinfo=timezone.utc)
        at = lambda hour: day + timedelta(minutes=round(hour * 60 + rng.uniform(-25, 25)) + 30)  # noqa: E731
        for i in range(8 if n < 200 else 5):
            when = at(i * (24 / (8 if n < 200 else 5)))
            method = rng.choice(["breast_left", "breast_right", "formula", "pumped"])
            log("feeding", when, {"entries": [{"timestamp": when.isoformat(), "method": method, "amount_ml": rng.randrange(60, 220, 10)}]})
            if n > 170 and i:  # first foods, then meals
                food = ", ".join(rng.sample(foods[: 3 + (n - 170) // 12], 2))
                course = {"timestamp": when.isoformat(), "method": "puree" if n < 270 else rng.choice(["meal", "meal", "snack"]), "food": food,
                          "eaten": "none" if "spinach" in food else rng.choice(["little", "half", "most", "all"])}
                if rng.random() < min(0.9, (n - 170) / 200):
                    log("feeding", when + timedelta(hours=1.5), {"entries": [course]})
            log("diaper", when + timedelta(minutes=35), {"pee": rng.random() < 0.9, "poop": rng.random() < 0.35},
                "a bit red, used cream" if rng.random() < 0.02 else None)
        for start, length in ((9, 1.3), (13, 1.8), (16.5, 0.8), (20.5, 9.2)):
            begin = at(start)
            end = begin + timedelta(hours=length * rng.uniform(0.7, 1.15))
            if end < now:
                log("sleep", begin, {"ended_at": end.isoformat()})
        for hour in (8, 11, 15, 18):
            log("water", at(hour), {"amount_ml": rng.choice([30, 50, 100])})
        if n < 300:
            for hour in (7, 12, 17, 22):
                when = at(hour)
                log("pumping", when, {"entries": [{"timestamp": when.isoformat(), "side": "both", "amount_ml": rng.randrange(60, 180, 10), "duration_min": 15}]})
        log("probiotic", at(9), {})
        if n % 2 == 0:
            log("bath", at(19), {"soap": n % 4 == 0})
        if n % 7 == 0:
            months = n / 30.44
            log("weight", at(10), {"weight_g": round(3350 + 9200 * (1 - 2.718 ** (-months / 11)))})
            log("height", at(10), {"height_cm": round(50 + 46 * (1 - 2.718 ** (-months / 16)), 1)})
    for i in range(0, len(events), 5000):
        db.execute(Event.__table__.insert(), events[i:i + 5000])

    os.makedirs(MEDIA_DIR, exist_ok=True)
    pictures = [picture(rng) for _ in range(24)]
    for i in range(opts.photos + 300):
        with_photo = i < opts.photos
        kind = rng.choice(["memory", "memory", "trip", "creation", "celebration"]) if with_photo else "quote"
        m = Moment(
            child_id=child.id, kind=kind, title=rng.choice(TITLES) if with_photo else None,
            story=rng.choice(QUOTES) if not with_photo or rng.random() < 0.4 else None,
            date=birth + timedelta(days=rng.randrange(opts.days + 1)), time=f"{rng.randrange(8, 20):02d}:15",
            favorite=rng.random() < 0.1, person_id=rng.choice(people).id,
        )
        db.add(m)
        db.flush()
        for j in range(rng.choice([1, 1, 2, 4]) if with_photo else 0):
            view, thumb, w, h = rng.choice(pictures)
            uid = new_uid()
            base = Path(MEDIA_DIR) / uid
            base.with_suffix(".jpg").write_bytes(view)
            Path(f"{base}.view.jpg").write_bytes(view)
            Path(f"{base}.thumb.jpg").write_bytes(thumb)
            db.add(Media(uid=uid, moment_id=m.id, kind="image", mime="image/jpeg", ext="jpg", filename=f"IMG_{i}_{j}.jpg",
                         size=len(view), width=w, height=h, has_thumb=True, has_view=True, sort_order=j, detached_at=None))
    for key, months in (("first_walk_outside", 1), ("walks_help", 10), ("walks", 13)):
        from app.milestones import BY_KEY

        if key in BY_KEY and months * 30 < opts.days:
            db.add(Moment(child_id=child.id, kind="milestone", catalog_key=key, category=BY_KEY[key]["category"],
                          date=birth + timedelta(days=months * 30), person_id=people[0].id))
    med = HealthRecord(child_id=child.id, kind="medicine", name="Paracetamol syrup", data={"dose": "5 ml", "every_hours": 6, "max_24h": 4})
    db.add(med)
    db.commit()
    print(f"{len(events)} entries, {opts.photos + 300} moments in {opts.folder}")


if __name__ == "__main__":
    main()
