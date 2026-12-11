"""
Ingredient & personal risk checks.

- decode_additives()   turns "INS 211" into "Sodium Benzoate — preservative" using additives_db.json
- detect_allergens()   finds the 10 common allergen groups in the ingredient list
- detect_diet()        veg / non-veg (egg, gelatin, fish ...) / vegan
- build_warnings()     the short "Watch out" list: high sugar/salt/fat + clashes with the user's profile

"Dose-aware" means we judge sugar, salt and fat by HOW MUCH is in 100 g, not just
because the word appears in the ingredient list.
"""
import json
import re
from pathlib import Path

from app.services.compliance_service import extract_ins_codes, has_phrase

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
with open(DATA_DIR / "additives_db.json", encoding="utf-8") as f:
    ADDITIVES = {a["insCode"].lower(): a for a in json.load(f)}
with open(DATA_DIR / "ingredients_db.json", encoding="utf-8") as f:
    ING = json.load(f)

ALLERGENS = ING["allergenKeywords"]           # {"Milk / Dairy": ["milk", "whey", ...], ...}
NON_VEG = ING["nonVegKeywords"]
EGG_WORDS = ["egg", "eggs", "egg white", "egg yolk", "albumin"]
ANIMAL_NON_MEAT = ["milk", "cream", "butter", "cheese", "whey", "casein", "ghee", "curd", "paneer",
                   "honey", "lactose", "yogurt", "yoghurt", "milk solids", "milk powder"]

CONDITION_LABELS = {"diabetes": "diabetes / watching sugar", "high_bp": "high BP / watching salt",
                    "weight": "weight management", "heart": "heart health / watching saturated fat"}


def decode_additives(ingredients: list[str]) -> list[dict]:
    text = " ; ".join(ingredients).lower()
    found, seen = [], set()
    # 1) Additive codes: "INS 211", "E-160b", "Emulsifiers (322, 471)"
    for code in extract_ins_codes(ingredients):
        base = re.match(r"\d+", code).group()
        info = ADDITIVES.get(code) or ADDITIVES.get(base)
        key = info["insCode"].lower() if info else code
        if key not in seen:
            seen.add(key)
            found.append(_additive_entry(code, info))
    # 2) Additives written by name only, e.g. "Sodium Benzoate"
    for code, info in ADDITIVES.items():
        if code not in seen and has_phrase(text, info["commonName"].lower().split(" (")[0]):
            seen.add(code)
            found.append(_additive_entry(code, info))
    order = {"high": 0, "medium": 1, "low": 2, "unknown": 3}
    return sorted(found, key=lambda a: order[a["risk"]])


def _additive_entry(code: str, info: dict | None) -> dict:
    if not info:
        return {"code": f"INS {code}", "name": "Food additive", "function": "Permitted additive (not in our database yet)", "risk": "unknown", "note": ""}
    risk = {"HIGH": "high", "MODERATE": "medium", "LOW": "low"}.get(info.get("riskLevel", ""), "unknown")
    return {"code": f"INS {info['insCode']}", "name": info["commonName"], "function": info.get("category", ""),
            "risk": risk, "note": info.get("notes", "")}


def detect_allergens(ingredients: list[str], declared: list[str] | None = None) -> list[str]:
    text = " ; ".join(ingredients).lower()
    found = [group for group, words in ALLERGENS.items() if any(has_phrase(text, w) for w in words)]
    for d in declared or []:
        name = str(d).replace("en:", "").strip().lower()
        for group in ALLERGENS:
            if name and (name in group.lower() or any(w in name for w in ALLERGENS[group])) and group not in found:
                found.append(group)
    return found


def detect_diet(ingredients: list[str], marker: str | None = None) -> str:
    """Returns 'non-veg', 'egg', 'veg' or 'unknown'. The brown non-veg symbol printed on the pack wins.
    We never claim 'vegan' — hidden dairy (e.g. in a 'masala mix') can't be ruled out from a label."""
    text = " ; ".join(ingredients).lower()
    if marker in ("non-veg", "nonveg", "non_vegetarian"):
        return "non-veg"
    if any(has_phrase(text, w) for w in NON_VEG if w not in EGG_WORDS):
        return "non-veg"
    if any(has_phrase(text, w) for w in EGG_WORDS):
        return "egg"
    if ingredients or marker in ("veg", "vegetarian"):
        return "veg"
    return "unknown"


def has_animal_products(ingredients: list[str]) -> bool:
    text = " ; ".join(ingredients).lower()
    return any(has_phrase(text, w) for w in ANIMAL_NON_MEAT)


