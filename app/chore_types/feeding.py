from datetime import datetime, timezone

from app.chore_types.base import ChoreType, FieldDef, FieldOption, register


def _parse_ts(value) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


# every checkpoint method that counts as breast milk toward
# total_breast_amount_ml - direct nursing (any side) or a bottle of milk
# pumped in advance, as opposed to "formula"
BREAST_METHODS = {"breast", "breast_left", "breast_right", "pumped"}
NURSING = ["breast", "breast_left", "breast_right"]
BOTTLES = ["pumped", "formula", "milk"]
MILK = NURSING + BOTTLES
MEALS = ["puree", "meal"]
FOOD = [*MEALS, "snack"]

FOOD_NAMES = {"puree": "🥣 Purée", "meal": "🍽️ Meal", "snack": "🍎 Snack"}
EATEN = {"none": "didn't want it", "taste": "just tasted", "little": "a little", "half": "about half", "most": "most of it", "all": "all of it"}


def split_foods(text) -> list[str]:
    """"pasta, carrots" -> the two of them"""
    return [f for f in (x.strip() for x in str(text or "").replace(";", ",").split(",")) if f]


# the one-tap buttons: method, label, the ages (months) it is usual at, and
# the ages at which it is offered although it was never used
BUTTONS = [
    ("breast", "🤱 Breast", (0, 24), None),
    ("formula", "🍼 Formula", (0, 12), None),
    ("pumped", "🍶 Pumped", (0, 12), None),
    ("milk", "🥛 Milk", (12, 48), (12, 14)),
    ("puree", "🥣 Purée", (5.5, 12), (5.5, 9)),
    ("meal", "🍽️ Meal", (8, None), (8, 14)),
    ("snack", "🍎 Snack", (10, None), (10, 14)),
]


