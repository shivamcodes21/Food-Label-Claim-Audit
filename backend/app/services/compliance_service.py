"""
FSSAI claim checker (the "rule engine").

For every claim printed on the pack ("No Added Sugar", "High Protein", "100% Natural" ...)
we find the matching FSSAI rule and test it against the label's numbers and ingredients.

This part is deterministic: the same label always gives the same answer, and every
answer comes with the reason and the regulation it is based on.
AI is NOT used to decide whether a claim passes.

Result status values
  verified    the label's own numbers/ingredients support the claim
  misleading  the label's own numbers/ingredients contradict the claim
  unverified  can't be confirmed from a label (needs a lab test, certificate, or missing data)
  marketing   a slogan, not a nutrition/health claim ("Desh ka Namak") — nothing to check
"""
import json
import re
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

with open(DATA_DIR / "fssai_rules.json", encoding="utf-8") as f:
    RULES = {r["claimType"]: r for r in json.load(f)}
with open(DATA_DIR / "ingredients_db.json", encoding="utf-8") as f:
    ING = json.load(f)
with open(DATA_DIR / "additives_db.json", encoding="utf-8") as f:
    ADDITIVE_NAMES = {a["insCode"].lower(): a["commonName"].split(" (")[0] for a in json.load(f)}

SUGAR_WORDS = [s for s in ING["sugarSynonyms"] if s != "lactose"]   # lactose occurs naturally in milk
ARTIFICIAL_COLOURS = [c for c in ING["artificialColorings"] if not c.startswith("ins")]
ARTIFICIAL_SWEETENERS = [s for s in ING["artificialSweeteners"] if not s.startswith("ins")]
PRESERVATIVES = [p for p in ING["preservativesOfConcern"] if not p.startswith("ins")]
ARTIFICIAL_COLOUR_INS = {"102", "104", "110", "122", "123", "124", "127", "129", "131", "132", "133", "142", "143", "151", "155"}
SWEETENER_INS = {"950", "951", "952", "954", "955", "961", "962"}
PRESERVATIVE_INS = {str(n) for n in range(200, 300)} | {"319", "320", "321"}
GLUTEN_WORDS = ["wheat", "maida", "atta", "semolina", "suji", "rava", "barley", "rye", "gluten", "malt"]
# If a claim mentions none of these, it is treated as a slogan
HEALTH_WORDS = ["sugar", "fat", "protein", "fibre", "fiber", "vitamin", "mineral", "iron", "calcium", "zinc",
                "iodine", "natural", "organic", "healthy", "health", "immun", "calorie", "salt", "sodium",
                "cholesterol", "gluten", "preservative", "artificial", "colour", "color", "flavour", "flavor",
                "pure", "real", "nutri", "energy", "diet", "light", "lite", "whole grain", "wholegrain", "heart"]

VEG_REF = "FSSAI Labelling and Display Regulations 2020 — veg / non-veg symbol"
INS_PATTERN = re.compile(r"\b(?:ins|e)\s*-?\s*(\d{3,4})", re.IGNORECASE)


def _ins_name(code: str) -> str:
    """'102' -> 'Tartrazine' (falls back to 'INS 102' if the additive isn't in our database)."""
    return ADDITIVE_NAMES.get(code, f"INS {code}")


def has_phrase(text: str, phrase: str) -> bool:
    """Whole-word match that also accepts plurals: 'peanut' matches 'Peanuts (12%)' but 'egg' doesn't match 'eggplant'."""
    return re.search(r"(?<![a-z])" + re.escape(phrase) + r"(?:e?s)?(?![a-z])", text) is not None


def find_words(text: str, words: list[str]) -> list[str]:
    return [w for w in words if has_phrase(text, w)]


ADDITIVE_FUNCTION_WORDS = ("emulsifier", "stabiliser", "stabilizer", "raising agent", "preservative", "colour", "color",
                           "acidity regulator", "antioxidant", "thickener", "flavour enhancer", "flavor enhancer",
                           "dough conditioner", "anti-caking", "anticaking", "sweetener", "humectant", "firming agent",
                           "improver", "glazing agent", "gelling agent", "class ii")
_CODE = r"(\d{3,4})\s*([a-d])?(?:\s*\(?[ivx]+\)?)?"
_PREFIXED = re.compile(r"\b(?:ins|e)\s*-?\s*" + _CODE + r"(?![a-z0-9%])", re.IGNORECASE)
_BARE = re.compile(r"(?<![\d.])" + _CODE + r"(?![a-z0-9%.])", re.IGNORECASE)