def nutrient_warnings(n100: dict, is_liquid: bool, serving: dict | None = None) -> list[dict]:
    per = "100 ml" if is_liquid else "100 g"
    w = []
    sugar = n100.get("sugarsG")
    size = (serving or {}).get("value")
    if is_liquid and sugar is not None and 5 < sugar <= 11.25:
        if size:
            grams = round(sugar * float(size) / 100)
            w.append({"level": "medium", "title": "Sugary drink",
                      "detail": f"One {float(size):g} ml serving has about {grams} g sugar ({round(grams / 4)} teaspoons)."})
        else:
            w.append({"level": "medium", "title": "Sugary drink", "detail": f"{sugar:g} g sugar per 100 ml."})
    sugar, sodium, sat, fat, trans = (n100.get(k) for k in ("sugarsG", "sodiumMg", "saturatedFatG", "fatG", "transFatG"))
    sugar_high, sodium_high, sat_high, fat_high = (11.25, 300, 2.5, 8.75) if is_liquid else (22.5, 600, 5, 17.5)
    if sugar is not None and sugar > sugar_high:
        w.append({"level": "high", "title": "High in sugar", "detail": f"{sugar:g} g per {per} (about {round(sugar / 4)} teaspoons)."})
    if sodium is not None and sodium > sodium_high:
        w.append({"level": "high", "title": "High in salt", "detail": f"{sodium:g} mg sodium per {per}. Adults should stay under 2,000 mg a day."})
    if sat is not None and sat > sat_high:
        w.append({"level": "high", "title": "High in saturated fat", "detail": f"{sat:g} g per {per}."})
    elif fat is not None and fat > fat_high:
        w.append({"level": "medium", "title": "High in fat", "detail": f"{fat:g} g per {per}."})
    if trans is not None and trans > 0.2:
        w.append({"level": "high", "title": "Contains trans fat", "detail": f"{trans:g} g per {per}. Best avoided."})
    return w


def personal_warnings(user: dict, ingredients: list[str], allergens: list[str], diet: str,
                      n100: dict, is_liquid: bool) -> list[dict]:
    """Clashes between this product and the logged-in user's profile."""
    w = []
    text = " ; ".join(ingredients).lower()

    for allergy in user.get("allergies", []):
        a = allergy.lower().strip()
        hits = [g for g in allergens if a in g.lower()] or ([a] if a and has_phrase(text, a) else [])
        if hits:
            w.append({"level": "critical", "title": f"Contains {allergy} — you're allergic",
                      "detail": f"Matched: {', '.join(hits)}. Don't eat this."})

    diet_pref = user.get("diet_type", "any")
    if diet_pref in ("vegetarian", "eggetarian", "vegan") and diet == "non-veg":
        w.append({"level": "critical", "title": "Not vegetarian", "detail": "The ingredients include meat, fish or gelatin."})
    elif diet_pref == "vegetarian" and diet == "egg":
        w.append({"level": "critical", "title": "Contains egg", "detail": "You've set your diet as vegetarian (no egg)."})
    elif diet_pref == "vegan" and (diet == "egg" or has_animal_products(ingredients)):
        w.append({"level": "critical", "title": "Not vegan", "detail": "Contains milk, egg or honey."})

    for item in user.get("avoid_ingredients", []):
        if item and has_phrase(text, item.lower().strip()):
            w.append({"level": "high", "title": f"Contains {item}", "detail": "It's on your 'avoid' list."})

    conditions = user.get("conditions", [])
    sugar, sodium, sat, energy = (n100.get(k) for k in ("sugarsG", "sodiumMg", "saturatedFatG", "energyKcal"))
    if "diabetes" in conditions and sugar is not None and sugar > (2.5 if is_liquid else 5):
        w.append({"level": "high", "title": "Not ideal for diabetes", "detail": f"{sugar:g} g sugar per 100 — pick options under 5 g."})
    if "high_bp" in conditions and sodium is not None and sodium > 120:
        w.append({"level": "high", "title": "Not ideal for high BP", "detail": f"{sodium:g} mg sodium per 100 — low-salt foods have under 120 mg."})
    if "heart" in conditions and sat is not None and sat > (0.75 if is_liquid else 1.5):
        w.append({"level": "medium", "title": "Watch the saturated fat", "detail": f"{sat:g} g per 100."})
    if "weight" in conditions and energy is not None and energy > (60 if is_liquid else 400):
        w.append({"level": "medium", "title": "Calorie-dense", "detail": f"{energy:g} kcal per 100 — keep portions small."})
    return w
