from datetime import date, datetime
from typing import Annotated, Any, Literal, Optional

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator


class EventCreate(BaseModel):
    chore_type: str
    timestamp: Optional[datetime] = None
    data: dict[str, Any] = {}
    notes: Optional[str] = None
    person_id: Optional[int] = None
    child_id: Optional[int] = None  # default: the child the request is about
    # made up by the sender; sending the same one again doesn't add a second entry
    client_uid: Optional[str] = Field(default=None, pattern="^[0-9a-f]{32}$")


class EventUpdate(BaseModel):
    timestamp: Optional[datetime] = None
    data: Optional[dict[str, Any]] = None
    notes: Optional[str] = None
    person_id: Optional[int] = None
    child_id: Optional[int] = None
    # person_id is nullable, so "clear the person" and "field wasn't sent"
    # both look like `person_id=None` - only re-assign it when the client
    # actually included the key (checked via model_fields_set in the route).


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    chore_type: str
    timestamp: datetime
    created_at: datetime
    updated_at: datetime
    data: dict[str, Any]
    notes: Optional[str] = None
    summary: str = ""
    child_id: Optional[int] = None
    person_id: Optional[int] = None
    person_name: Optional[str] = None


class PersonCreate(BaseModel):
    name: str
    color: Optional[str] = None


class PersonUpdate(BaseModel):
    name: Optional[str] = None
    color: Optional[str] = None


class PersonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    color: Optional[str] = None


class SettingsUpdate(BaseModel):
    interval_minutes: Optional[int] = None
    session_window_minutes: Optional[int] = None
    # master reminder on/off; omitted = leave as is
    reminder_enabled: Optional[bool] = None
    # push this many minutes before the due time (0 = at the due time)
    push_lead_minutes: Optional[int] = Field(default=None, ge=0, le=1440)


class NextDueUpdate(BaseModel):
    # None clears the one-off override and goes back to the normal interval
    due_at: Optional[datetime] = None


class StatusOut(BaseModel):
    chore_type: str
    label: str
    icon: str
    last_event: Optional[EventOut] = None
    next_due: Optional[datetime] = None
    # true when next_due was set by hand for this cycle rather than derived
    # from the interval
    next_due_overridden: bool = False
    reminder_enabled: bool = True
    interval_minutes: Optional[int] = None
    overdue: bool = False
    active_session_event_id: Optional[int] = None
    open_event_id: Optional[int] = None
    today: dict[str, float] = {}
    # boolean field name -> ISO time it was last true (see ChoreType.last_true_groups)
    last_true: dict[str, datetime] = {}
    # reminder schedule (see app/schedule.py), today's aimed slots (times mode)
    # and live facts for the card (e.g. sleep: awake for N minutes)
    schedule: dict = {}
    slots_today: list = []
    extra: dict = {}
    # once-a-day items: when it is usually done (HH:MM, learned) and whether it was today
    usual_time: Optional[str] = None
    usual_before: int = 45
    usual_after: int = 150
    done_today: bool = False


class CompetitionWeightsUpdate(BaseModel):
    weights: dict[str, Optional[float]] = {}


class CompetitionHiddenUpdate(BaseModel):
    """Change which competition boards are hidden, for everyone. Set-based
    (hide these, show those) instead of "replace the list", so two people
    editing from different phones can't overwrite each other's changes."""

    hide: list[str] = []
    show: list[str] = []


class PushKeys(BaseModel):
    p256dh: str
    auth: str


class PushSubscribe(BaseModel):
    endpoint: str
    keys: PushKeys
    lang: Optional[str] = None


class PushEndpoint(BaseModel):
    endpoint: str


class PushTest(BaseModel):
    endpoint: str
    # >0: send after this many seconds, so you can lock the phone first and
    # check that pushes get through while it sleeps
    delay_seconds: int = Field(default=0, ge=0, le=600)


class PushAck(BaseModel):
    """Sent by the service worker the moment a push reaches the device."""

    sid: int
    nid: str


class PushResubscribe(BaseModel):
    old_endpoint: Optional[str] = None
    endpoint: str
    keys: PushKeys


class PushPreferences(BaseModel):
    endpoint: str
    # chore-type keys this device should NOT get pushes for
    muted_types: Optional[list[str]] = None
    lang: Optional[str] = None