def extract_ins_codes(ingredients: list[str]) -> list[str]:
    """Additive codes like 'INS 211', 'E-160b', or bare numbers in 'Emulsifiers (322, 471)'.
    Bare numbers only count when the item names an additive function, so '12%' or '2023' are ignored."""
    codes = []
    for item in ingredients:
        low = item.lower()
        pattern = _BARE if any(w in low for w in ADDITIVE_FUNCTION_WORDS) else _PREFIXED
        for base, letter in pattern.findall(low):
            if 100 <= int(base) <= 1600:
                codes.append(base + (letter or ""))
    return list(dict.fromkeys(codes))


def ins_codes(ingredients_or_text) -> set[str]:
    """Base codes only ('160b' -> '160'), used for range checks such as 'preservatives are INS 200–299'."""
    items = ingredients_or_text if isinstance(ingredients_or_text, list) else [ingredients_or_text]
    return {re.match(r"\d+", c).group() for c in extract_ins_codes(items)}


def _result(claim, status, plain, detail, rule_type=None, reference=None):
    rule = RULES.get(rule_type, {}) if rule_type else {}
    return {
        "claim": claim,
        "status": status,
        "plain": plain,                       # one short sentence for shoppers
        "detail": detail,                     # the evidence, for the curious / for the viva
        "ruleId": rule.get("ruleId"),
        "reference": reference or rule.get("regulatoryReference"),
    }


def _threshold(rule_type: str, key_solid: str, key_liquid: str, is_liquid: bool, default: float) -> float:
    rule = RULES.get(rule_type, {})
    return float(rule.get(key_liquid if is_liquid else key_solid, default))


def _number_check(claim, rule_type, value, limit, unit_name, nutrient, is_liquid, must_be="max"):
    per = "100 ml" if is_liquid else "100 g"
    if value is None:
        return _result(claim, "unverified", f"Can't check — {nutrient} isn't shown on the label.",
                       f"FSSAI needs {nutrient} per {per} to check this claim.", rule_type)
    ok = value <= limit if must_be == "max" else value >= limit
    sign = "≤" if must_be == "max" else "≥"
    detail = f"Label: {value:g} {unit_name} {nutrient} per {per}. FSSAI requires {sign} {limit:g} {unit_name}."
    if ok:
        return _result(claim, "verified", f"True — {value:g} {unit_name} {nutrient} per {per} meets the FSSAI limit.", detail, rule_type)
    return _result(claim, "misleading", f"Not true — {value:g} {unit_name} {nutrient} per {per} "
                   f"{'is over' if must_be == 'max' else 'is below'} the FSSAI limit of {limit:g} {unit_name}.",
                   detail, rule_type)


