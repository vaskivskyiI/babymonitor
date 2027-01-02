"""
One food, several names: "carrot" and "carrots", or "carrots" and "морква"
when one parent writes English and the other Ukrainian.

Entries stay as they were written. The family says which names mean the same
(a household setting), and everything that counts foods looks them up here.
Names that are probably the same are only suggested.
"""
import re

from sqlalchemy.orm import Session

from app.children import find_setting

SETTING = "food_names"

# English singular, then how it is written in Ukrainian
_WORDS = {
    "apple": "яблуко яблука", "apricot": "абрикос абрикоси абрикоса", "avocado": "авокадо", "banana": "банан банани", "bean": "квасоля",
    "beef": "яловичина", "beet": "буряк буряки", "blueberry": "чорниця чорниці лохина", "bread": "хліб", "broccoli": "броколі", "buckwheat": "гречка",
    "butter": "масло", "cabbage": "капуста", "carrot": "морква", "cauliflower": "цвітна_капуста", "cheese": "сир", "cherry": "вишня вишні черешня черешні",
    "chicken": "курка курятина", "cottage_cheese": "творог", "cucumber": "огірок огірки", "egg": "яйце яйця", "fish": "риба", "grape": "виноград",
    "kefir": "кефір", "kiwi": "ківі", "lentil": "сочевиця", "mango": "манго", "meat": "м'ясо", "milk": "молоко", "oatmeal": "вівсянка", "omelette": "омлет",
    "onion": "цибуля", "orange": "апельсин апельсини", "pancake": "млинець млинці", "pasta": "макарони паста", "pea": "горох горошок", "peach": "персик персики",
    "pear": "груша груші", "pepper": "перець", "plum": "слива сливи", "porridge": "каша", "potato": "картопля", "pumpkin": "гарбуз", "raspberry": "малина",
    "rice": "рис", "salmon": "лосось", "soup": "суп", "spinach": "шпинат", "strawberry": "полуниця полуниці", "tomato": "помідор помідори томат томати",
    "turkey": "індичка", "watermelon": "кавун", "yogurt": "йогурт yoghurt", "courgette": "кабачок кабачки zucchini",
}
_KNOWN = {form.replace("_", " "): en.replace("_", " ") for en, forms in _WORDS.items() for form in forms.split()}


def _singular(word: str) -> str:
    if not word.isascii() or len(word) < 4 or word.endswith(("ss", "us", "is")):
        return word
    if word.endswith("ies"):
        return word[:-3] + "y"
    if word.endswith(("oes", "ches", "shes", "sses", "xes")):
        return word[:-2]
    return word[:-1] if word.endswith("s") else word


def likeness(name: str) -> str:
    """The same for names that probably mean the same food."""
    text = re.sub(r"\s+", " ", name.lower().replace("’", "'").replace("ʼ", "'")).strip()
    text = " ".join(_singular(_KNOWN.get(w, w)) for w in _KNOWN.get(text, text).split(" "))
    return _KNOWN.get(text, text)


def _stored(db: Session) -> dict:
    row = find_setting(db, SETTING)
    return {"same": {}, "different": [], **((row.value or {}) if row else {})}


def namer(db: Session):
    """A function from a name as written to the one it is counted under."""
    same = _stored(db)["same"]
    return lambda name: same[name.lower()]["as"] if name.lower() in same else name


def merged(db: Session) -> list[dict]:
    return sorted(_stored(db)["same"].values(), key=lambda x: (x["as"].lower(), x["name"].lower()))


def merge(db: Session, name: str, same_as: str) -> dict | None:
    """The new setting, or None if the two are one already."""
    value = _stored(db)
    same = dict(value["same"])
    target = same[same_as.lower()]["as"] if same_as.lower() in same else same_as
    if target.lower() == name.lower():
        return None
    for key, x in same.items():
        if x["as"].lower() == name.lower():
            same[key] = {**x, "as": target}
    same[name.lower()] = {"name": name, "as": target}
    return {**value, "same": same}


def split(db: Session, name: str) -> dict:
    value = _stored(db)
    return {**value, "same": {k: x for k, x in value["same"].items() if k != name.lower()}}


def keep_apart(db: Session, a: str, b: str) -> dict:
    value = _stored(db)
    pair = sorted((a.lower(), b.lower()))
    return {**value, "different": [p for p in value["different"] if p != pair] + [pair]}


def probably_same(db: Session, names: list[str]) -> list[dict]:
    """`names`: the most used ones first, which are kept."""
    apart = [set(p) for p in _stored(db)["different"]]
    first: dict[str, str] = {}
    out = []
    for name in names:
        other = first.setdefault(likeness(name), name)
        if other != name and {other.lower(), name.lower()} not in apart:
            out.append({"name": name, "as": other})
    return out
