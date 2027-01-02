"""
The simpler kinds of entries, for children from birth to school age. All of
them wait in Settings until somebody starts them (`optional`), and are
suggested at the age they usually begin to matter.
"""
from app import products
from app.chore_types.base import FieldDef, FieldOption, format_duration_minutes, register
from app.custom_types import DynamicChoreType

NOTES = FieldDef(name="notes", label="Notes", type="textarea")


def _yes(name: str, label: str) -> FieldDef:
    return FieldDef(name=name, label=label, type="boolean", numeric_stat=True)


def _choice(name: str, label: str, options: dict[str, str]) -> FieldDef:
    return FieldDef(
        name=name, label=label, type="select",
        options=[FieldOption(value="", label="–"), *(FieldOption(value=v, label=l) for v, l in options.items())],
    )


class Everyday(DynamicChoreType):
    """Described by data only. `buttons`: label -> what it records."""

    is_builtin = True
    optional = True
    icon = ""
    fields: list[FieldDef] = []
    buttons: dict[str, dict] = {}
    interval = None
    start_end = False

    def __init__(self):
        super().__init__(self.key, self.label, self.icon, [*self.fields, NOTES], self.interval, self.start_end)

    def quick_actions(self) -> list[dict]:
        return [{"label": label, "data": data} for label, data in self.buttons.items()]

    def summarize(self, data: dict) -> str:
        for label, recorded in self.buttons.items():
            # the words on the button, unless the entry says more than that
            if all((data.get(k) or None) == (v or None) for k, v in recorded.items()) and not any(
                data.get(f.name) for f in self.fields if f.name not in recorded and f.name != "notes" and not f.computed
            ):
                return label
        parts = []
        for f in self.fields:
            value = data.get(f.name)
            if f.name == "notes" or value in (None, "", False) or f.type == "datetime":
                continue
            if f.type == "boolean":
                parts.append(f.label)
            elif f.type == "select":
                parts.append(next((o.label for o in f.options or [] if o.value == value), value))
            elif f.display == "duration":
                parts.append(format_duration_minutes(value))
            else:
                parts.append(f"{value}{' ' + f.unit if f.unit else ''}")
        if self.start_end and not data.get("ended_at"):
            return f"{self.icon} {self.label}..."
        return f"{self.icon} {', '.join(parts) if parts else self.label}"


class Timed(Everyday):
    """Something that took a while: recorded afterwards with its minutes,
    the amounts on the buttons following what is usual."""

    adaptive_amount_field = "minutes"
    default_amounts = [5, 10, 15, 30]
    more: list[FieldDef] = []

    def __init__(self):
        minutes = FieldDef(name="minutes", label="Duration", type="number", unit="min", numeric_stat=True, display="duration", step=5)
        self.fields = [minutes, *self.more]
        super().__init__()

    def amount_quick_actions(self, amounts: list) -> list[dict]:
        return [{"label": f"{self.icon} {m} min", "data": {"minutes": m}} for m in amounts]

    def quick_actions(self) -> list[dict]:
        return self.amount_quick_actions(self.default_amounts)


# ---------- the first year ----------


@register
class VitaminD(Everyday):
    key, label, icon, group = "vitamin_d", "Vitamin D", "☀️", "health"
    about = "The daily drops, asked about if they were forgotten"
    ages, suggest_ages, idle_days = (0, 36), (0, 3), 14
    daily_reminder = True
    board_weights = {"count": 0.5}
    has_products = True

    def quick_actions(self) -> list[dict]:
        return products.buttons(self)

    def summarize(self, data: dict) -> str:
        return products.given(self, data)


@register
class TummyTime(Timed):
    key, label, icon, group = "tummy_time", "Tummy time", "🐢", "play"
    about = "Minutes on the tummy, until rolling over comes by itself"
    ages, suggest_ages = (0, 8), (0.3, 4)
    default_amounts = [2, 5, 10, 15]


@register
class Crying(Timed):
    key, label, icon, group = "crying", "Crying", "😭", "sleep"
    about = "Long crying and colic: when it happens and what helped"
    ages = (0, 6)
    default_amounts = [10, 20, 30, 60]
    more = [
        FieldDef(name="helped", label="What helped", type="text"),
    ]


@register
class Nails(Everyday):
    key, label, icon, group = "nails", "Nails cut", "💅", "care"
    about = "When they were last cut, with a reminder if you like"
    ages, idle_days = (0, 84), 60
    board_weights = {"count": 2}
    buttons = {"💅 Hands": {"where": "hands"}, "🦶 Feet": {"where": "feet"}, "💅 Hands and feet": {"where": "both"}}
    fields = [_choice("where", "Where", {"hands": "Hands", "feet": "Feet", "both": "Hands and feet"})]


@register
class Outdoors(Everyday):
    key, label, icon, group = "outdoors", "Outdoors", "🌳", "play"
    about = "Walks and playing outside, with start and end"
    ages = (0, 120)
    start_end = True


