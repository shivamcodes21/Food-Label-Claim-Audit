"""
Nutrition helpers.

1. to_per_100()       converts "per serving" values to "per 100 g / 100 ml", so products can be compared fairly.
2. nutrient_levels()  gives each nutrient a traffic-light level (low / medium / high).

Traffic-light limits come from the UK Food Standards Agency front-of-pack guidance,
a widely used public standard. Drinks have stricter limits than solid foods.
"""

NUTRIENT_KEYS = ["energyKcal", "proteinG", "carbsG", "sugarsG", "addedSugarsG",
                 "fatG", "saturatedFatG", "transFatG", "fibreG", "sodiumMg"]

LABELS = {
    "energyKcal": ("Energy", "kcal"),
    "proteinG": ("Protein", "g"),
    "carbsG": ("Carbohydrates", "g"),
    "sugarsG": ("Sugar", "g"),
    "addedSugarsG": ("Added sugar", "g"),
    "fatG": ("Fat", "g"),
    "saturatedFatG": ("Saturated fat", "g"),
    "transFatG": ("Trans fat", "g"),
    "fibreG": ("Fibre", "g"),
    "sodiumMg": ("Sodium", "mg"),
}

# (low_max, high_min) — "low" if value <= low_max, "high" if value > high_min
TRAFFIC_FOOD = {"fatG": (3, 17.5), "saturatedFatG": (1.5, 5), "sugarsG": (5, 22.5), "sodiumMg": (120, 600)}
TRAFFIC_DRINK = {"fatG": (1.5, 8.75), "saturatedFatG": (0.75, 2.5), "sugarsG": (2.5, 11.25), "sodiumMg": (120, 300)}
# Nutrients where MORE is better
GOOD_NUTRIENTS = {"proteinG": 12.0, "fibreG": 6.0}   # FSSAI "high in" thresholds per 100 g


def clean_number(value):
    """Turn '12.5 g', '12,5', None, 'NA' into a float or None."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if value >= 0 else None
    text = str(value).strip().lower().replace(",", ".")
    num = ""
    for ch in text:
        if ch.isdigit() or (ch == "." and "." not in num):
            num += ch
        elif num:
            break
    try:
        return float(num) if num else None
    except ValueError:
        return None


def clean_nutrition(raw: dict | None) -> dict:
    """Keep only known nutrient keys; values become float or None (None = not on the label)."""
    raw = raw or {}
    return {k: clean_number(raw.get(k)) for k in NUTRIENT_KEYS}


def to_per_100(nutrition: dict, serving_size: dict | None) -> dict:
    """Per-serving values -> per 100 g/ml.  Example: 7.5 g sugar in a 30 g serving = 25 g per 100 g."""
    size = clean_number((serving_size or {}).get("value")) or 100.0
    factor = 100.0 / size if size > 0 else 1.0
    return {k: (round(v * factor, 2) if v is not None else None) for k, v in clean_nutrition(nutrition).items()}


def has_enough_nutrition(n100: dict) -> bool:
    """We need at least 3 numbers (e.g. energy, sugar, fat) to judge a product."""
    return sum(1 for v in n100.values() if v is not None) >= 3


def nutrient_levels(n100: dict, is_liquid: bool) -> list[dict]:
    """Rows for the nutrition table shown to the user, each with a traffic-light level."""
    limits = TRAFFIC_DRINK if is_liquid else TRAFFIC_FOOD
    rows = []
    for key in NUTRIENT_KEYS:
        value = n100.get(key)
        if value is None:
            continue
        label, unit = LABELS[key]
        level = None
        if key in limits:
            low_max, high_min = limits[key]
            level = "low" if value <= low_max else "high" if value > high_min else "medium"
        elif key in GOOD_NUTRIENTS:
            level = "good" if value >= GOOD_NUTRIENTS[key] else None
        rows.append({"key": key, "label": label, "value": round(value, 1), "unit": unit, "level": level})
    return rows


def serving_note(n100: dict, serving_size: dict | None, is_liquid: bool) -> str | None:
    """Warn when a small serving size makes a sugary/salty product look harmless."""
    size = clean_number((serving_size or {}).get("value"))
    sugar = n100.get("sugarsG")
    if not size or size >= 50 or sugar is None:
        return None
    unit = "ml" if is_liquid else "g"
    per_serving = round(sugar * size / 100, 1)
    if sugar > 15:
        return (f"The pack's small serving ({size:g} {unit}) shows only {per_serving} g sugar, "
                f"but per 100 {unit} it is {sugar:g} g — about {round(sugar)}% sugar.")
    return None