def check_claim(claim: str, ingredients: list[str], n100: dict, is_liquid: bool) -> dict:
    c = claim.lower().strip()
    ing_text = " ; ".join(ingredients).lower()
    codes = ins_codes(ingredients)
    no_ingredients = not ingredients

    # ── Sugar ──
    if any(has_phrase(c, p) for p in ["no added sugar", "no added sugars", "without added sugar", "zero added sugar", "no sugar added"]):
        found = find_words(ing_text, SUGAR_WORDS)
        added = n100.get("addedSugarsG")
        if found or (added is not None and added > 0.5):
            why = f"Ingredients include {', '.join(found[:3])}." if found else f"Label shows {added:g} g added sugar per 100."
            return _result(claim, "misleading", f"Not true — {why}", why + " FSSAI allows no added sugars of any kind.", "NO_ADDED_SUGAR")
        if no_ingredients and added is None:
            return _result(claim, "unverified", "Can't check — the ingredient list wasn't readable.",
                           "Need the ingredient list to look for hidden sugars.", "NO_ADDED_SUGAR")
        return _result(claim, "verified", "True — no added sugar found in the ingredients.",
                       "Checked the ingredients against 30+ names for sugar (glucose, jaggery, honey, syrups...).", "NO_ADDED_SUGAR")

    if any(has_phrase(c, p) for p in ["sugar free", "sugar-free", "zero sugar", "no sugar"]):
        limit = _threshold("SUGAR_FREE", "maxTotalSugarPer100g", "maxTotalSugarPer100ml", is_liquid, 0.5)
        return _number_check(claim, "SUGAR_FREE", n100.get("sugarsG"), limit, "g", "sugar", is_liquid)

    if any(has_phrase(c, p) for p in ["low sugar", "reduced sugar", "less sugar"]):
        limit = _threshold("LOW_SUGAR", "maxTotalSugarPer100g", "maxTotalSugarPer100ml", is_liquid, 5.0)
        return _number_check(claim, "LOW_SUGAR", n100.get("sugarsG"), limit, "g", "sugar", is_liquid)

    # ── Protein / fibre ──
    if "protein" in c and any(w in c for w in ["high", "rich", "source", "packed", "loaded"]):
        limit = _threshold("HIGH_PROTEIN", "minProteinPer100g", "minProteinPer100ml", is_liquid, 12.0)
        return _number_check(claim, "HIGH_PROTEIN", n100.get("proteinG"), limit, "g", "protein", is_liquid, "min")

    if ("fibre" in c or "fiber" in c) and any(w in c for w in ["high", "rich", "source", "good"]):
        limit = _threshold("HIGH_FIBRE", "minFibrePer100g", "minFibrePer100ml", is_liquid, 6.0)
        return _number_check(claim, "HIGH_FIBRE", n100.get("fibreG"), limit, "g", "fibre", is_liquid, "min")

    # ── Fat ──
    if any(has_phrase(c, p) for p in ["fat free", "fat-free", "zero fat", "0% fat", "no fat"]):
        limit = _threshold("FAT_FREE", "maxFatPer100g", "maxFatPer100ml", is_liquid, 0.5)
        return _number_check(claim, "FAT_FREE", n100.get("fatG"), limit, "g", "fat", is_liquid)

    if any(has_phrase(c, p) for p in ["low fat", "reduced fat", "less fat", "lite", "light"]):
        limit = _threshold("LOW_FAT", "maxFatPer100g", "maxFatPer100ml", is_liquid, 3.0)
        return _number_check(claim, "LOW_FAT", n100.get("fatG"), limit, "g", "fat", is_liquid)

    # ── Salt ──
    if any(has_phrase(c, p) for p in ["low sodium", "low salt", "reduced salt", "reduced sodium", "less salt", "no added salt"]):
        limit = _threshold("LOW_SODIUM", "maxSodiumPer100g", "maxSodiumPer100ml", is_liquid, 120.0)
        return _number_check(claim, "LOW_SODIUM", n100.get("sodiumMg"), limit, "mg", "sodium", is_liquid)

    # ── Calories ──
    if any(has_phrase(c, p) for p in ["low calorie", "low calories", "low energy", "reduced calorie",
                                       "zero calorie", "zero calories", "no calories", "diet"]):
        limit = _threshold("LOW_CALORIE", "maxEnergyPer100g", "maxEnergyPer100ml", is_liquid, 40.0)
        return _number_check(claim, "LOW_CALORIE", n100.get("energyKcal"), limit, "kcal", "energy", is_liquid)

    # ── Natural / no artificial / no preservatives ──
    wants_colour = any(w in c for w in ["colour", "color"])
    wants_flavour = "flavour" in c or "flavor" in c
    wants_pres = "preservative" in c
    is_natural = any(has_phrase(c, p) for p in ["natural", "100% natural", "all natural", "real fruit", "real mango",
                                                 "made with real", "no artificial", "nothing artificial", "no chemicals"])
    if wants_colour or wants_flavour or wants_pres or is_natural:
        if no_ingredients:
            return _result(claim, "unverified", "Can't check — the ingredient list wasn't readable.",
                           "Need the ingredient list to look for artificial additives.", "NATURAL_100")
        problems = []   # (kind, name) pairs, e.g. ("artificial colour", "Tartrazine")
        check_all = is_natural and not (wants_colour or wants_flavour or wants_pres)
        if wants_colour or check_all:
            problems += [("artificial colour", w.title()) for w in find_words(ing_text, ARTIFICIAL_COLOURS)]
            problems += [("artificial colour", _ins_name(x)) for x in sorted(codes & ARTIFICIAL_COLOUR_INS)]
        if wants_flavour or check_all:
            if "artificial" in ing_text and ("flavour" in ing_text or "flavor" in ing_text):
                problems.append(("artificial flavour", ""))
            if "nature identical" in ing_text:
                problems.append(("lab-made flavour", "nature-identical"))
        if wants_pres or check_all:
            problems += [("preservative", w.title()) for w in find_words(ing_text, PRESERVATIVES)]
            problems += [("preservative", _ins_name(x)) for x in sorted(codes & PRESERVATIVE_INS)]
        if check_all:
            problems += [("artificial sweetener", w.title()) for w in find_words(ing_text, ARTIFICIAL_SWEETENERS)]
            problems += [("artificial sweetener", _ins_name(x)) for x in sorted(codes & SWEETENER_INS)]
        seen_names, unique = set(), []
        for kind, name in problems:          # "tartrazine" and "INS 102" are the same thing — list it once
            if name.lower() not in seen_names or not name:
                seen_names.add(name.lower())
                unique.append(f"{kind} ({name})" if name else kind)
        problems = unique
        problems = list(dict.fromkeys(problems))   # remove duplicates, keep order
        if problems:
            return _result(claim, "misleading", f"Not true — contains {', '.join(problems[:2])}.",
                           "Found in ingredients: " + ", ".join(problems) + ".", "NATURAL_100")
        if check_all:
            return _result(claim, "unverified", "Probably fine — no artificial additives listed, but 'natural' can't be fully proven from a label.",
                           "No artificial colours, flavours, sweeteners or preservatives in the ingredient list.", "NATURAL_100")
        return _result(claim, "verified", "True — none listed in the ingredients.",
                       "Checked the ingredient list and INS codes.", "NATURAL_100")

    # ── Vegetarian / vegan ──
    if any(has_phrase(c, p) for p in ["vegetarian", "100% veg", "pure veg", "vegan", "plant based", "plant-based"]):
        from app.services.risk_service import detect_diet, has_animal_products   # local import avoids a cycle
        if no_ingredients:
            return _result(claim, "unverified", "Can't check — the ingredient list wasn't readable.", "", reference=VEG_REF)
        diet = detect_diet(ingredients)
        vegan_claim = any(has_phrase(c, p) for p in ["vegan", "plant based", "plant-based"])
        if diet == "non-veg" or (vegan_claim and (diet == "egg" or has_animal_products(ingredients))):
            return _result(claim, "misleading", "Not true — the ingredients include animal products.",
                           "Found meat, fish, egg, gelatin" + (" or dairy/honey." if vegan_claim else "."), reference=VEG_REF)
        return _result(claim, "verified", "True — no meat, fish" + (", egg or dairy" if vegan_claim else " or egg") + " in the ingredients.",
                       "Checked the ingredient list against animal-derived ingredients (including gelatin).", reference=VEG_REF)

    # ── Gluten free ──
    if any(has_phrase(c, p) for p in ["gluten free", "gluten-free", "no gluten"]):
        found = find_words(ing_text, GLUTEN_WORDS)
        if found:
            return _result(claim, "misleading", f"Not true — contains {', '.join(found[:2])}.",
                           f"Gluten sources in ingredients: {', '.join(found)}.",
                           reference="FSSAI Food Safety and Standards (Labelling and Display) Regulations 2020 — gluten-free foods")
        return _result(claim, "unverified", "Likely fine — no gluten grains listed. A lab test is needed to prove it.",
                       "FSSAI 'gluten free' means under 20 mg/kg gluten, which only a lab test can confirm.",
                       reference="FSSAI Food Safety and Standards (Labelling and Display) Regulations 2020 — gluten-free foods")

    # ── Claims that need documents, not a label ──
    if any(w in c for w in ["vitamin", "mineral", "iron", "calcium", "zinc", "iodine", "iodised", "iodized", "fortified", "enriched"]):
        return _result(claim, "unverified", "Can't confirm from the label — vitamin and mineral amounts are rarely printed in full.",
                       "FSSAI: 'source of' needs ≥15% and 'rich in' needs ≥30% of the daily value per 100 g.", "VITAMIN_CLAIM")
    if any(w in c for w in ["organic", "jaivik", "npop"]):
        return _result(claim, "unverified", "Look for the Jaivik Bharat / India Organic logo — that's what proves it.",
                       "Organic claims need certification (NPOP / PGS-India); a photo can't verify the certificate.", "ORGANIC")
    if "immun" in c:
        return _result(claim, "unverified", "Be careful — FSSAI doesn't allow vague 'boosts immunity' claims.",
                       "Only specific, approved nutrient-function claims are allowed (e.g. 'Vitamin C supports normal immune function').", "IMMUNITY_CLAIM")

    # ── Anything else ──
    if any(w in c for w in HEALTH_WORDS):
        return _result(claim, "unverified", "No FSSAI rule in our database covers this claim yet.",
                       "Claim not matched to a rule. It may need a manual check against the FSSAI regulations.",
                       reference="FSSAI (Advertising & Claims) Regulations 2018")
    return _result(claim, "marketing", "Just a slogan — not a health or nutrition claim.",
                   "Brand slogans and descriptions aren't regulated as nutrition claims.")


def check_all_claims(claims: list[str], ingredients: list[str], n100: dict, is_liquid: bool) -> list[dict]:
    seen, results = set(), []
    for claim in claims or []:
        claim = str(claim).strip()
        if claim and claim.lower() not in seen:
            seen.add(claim.lower())
            results.append(check_claim(claim, ingredients or [], n100, is_liquid))
    order = {"misleading": 0, "unverified": 1, "verified": 2, "marketing": 3}
    return sorted(results, key=lambda r: order[r["status"]])


def list_rules() -> list[dict]:
    return [
        {"ruleId": r["ruleId"], "claimType": r["claimType"], "title": r["claimTitle"],
         "reference": r["regulatoryReference"], "description": r.get("description", "")}
        for r in RULES.values() if r.get("status", "active") == "active"
    ]