@register
class FeedingChoreType(ChoreType):
    key = "feeding"
    label = "Feeding"
    icon = "🍼"
    group = "food"
    about = "Milk, first foods and family meals"
    ages = (0, 36)
    idle_days = 14
    adaptive_actions = True
    default_interval_minutes = 180
    board_weights = {
        "count": 2,
        "total_amount_ml": 1,
        "total_breast_amount_ml": 2,
        "total_formula_amount_ml": 1,
        "breastfeeds": 3,
        "meals": 2,
    }
    # feedings that included actual nursing (not just a bottle of pumped milk)
    derived_counts = [
        {
            "name": "breastfeeds",
            "label": "Breastfeedings",
            "entry_values": {"field": "entries", "key": "method", "values": NURSING},
        },
    ]

    # A feeding is a session: you can keep adding timestamped checkpoints
    # (weight / amount / type) to the same feeding as it happens, e.g.
    # while switching breasts, rather than filling in one static form.
    session_window_configurable = True
    default_session_window_minutes = 45

    fields = [
        FieldDef(
            name="entries",
            label="Checkpoints",
            type="entries",
            help="Add one per switch, top-up or course. Only what fits the chosen type is asked. For direct "
            "nursing, weigh before and after (dressed weight is fine - only the "
            "difference is used) and the amount is calculated automatically, with "
            "the next sub-step's 'before' pre-filled from this one's 'after'. For "
            "a bottle, just type the Amount; for food, write what it was and how much was eaten.",
            entry_fields=[
                FieldDef(
                    name="method",
                    label="Type",
                    type="select",
                    required=True,
                    default="breast",
                    options=[
                        FieldOption(value="breast", label="Breast", group="Milk"),
                        FieldOption(value="breast_left", label="Breast (left)", group="Milk"),
                        FieldOption(value="breast_right", label="Breast (right)", group="Milk"),
                        FieldOption(value="pumped", label="Pumped milk (bottle)", group="Milk"),
                        FieldOption(value="formula", label="Formula", group="Milk"),
                        FieldOption(value="milk", label="Milk (cow's or other)", group="Milk"),
                        FieldOption(value="puree", label="Purée or porridge", group="Food"),
                        FieldOption(value="meal", label="Meal", group="Food"),
                        FieldOption(value="snack", label="Snack", group="Food"),
                    ],
                ),
                FieldDef(
                    name="weight_before_g",
                    label="Weight before",
                    type="number",
                    unit="g",
                    carry_from="weight_after_g",
                    step=5,
                    show_for=NURSING,
                ),
                FieldDef(name="weight_after_g", label="Weight after", type="number", unit="g", step=5, show_for=NURSING),
                FieldDef(
                    name="amount_ml",
                    label="Amount",
                    type="number",
                    unit="ml",
                    step=5,
                    show_for=MILK,
                    help="For formula or pumped milk - skip weighing and enter it directly. "
                    "Also works as a manual fallback for direct nursing if you'd rather not weigh.",
                ),
                FieldDef(name="food", label="What was eaten", type="text", show_for=FOOD),
                FieldDef(
                    name="eaten",
                    label="How much",
                    type="select",
                    options=[FieldOption(value="", label="–"), *(FieldOption(value=v, label=l) for v, l in EATEN.items())],
                    show_for=FOOD,
                ),
                FieldDef(name="amount_g", label="Weighed", type="number", unit="g", step=10, show_for=FOOD),
                FieldDef(name="note", label="Note", type="text"),
            ],
        ),
        FieldDef(
            name="total_breast_amount_ml",
            label="Total breast milk",
            type="number",
            unit="ml",
            numeric_stat=True,
            computed=True,
        ),
        FieldDef(
            name="total_formula_amount_ml",
            label="Total formula",
            type="number",
            unit="ml",
            numeric_stat=True,
            computed=True,
        ),
        FieldDef(
            name="total_amount_ml",
            label="Total milk",
            type="number",
            unit="ml",
            numeric_stat=True,
            computed=True,
        ),
        FieldDef(name="meals", label="Meals", type="number", numeric_stat=True, computed=True),
        FieldDef(name="snacks", label="Snacks", type="number", numeric_stat=True, computed=True),
        FieldDef(name="total_food_g", label="Food weighed", type="number", unit="g", numeric_stat=True, computed=True),
        FieldDef(name="notes", label="Notes", type="textarea"),
    ]

    def quick_actions(self) -> list[dict]:
        return [
            {
                "key": f"method:{method}", "label": label, "mode": "log", "entries_field": "entries",
                "match_field": "method", "match_value": method, "ages": ages, "introduce": introduce,
                "covers": NURSING if method == "breast" else [method],
            }
            for method, label, ages, introduce in BUTTONS
        ]

    def compute_derived(self, data: dict, timestamp: datetime) -> dict:
        entries = [e for e in (data.get("entries") or []) if e]
        entries.sort(key=lambda e: _parse_ts(e.get("timestamp")) or datetime.min.replace(tzinfo=timezone.utc))
        data["entries"] = entries

        # Each sub-step contributes its own amount independently - a
        # weight-before/after difference if both are present, otherwise a
        # manually-entered amount_ml (e.g. a bottle of previously pumped
        # milk). This lets a single feeding mix nursing (weighed) and
        # already-measured breast milk (typed ml) and still total correctly.
        breast_total = 0.0
        has_breast_amount = False
        for e in entries:
            if e.get("method") not in BREAST_METHODS:
                continue
            wb, wa = e.get("weight_before_g"), e.get("weight_after_g")
            amount = None
            if isinstance(wb, (int, float)) and isinstance(wa, (int, float)):
                delta = wa - wb
                if delta > 0:
                    amount = delta
            if amount is None and isinstance(e.get("amount_ml"), (int, float)):
                amount = e["amount_ml"]
            if amount is not None:
                breast_total += amount
                has_breast_amount = True
        data["total_breast_amount_ml"] = round(breast_total) if has_breast_amount else None

        formula_amounts = [
            e["amount_ml"]
            for e in entries
            if e.get("method") == "formula" and isinstance(e.get("amount_ml"), (int, float))
        ]
        data["total_formula_amount_ml"] = round(sum(formula_amounts)) if formula_amounts else None

        other = sum(
            e["amount_ml"] for e in entries if e.get("method") == "milk" and isinstance(e.get("amount_ml"), (int, float))
        )
        total = (data["total_breast_amount_ml"] or 0) + (data["total_formula_amount_ml"] or 0) + round(other)
        data["total_amount_ml"] = total or None

        # several courses at one sitting are one meal
        methods = {e.get("method") for e in entries if e.get("eaten") != "none"}
        weighed = [e["amount_g"] for e in entries if e.get("method") in FOOD and isinstance(e.get("amount_g"), (int, float))]
        food = {
            "meals": 1 if methods & set(MEALS) else None,
            "snacks": 1 if "snack" in methods else None,
            "total_food_g": round(sum(weighed)) or None,
        }
        for name, value in food.items():
            if value is None:
                data.pop(name, None)  # entries with only milk stay as they always were
            else:
                data[name] = value
        return data

    def last_activity(self, data: dict, fallback: datetime) -> datetime:
        timestamps = [t for e in (data.get("entries") or []) if (t := _parse_ts(e.get("timestamp")))]
        return max(timestamps) if timestamps else fallback

    def event_timestamp(self, data: dict, fallback: datetime) -> datetime:
        # the feeding's own time is the *first* checkpoint's time, not a
        # separately-set value - one source of truth instead of two clocks
        timestamps = [t for e in (data.get("entries") or []) if (t := _parse_ts(e.get("timestamp")))]
        return min(timestamps) if timestamps else fallback

    def summarize(self, data: dict) -> str:
        entries = data.get("entries") or []
        methods = {e.get("method") for e in entries}
        parts = []
        if methods & BREAST_METHODS:
            tb = data.get("total_breast_amount_ml")
            name = "🤱 Breast" if methods & set(NURSING) else "🍶 Pumped"
            parts.append(name + (f" {tb}ml" if tb else ""))
        if "formula" in methods:
            tf = data.get("total_formula_amount_ml")
            parts.append("🍼 Formula" + (f" {tf}ml" if tf else ""))
        if "milk" in methods:
            ml = round(sum(e["amount_ml"] for e in entries if e.get("method") == "milk" and isinstance(e.get("amount_ml"), (int, float))))
            parts.append("🥛 Milk" + (f" {ml}ml" if ml else ""))
        for method, name in FOOD_NAMES.items():
            mine = [e for e in entries if e.get("method") == method]
            if not mine:
                continue
            what = ", ".join(str(e["food"]).strip() for e in mine if e.get("food"))
            grams = round(sum(e["amount_g"] for e in mine if isinstance(e.get("amount_g"), (int, float))))
            eaten = EATEN.get(mine[-1].get("eaten"))
            parts.append(name + (f": {what}" if what else "") + (f" {grams}g" if grams else "") + (f" ({eaten})" if eaten else ""))
        summary = " + ".join(parts) if parts else "Feeding"
        n = len(entries)
        if n > 1:
            summary += f" ×{n}"
        return summary
