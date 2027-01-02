"""
Plugin system for "chore types" (diaper change, feeding, ...).

To add a new chore type: create a new module in this package, subclass
ChoreType, describe its input fields declaratively, and decorate the
class with @register. The frontend renders forms and stats automatically
from the field definitions returned by GET /api/chore-types - no frontend
changes needed for a new type.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Optional

from pydantic import BaseModel


class FieldOption(BaseModel):
    value: str
    label: str
    group: Optional[str] = None  # heading it is listed under in a long choice


class FieldDef(BaseModel):
    name: str
    label: str
    # text | number | boolean | select | textarea | number_list | entries | datetime
    type: str
    unit: Optional[str] = None
    required: bool = False
    options: Optional[list[FieldOption]] = None
    default: Optional[Any] = None
    help: Optional[str] = None
    # if true, this field is included in stats aggregation (numbers, and
    # booleans - where True counts as 1, e.g. "wet diapers per day")
    numeric_stat: bool = False
    # how numeric_stat values are combined per day: "sum" (default, e.g. ml,
    # counts), "avg", or "last" (e.g. a weight reading - not additive)
    stat_agg: str = "sum"
    # if true, the field is derived by compute_derived() and not user-editable
    computed: bool = False
    # step size for the +/- stepper shown on "number" fields (also used
    # within entries), so common values can be tapped instead of typed
    step: float = 1
    # rendering hint for a "number" field's value elsewhere in the UI
    # (today chip, history, charts). "duration" formats minutes as "Xh Ym"
    # once over 90 min instead of a raw minute count.
    display: Optional[str] = None
    # only for type == "entries": schema for each item in the repeatable list.
    # Every entry automatically also gets a "timestamp" (datetime).
    entry_fields: Optional[list["FieldDef"]] = None
    # only within entry_fields: when adding a new entry, prefill this field
    # from the *previous* entry's field of this name (e.g. a weight-before
    # field carrying forward the previous entry's weight-after reading).
    carry_from: Optional[str] = None
    # only within entry_fields: shown when the entry's first choice (its
    # method) is one of these, e.g. weighing only when breastfeeding
    show_for: Optional[list[str]] = None


FieldDef.model_rebuild()


def format_duration_minutes(minutes: float) -> str:
    """"90 min" and below stays as minutes; above that, "Xh Ym" (dropping
    the minutes if they're 0). Shared by any chore type with a duration
    field (e.g. sleep) for a consistent, readable display."""
    minutes = round(minutes)
    if minutes <= 90:
        return f"{minutes} min"
    hours, mins = divmod(minutes, 60)
    return f"{hours}h {mins}m" if mins else f"{hours}h"


REGISTRY: dict[str, "ChoreType"] = {}


def register(cls):
    instance = cls()
    REGISTRY[instance.key] = instance
    return cls


class ChoreType:
    key: str = ""
    label: str = ""
    icon: str = ""
    # ---- when it is relevant (see app/relevance.py); ages are in months ----
    group: str = "other"  # heading in Settings: food, sleep, toilet, care, health, growth, play, growing_up
    about: str = ""  # one line for choosing it in Settings
    ages: tuple[float, Optional[float]] = (0, None)  # from, until
    # the ages at which starting with it is suggested; None: never by itself
    suggest_ages: Optional[tuple[float, float]] = None
    # recorded from the start for a child added at these ages
    starter_ages: Optional[tuple[float, Optional[float]]] = None
    # True: not recorded until somebody starts it in Settings
    optional: bool = False
    # after so many days without an entry, pausing it is suggested
    idle_days: int = 30
    # True: buttons that aren't used for a while disappear by themselves
    adaptive_actions: bool = False
    is_builtin: bool = True
    fields: list[FieldDef] = []
    # default reminder interval in minutes; None = no "next due" tracking
    default_interval_minutes: Optional[int] = None
    interval_configurable: bool = True
    # shown in Settings instead of a minutes input when interval_configurable
    # is False but there's still a real (just non-numeric) reminder concept,
    # e.g. probiotic's "once per calendar day"
    fixed_reminder_note: Optional[str] = None
    # True for "once per calendar day" reminders (resets at local midnight,
    # not 24h after the last dose) - the frontend shows "Tomorrow" instead
    # of a countdown when satisfied, and an overdue-by-24h reference when not
    daily_reminder: bool = False
    # "time since last X" on the dashboard: group name -> boolean fields that
    # all count as X (e.g. diaper: "pee" = pee or peed-during-the-change)
    last_true_groups: dict[str, list[str]] = {}
    # extra competition boards counting events where ANY of the listed
    # boolean fields is true: [{"name", "label", "any_of": [...]}]
    derived_counts: list[dict] = []
    # builtin quick-action buttons that log a fixed amount of this numeric
    # field are re-ranked by what has actually been used lately
    # (see api._ranked_amounts); defaults pad the list when history is short
    adaptive_amount_field: Optional[str] = None
    # competition difficulty: points for a placing are multiplied by the
    # board's weight. Keys: "count" (the Events board) or a field name;
    # anything missing weighs 1. The household can override these (Settings).
    board_weights: dict[str, float] = {}
    default_amounts: list[float] = []

    # "Session" support: lets a chore type keep appending timestamped
    # checkpoints (via an "entries" field) to the same event instead of
    # always creating a new one, e.g. a feeding with several weigh-ins.
    # If enabled, the dashboard offers "add checkpoint" instead of
    # "log now" while the last event is still within the session window.
    session_window_configurable: bool = False
    default_session_window_minutes: Optional[int] = None

    # "Start/end" support: the event's own timestamp marks the start, and a
    # designated field (see is_open()) marks the end - e.g. sleep. While the
    # last event has no end recorded yet, the dashboard offers "End X"
    # instead of "Start X".
    has_start_end: bool = False

    # True: which product it was and how much of it can be recorded, and a
    # product can count for another kind too - see app/products.py
    has_products: bool = False
    products: list[dict] = []

    # False for something that isn't about one child (pumping): its events and
    # schedule are then shared by the whole household, see app/children.py
    per_child: bool = True

    def compute_derived(self, data: dict, timestamp: datetime) -> dict:
        """Hook to fill in computed fields (e.g. amount from weights, or
        duration from timestamp/end fields) before saving. `timestamp` is
        the event's own (start) time."""
        return data

    def is_open(self, data: dict) -> bool:
        """For has_start_end types: True if this event has no end recorded yet."""
        return False

    def quick_actions(self) -> list[dict]:
        """Optional one-tap dashboard presets: [{"label": str, "data": dict}].
        Logged instantly with the current timestamp - no form needed. For
        types where a form is unavoidable (numeric input, checkpoints),
        leave this empty and rely on the regular log/checkpoint button."""
        return []

    def amount_quick_actions(self, amounts: list) -> list[dict]:
        """Quick-action buttons for the given amounts (see adaptive_amount_field)."""
        return []

    def summarize(self, data: dict) -> str:
        """Short human readable summary of an event, used in history/cards."""
        return self.label

    def numeric_fields(self) -> list[FieldDef]:
        return [f for f in self.fields if f.numeric_stat]

    def next_due(self, last_timestamp: Optional[datetime], interval_minutes: Optional[int], tz) -> Optional[datetime]:
        """`tz` is the profile's timezone, for chore types whose "next due"
        depends on calendar days rather than a rolling interval (e.g.
        `probiotic`'s once-per-day reset)."""
        if last_timestamp is None or not interval_minutes:
            return None
        return last_timestamp + timedelta(minutes=interval_minutes)

    # True if status_extra() should be called (needs recent events)
    wants_status_extra: bool = False

    def status_extra(self, recent_events: list, now: datetime) -> dict:
        """Extra live facts for the dashboard card, from the most recent
        events (newest first), e.g. how long the baby has been awake."""
        return {}

    def reminder_anchor(self, data: dict, timestamp: datetime) -> Optional[datetime]:
        """The moment a reminder interval is counted from. Normally the
        event's own time; start/end types count from when it *ended*
        (None while still open = nothing to remind about yet)."""
        return timestamp

    def last_activity(self, data: dict, fallback: datetime) -> datetime:
        """Most recent timestamp within this event, used to decide whether a
        session is still open. Defaults to the event's own timestamp."""
        return fallback

    def event_timestamp(self, data: dict, fallback: datetime) -> datetime:
        """The event's own displayed/stored timestamp. Defaults to whatever
        was submitted (or now). Entries-based types override this to use
        the *earliest* checkpoint's timestamp, so there's a single source
        of truth instead of two independently-editable times."""
        return fallback

    def split_across_days(self, data: dict, start: datetime, tz) -> Optional[dict[str, dict[str, float]]]:
        """For events with a real duration that can cross midnight (e.g.
        sleep): return `{date_iso: {field_name: contribution}}` splitting
        numeric_stat values proportionally by how much of the event
        actually falls on each calendar day (in `tz`), instead of
        attributing the whole value to the start day. Return None (default)
        for the normal single-day attribution - which is correct for most
        chore types: they're events, not spans, so they belong to the day
        they were logged/started, full stop."""
        return None

    def stats_extra(self, events: list, tz, profile: dict) -> dict:
        """Hook for extra derived series in GET /api/stats/{key}, beyond the
        per-day numeric_stat aggregation (e.g. weight-gain rate, trend
        extrapolation, and an "ideal" reference trajectory for `weight`,
        computed from consecutive readings and the baby profile)."""
        return {}

    def as_dict(self, interval_minutes: Optional[int], session_window_minutes: Optional[int] = None) -> dict:
        return {
            "key": self.key,
            "label": self.label,
            "icon": self.icon,
            "fields": [f.model_dump() for f in self.fields],
            "interval_minutes": interval_minutes,
            "interval_configurable": self.interval_configurable,
            "fixed_reminder_note": self.fixed_reminder_note,
            "daily_reminder": self.daily_reminder,
            "last_true_groups": self.last_true_groups,
            "session_window_configurable": self.session_window_configurable,
            "session_window_minutes": session_window_minutes,
            "has_start_end": self.has_start_end,
            "group": self.group,
            "about": self.about,
            "ages": list(self.ages),
            "products": self.products if self.has_products else None,
            "adaptive_actions": self.adaptive_actions,
            "quick_actions": self.quick_actions(),
        }


def load_builtin_types() -> None:
    # importing the modules triggers @register
    from app.chore_types import (  # noqa: F401
        diaper,
        everyday,
        feeding,
        head,
        height,
        bath,
        probiotic,
        pumping,
        sleep,
        water,
        weight,
    )
