"""
Which dose of the calendar could a vaccination be that the parents typed in
themselves? Only ever a suggestion, which they confirm or refuse.

Names and products are reduced to the diseases they protect from, and that set
has to be the same as the calendar's. A single vaccine is therefore never taken
for a combined one.
"""
import re
from datetime import date
from itertools import combinations

from app.vaccine_schedules import add_months

_HEXA = {"diphtheria", "tetanus", "pertussis", "polio", "hib", "hepb"}
_DTP = {"diphtheria", "tetanus", "pertussis"}
_MMR = {"measles", "mumps", "rubella"}

# every pattern that occurs adds its diseases; English, Ukrainian, Slovenian and brands
_WORDS = [
    (r"\b6[ -]?(in|v|в)[ -]?1\b|hexa|hexyon|vaxelis|šestvalent|гекса", _HEXA),
    (r"\b5[ -]?(in|v|в)[ -]?1\b|pentaxim|petvalent|пентаксим", _HEXA - {"hepb"}),
    (r"tetraxim|repevax|boostrix[ -]?polio|infanrix[ -]?ipv|тетраксим", _DTP | {"polio"}),
    (r"\bdtap|\btdap|\bdtp|\bа?акдп|boostrix|adacel|covaxis|infanrix", _DTP),
    (r"diphth|davic|дифтер", {"diphtheria"}),
    (r"tetanus|правец|правц", {"tetanus"}),
    (r"whooping|pertus|oslovsk|кашлюк", {"pertussis"}),
    (r"polio|\bipv\b|otrošk\w* paraliz|поліо|\bіпв\b", {"polio"}),
    (r"\bhib\b|haemophilus|\bхіб\b", {"hib"}),
    (r"hep(atitis)?[ -]?b\b|engerix|hbvax|геп(атит\w*)?[ -]?[bв]\b|twinrix", {"hepb"}),
    (r"hep(atitis)?[ -]?a\b|havrix|vaqta|гепатит\w*[ -]?[aа]\b|twinrix", {"hepa"}),
    (r"pneumoc|pnevmok|prev[ae]n[a]?r|synflorix|vaxneuvance|пневмок|превенар", {"pneumococcus"}),
    (r"\bmmr|\bomr\b|priorix|proquad|m-m-r|\bкпк\b|пріорикс", _MMR),
    (r"mmrv|priorix[ -]?tetra|proquad|varicella|chickenpox|varilrix|varivax|noric|вітрян", {"varicella"}),
    (r"measles|ošpic|\bкір\b", {"measles"}),
    (r"mumps|паротит", {"mumps"}),
    (r"rubella|rdečk|краснух", {"rubella"}),
    (r"\bflu\b|influenza(?!e)|\bgrip|\bfluenz|vaxigrip|influvac|\bгрип", {"flu"}),
    (r"tick|klopn|\bkme\b|\btbe\b|fsme|encepur|кліщ", {"tbe"}),
    (r"\bhpv\b|papilom|gardasil|cervarix|\bвпл\b|папілом", {"hpv"}),
    (r"\brsv\b|beyfortus|nirsevimab|\bрсв\b", {"rsv"}),
    (r"mening?ococ|meningokok|менінгокок", {"meningococcus"}),
    (r"\bbcg\b|tubercul|tuberkul|туберкул|бцж", {"tuberculosis"}),
    (r"\brota|ротавір", {"rotavirus"}),
    (r"covid|comirnaty", {"covid"}),
]

MONTH = 30.4375
TOO_EARLY = 2  # months before the calendar's age: then it was something else
GAP = 4  # months of lateness that are likelier than a dose nobody recorded


def protects(text: str) -> frozenset[str]:
    text = text.casefold()
    return frozenset().union(*(what for pattern, what in _WORDS if re.search(pattern, text)))


def _cost(dose: dict, day: date, given: dict[str, date]) -> float | None:
    """Months outside the dose's usual time; None = can't be this one."""
    start, end = dose["from"], dose["to"]
    if dose["after"]:  # the calendar counts from the dose before, as placed here
        previous = given.get(f"{dose['key'].rsplit(':', 1)[0]}:{dose['after']['dose']}")
        if previous is None:
            return 12
        start, end = add_months(previous, dose["after"]["from_months"]), None
    if start is None:
        return 0
    early = (start - day).days / MONTH
    if early > 0:
        return early if early <= TOO_EARLY else None
    return max(0.0, (day - (end or start)).days / MONTH)


def _assign(records: list[dict], doses: list[dict]) -> dict[int, str]:
    """Records (in order of date) to doses (in order of age), keeping both
    orders, the links already made and the dose numbers that were entered."""
    n = min(len(records), len(doses))
    best, best_cost = {}, None
    for size in range(n, 0, -1):
        for chosen in combinations(records, size):
            if any(r["key"] and r not in chosen for r in records):
                continue
            for places in combinations(range(len(doses)), size):
                total, given = 0.0, {}
                for i, (r, place) in enumerate(zip(chosen, places)):
                    d = doses[place]
                    cost = _cost(d, r["date"], given)
                    wrong_no = r["dose_no"] and d["dose_no"] and r["dose_no"] != d["dose_no"]
                    if r["key"]:
                        wrong_no, cost = r["key"] != d["key"], 0
                    if wrong_no or cost is None:
                        break
                    given[d["key"]] = r["date"]
                    total += cost + (GAP if place > (places[i - 1] + 1 if i else 0) else 0)
                else:
                    if best_cost is None or total < best_cost - 1e-9:
                        best, best_cost = {r["id"]: doses[p]["key"] for r, p in zip(chosen, places)}, total
        if best:
            return best
    return best


def suggest(records: list[dict], doses: list[dict]) -> dict[int, str]:
    """`records`: {id, text, date, dose_no, key}, where key is the link already
    made, if any. Returns {record id: dose key} for those without one."""
    out = {}
    by_key = {d["key"]: d for d in doses}
    for what in {frozenset(d["protects"]) for d in doses}:
        group = [d for d in doses if frozenset(d["protects"]) == what]
        mine = sorted(
            (r for r in records if (frozenset(by_key[r["key"]]["protects"]) if r["key"] in by_key else protects(r["text"])) == what),
            key=lambda r: r["date"],
        )
        if any(not r["key"] for r in mine) and len(mine) <= 10:
            out |= _assign(mine, group)
    return {r["id"]: out[r["id"]] for r in records if not r["key"] and r["id"] in out}