@register
class Teeth(Everyday):
    key, label, icon, group = "teeth", "Brushing teeth", "🪥", "care"
    about = "Morning and evening, from the first tooth on"
    ages, suggest_ages, starter_ages, idle_days = (6, 120), (7, 14), (18, 96), 21
    board_weights = {"count": 1}
    buttons = {"🪥 Morning": {"when": "morning"}, "🌙 Evening": {"when": "evening"}}
    fields = [_choice("when", "When", {"morning": "Morning", "evening": "Evening"})]


@register
class Reading(Timed):
    key, label, icon, group = "reading", "Reading together", "📖", "play"
    about = "Books read together, later also alone"
    ages, suggest_ages, starter_ages = (4, 144), (8, 18), (36, 96)
    more = [FieldDef(name="book", label="Book", type="text")]


# ---------- toddlers ----------


@register
class Potty(Everyday):
    key, label, icon, group = "potty", "Potty", "🚽", "toilet"
    about = "Successes and accidents while learning to go without diapers"
    ages, suggest_ages, starter_ages, idle_days = (18, 54), (22, 34), (24, 42), 21
    board_weights = {"count": 1, "accident": 2}
    last_true_groups = {"pee": ["pee"], "poop": ["poop"]}
    buttons = {
        "💧 In the potty": {"pee": True, "poop": False, "accident": False},
        "💩 In the potty": {"pee": False, "poop": True, "accident": False},
        "👖 Accident": {"pee": False, "poop": False, "accident": True},
    }
    fields = [_yes("pee", "Pee"), _yes("poop", "Poop"), _yes("accident", "Accident")]


@register
class DryNight(Everyday):
    key, label, icon, group = "dry_night", "Night without a diaper", "🌙", "toilet"
    about = "Dry and wet nights, recorded in the morning"
    ages, suggest_ages = (30, 96), (36, 48)
    daily_reminder = True
    buttons = {"🌙 Dry": {"dry": True, "wet": False}, "💦 Wet": {"dry": False, "wet": True}}
    fields = [_yes("dry", "Dry night"), _yes("wet", "Wet night")]


@register
class Mood(Everyday):
    key, label, icon, group = "mood", "Mood", "🙂", "growing_up"
    about = "Good days, hard days and tantrums, and what set them off"
    ages, suggest_ages = (12, 144), (20, 32)
    board_weights = {"count": 0.5}
    buttons = {
        "😊 Happy": {"mood": "happy"}, "😐 So-so": {"mood": "so_so"},
        "😢 Sad": {"mood": "sad"}, "😡 Tantrum": {"mood": "tantrum"},
    }
    fields = [
        _choice("mood", "Mood", {"happy": "Happy", "so_so": "So-so", "sad": "Sad", "tantrum": "Tantrum"}),
        FieldDef(name="why", label="What set it off", type="text"),
    ]


@register
class ShoeSize(Everyday):
    key, label, icon, group = "shoe_size", "Shoe size", "👟", "growth"
    about = "To see when the next pair is due"
    ages, suggest_ages, starter_ages, idle_days = (10, 192), (12, 20), (18, 144), 270
    fields = [
        FieldDef(name="size_eu", label="Shoe size", type="number", unit="EU", required=True, numeric_stat=True, stat_agg="last", step=0.5),
        FieldDef(name="foot_cm", label="Foot length", type="number", unit="cm", numeric_stat=True, stat_agg="last", step=0.1),
    ]


@register
class ScreenTime(Timed):
    key, label, icon, group = "screen_time", "Screen time", "📺", "play"
    about = "Cartoons, tablet and games"
    ages, suggest_ages = (18, 216), (24, 36)
    default_amounts = [10, 20, 30, 60]


# ---------- kindergarten and school ----------


@register
class Sport(Timed):
    key, label, icon, group = "sport", "Sport", "⚽", "play"
    about = "Training, swimming, cycling, dancing"
    ages, suggest_ages = (36, 216), (48, 72)
    default_amounts = [30, 45, 60, 90]
    more = [FieldDef(name="what", label="What", type="text")]


@register
class Practice(Timed):
    key, label, icon, group = "practice", "Practice", "🎵", "growing_up"
    about = "An instrument, letters, speech exercises"
    ages = (36, 216)
    default_amounts = [10, 15, 20, 30]
    more = [FieldDef(name="what", label="What", type="text")]


@register
class Helping(Everyday):
    key, label, icon, group = "helping", "Helped at home", "🧹", "growing_up"
    about = "Tidying up, setting the table, feeding the cat"
    ages, suggest_ages = (30, 216), (48, 72)
    buttons = {"🧹 Helped": {}}
    fields = [FieldDef(name="what", label="What", type="text")]


@register
class Homework(Timed):
    key, label, icon, group = "homework", "Homework", "✏️", "growing_up"
    about = "How long it took, and for which subject"
    ages, suggest_ages = (66, 216), (72, 84)
    default_amounts = [15, 30, 45, 60]
    more = [FieldDef(name="subject", label="Subject", type="text")]