class ProfileOut(BaseModel):
    name: Optional[str] = None
    birth_date: Optional[date] = None
    birth_time: Optional[str] = None  # HH:MM
    birth_weight_g: Optional[float] = None
    birth_length_cm: Optional[float] = None
    # "boy" | "girl" | None - picks the WHO growth curves (unset = both)
    sex: Optional[str] = None
    timezone: str = "UTC"
    age_days: Optional[int] = None
    stage: Optional[dict] = None  # a set of kinds to suggest: {key, label, icon}


class ProfileUpdate(BaseModel):
    name: Optional[str] = None
    birth_date: Optional[date] = None
    birth_time: Optional[str] = Field(default=None, pattern=r"^(([01]\d|2[0-3]):[0-5]\d)?$")
    birth_weight_g: Optional[float] = None
    birth_length_cm: Optional[float] = Field(default=None, ge=0, le=100)
    sex: Optional[str] = None
    timezone: Optional[str] = None


class CustomFieldOption(BaseModel):
    value: str = Field(min_length=1, max_length=100)
    label: str = Field(max_length=100)


class CustomFieldIn(BaseModel):
    name: str = Field(pattern=r"^\w[\w \-]*$", max_length=64)
    label: str = Field(max_length=100)
    type: Literal["text", "number", "boolean", "select", "textarea"]
    unit: Optional[str] = Field(default=None, max_length=20)
    numeric_stat: bool = False
    options: Optional[list[CustomFieldOption]] = None

    @model_validator(mode="after")
    def _usable(self):
        if self.type == "select" and not self.options:
            raise ValueError("a select field needs options")
        if self.name in RESERVED_FIELDS:
            raise ValueError(f"'{self.name}' is a name the app uses itself")
        return self


# set by the app for every entry, or for those with a start and an end
RESERVED_FIELDS = {"timestamp", "person_id", "ended_at", "duration_minutes"}


def _unique_names(fields):
    names = [f.name for f in fields or []]
    if len(names) != len(set(names)):
        raise ValueError("two fields have the same name")
    return fields


CustomFields = Annotated[list[CustomFieldIn], AfterValidator(_unique_names)]


class NudgeUpdate(BaseModel):
    enabled: Optional[bool] = None
    before_minutes: Optional[int] = Field(default=None, ge=0, le=720)
    after_minutes: Optional[int] = Field(default=None, ge=0, le=720)


class ScheduleUpdate(BaseModel):
    mode: str = "off"  # off | interval | times | calendar_day
    interval_minutes: Optional[int] = None
    times: list[str] = []  # "HH:MM" aimed times of the day
    every_days: int = 1  # for `times`: every N days (1 = daily)


class CustomChoreTypeCreate(BaseModel):
    key: str
    label: str
    icon: str
    fields: CustomFields = []
    interval_minutes: Optional[int] = None
    has_start_end: bool = False


class CustomChoreTypeUpdate(BaseModel):
    label: Optional[str] = None
    icon: Optional[str] = None
    fields: Optional[CustomFields] = None
    interval_minutes: Optional[int] = None
    has_start_end: Optional[bool] = None


class ChoreTypeMetaUpdate(BaseModel):
    enabled: Optional[bool] = None
    until: Optional[date] = None  # with `enabled: false`: recorded again from this day on
    label_override: Optional[str] = None
    icon_override: Optional[str] = None


class SwitchRequest(BaseModel):
    start: list[str] = Field(default=[], max_length=200)
    pause: list[str] = Field(default=[], max_length=200)
    until: Optional[date] = None  # for the paused ones
    preset: Optional[str] = Field(default=None, max_length=40)  # the set it came from: not suggested again


class ButtonUpdate(BaseModel):
    key: str = Field(max_length=200)
    show: Literal["auto", "always", "never"]


class HintDismissed(BaseModel):
    do: Literal["start", "pause"]


class ReorderRequest(BaseModel):
    keys: list[str]


class QuickActionCreate(BaseModel):
    label: str
    mode: str  # "increment" | "absolute" | "log"
    entries_field: str = "entries"
    match_field: str
    match_value: str
    # unused for mode="log" (always just appends a new entry stamped with
    # match_field=match_value, e.g. "start a breastfeeding checkpoint now")
    target_field: Optional[str] = None
    value: Optional[float] = None


class QuickActionUpdate(BaseModel):
    label: Optional[str] = None
    mode: Optional[str] = None
    match_field: Optional[str] = None
    match_value: Optional[str] = None
    target_field: Optional[str] = None
    value: Optional[float] = None
