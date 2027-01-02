from app.chore_types.base import ChoreType, FieldDef, register


@register
class HeadChoreType(ChoreType):
    key = "head"
    label = "Head circumference"
    icon = "🧢"
    group = "growth"
    ages = (0, 36)
    idle_days = 120
    default_interval_minutes = 30 * 24 * 60
    interval_configurable = True

    fields = [
        FieldDef(
            name="head_cm",
            label="Head circumference",
            type="number",
            unit="cm",
            required=True,
            numeric_stat=True,
            stat_agg="last",
            step=0.1,
        ),
        FieldDef(name="notes", label="Notes", type="textarea"),
    ]

    def summarize(self, data: dict) -> str:
        v = data.get("head_cm")
        return f"🧢 {v}cm" if v is not None else "🧢 Head circumference"
