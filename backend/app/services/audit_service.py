"""
THE AUDIT PIPELINE — one function, used by both the barcode scan and the label-photo scan.

    product dict  ──►  run_audit()  ──►  report dict (saved in the scans table, shown on the Result page)

Steps
  1. Nutrition per 100 g/ml + traffic-light levels           (nutrition_service)
  2. Check every claim against FSSAI rules                     (compliance_service)
  3. Decode additives, find allergens, veg/non-veg            (risk_service)
  4. Warnings: high sugar/salt/fat + clashes with the profile  (risk_service)
  5. Health score 0–100 (ML model), capped if a nutrient is "red" (high), minus points per misleading claim
  6. Verdict + healthier alternatives from our product database
  7. Quick take: a 3-line plain-language summary              (summary_service)
"""
import uuid

from app import database as db
from app.services import compliance_service, ml_service, nutrition_service, risk_service, summary_service

CLAIM_PENALTY = 8          # points removed per misleading claim
MAX_CLAIM_PENALTY = 24
RED_LIGHT_CAPS = {1: 60, 2: 40}   # 1 red traffic light -> max 60, 2 or more -> max 40 (can't be "Good choice")
SUGARY_DRINK_SUGAR = 5.0          # g per 100 ml; WHO advises limiting sugary drinks (juice included)
SUGARY_DRINK_CAP = 55
MIN_ALTERNATIVE_SCORE = 60
STAPLE_WORDS = ("salt", "sugar", "atta", "flour", "oil", "ghee", "spice", "masala powder", "vinegar", "baking")
SPREAD_WORDS = ("spread", "butter", "jam", "cheese", "mayonnaise", "ketchup", "sauce", "honey")

VERDICTS = {
    "good": "Good choice",
    "okay": "Okay in moderation",
    "poor": "Think twice",
    "unknown": "Not enough info",
    "avoid": "Not for you",
}


def verdict_for(score: int | None, critical_for_user: bool) -> dict:
    if critical_for_user:
        level = "avoid"
    elif score is None:
        level = "unknown"
    else:
        level = "good" if score >= 65 else "okay" if score >= 45 else "poor"
    return {"level": level, "label": VERDICTS[level]}


def normalise_product(product: dict) -> dict:
    """Make sure every field exists and has the right type, whatever the data source was."""
    p = dict(product)
    p["nutrition100"] = nutrition_service.clean_nutrition(p.get("nutrition100"))
    p["ingredients"] = [str(i) for i in (p.get("ingredients") or []) if str(i).strip()]
    p["claims"] = [str(c) for c in (p.get("claims") or []) if str(c).strip()]
    p["allergens"] = list(p.get("allergens") or [])
    p["isLiquid"] = bool(p.get("isLiquid"))
    for key in ("barcode", "name", "brand", "category", "imageUrl", "servingSize", "vegMark", "source"):
        p.setdefault(key, None)
    return p


def food_group(p: dict) -> str:
    """Rough group so we only suggest sensible swaps (a juice for a juice, not salt for Nutella)."""
    if p["isLiquid"]:
        return "drink"
    text = f"{p.get('category') or ''} {p.get('name') or ''}".lower()
    if any(w in text for w in SPREAD_WORDS):
        return "spread"
    if any(w in text for w in STAPLE_WORDS):
        return "staple"
    return "packaged food"


def compute_score(p: dict, claims: list[dict]) -> tuple[int | None, dict]:
    """Final score = ML health score -> red-light cap -> minus misleading-claim penalty."""
    n100 = p["nutrition100"]
    if not nutrition_service.has_enough_nutrition(n100):
        return None, {"health": None, "method": None, "redLights": 0, "cap": None, "claimPenalty": 0}
    health = ml_service.health_score(n100, p["isLiquid"])
    red = sum(row["level"] == "high" for row in nutrition_service.nutrient_levels(n100, p["isLiquid"]))
    caps = [RED_LIGHT_CAPS[min(red, 2)]] if red else []
    if p["isLiquid"] and (n100.get("sugarsG") or 0) > SUGARY_DRINK_SUGAR:
        caps.append(SUGARY_DRINK_CAP)
    cap = min(caps) if caps else None
    score = min(health["value"], cap) if cap else health["value"]
    penalty = min(MAX_CLAIM_PENALTY, CLAIM_PENALTY * sum(c["status"] == "misleading" for c in claims))
    return max(1, score - penalty), {"health": health["value"], "method": health["method"],
                                     "redLights": red, "cap": cap, "claimPenalty": penalty}


def product_score(p: dict) -> int | None:
    """Score of a product on its own (no user profile) — used for alternatives."""
    claims = compliance_service.check_all_claims(p["claims"], p["ingredients"], p["nutrition100"], p["isLiquid"])
    return compute_score(p, claims)[0]


def find_alternatives(p: dict, score: int | None, user: dict, limit: int = 3) -> list[dict]:
    """Healthier products from our database: same type (drink vs food), similar category, higher score, safe for the user."""
    group = food_group(p)
    if score is None or group == "staple":
        return []
    category_words = {w for w in (p.get("category") or "").lower().replace("/", " ").split() if len(w) > 3}
    options = []
    for other in db.list_products():
        other = normalise_product(other)
        if other["barcode"] == p.get("barcode") or food_group(other) != group:
            continue
        other_score = product_score(other)
        if other_score is None or other_score < max(score + 10, MIN_ALTERNATIVE_SCORE):
            continue
        allergens = risk_service.detect_allergens(other["ingredients"], other["allergens"])
        diet = risk_service.detect_diet(other["ingredients"], other.get("vegMark"))
        if any(w["level"] == "critical" for w in risk_service.personal_warnings(
                user, other["ingredients"], allergens, diet, other["nutrition100"], other["isLiquid"])):
            continue
        same_category = bool(category_words & set((other.get("category") or "").lower().replace("/", " ").split()))
        options.append((same_category, other_score, other))
    options.sort(key=lambda o: (o[0], o[1]), reverse=True)
    return [{"barcode": o["barcode"], "name": o["name"], "brand": o["brand"], "score": s, "imageUrl": o.get("imageUrl")}
            for _, s, o in options[:limit]]


async def run_audit(product: dict, user: dict, method: str, images: list[str] | None = None) -> dict:
    p = normalise_product(product)
    n100, liquid = p["nutrition100"], p["isLiquid"]

    # 1. Nutrition
    nutrition_rows = nutrition_service.nutrient_levels(n100, liquid)
    enough_nutrition = nutrition_service.has_enough_nutrition(n100)

    # 2. Claims
    claims = compliance_service.check_all_claims(p["claims"], p["ingredients"], n100, liquid)

    # 3. Ingredients
    additives = risk_service.decode_additives(p["ingredients"])
    allergens = risk_service.detect_allergens(p["ingredients"], p["allergens"])
    diet = risk_service.detect_diet(p["ingredients"], p.get("vegMark"))

    # 4. Warnings (personal ones first)
    warnings = risk_service.personal_warnings(user, p["ingredients"], allergens, diet, n100, liquid)
    warnings += risk_service.nutrient_warnings(n100, liquid, p.get("servingSize"))
    warnings += [{"level": "medium", "title": f"Contains {a['name']}",
                  "detail": f"{a['code']}, a {a['function'].lower()} our additive list rates as high concern."}
                 for a in additives if a["risk"] == "high"]

    # 5. Score
    score, breakdown = compute_score(p, claims)

    # 6. Verdict + alternatives
    critical = any(w["level"] == "critical" for w in warnings)
    verdict = verdict_for(score, critical)
    alternatives = find_alternatives(p, score, user)

    report = {
        "id": uuid.uuid4().hex[:12],
        "method": method,
        "createdAt": db.now_iso(),
        "product": {k: p.get(k) for k in ("barcode", "name", "brand", "category", "imageUrl", "servingSize",
                                          "isLiquid", "source", "sourceUrl")},
        "images": images or [],
        "score": score,
        "scoreBreakdown": breakdown,
        "verdict": verdict,
        "claims": claims,
        "claimsSummary": {s: sum(c["status"] == s for c in claims) for s in ("verified", "misleading", "unverified", "marketing")},
        "nutrition": nutrition_rows,
        "nutrition100": n100,
        "servingNote": nutrition_service.serving_note(n100, p.get("servingSize"), liquid),
        "warnings": warnings,
        "additives": additives,
        "allergens": allergens,
        "diet": diet,
        "ingredients": p["ingredients"],
        "alternatives": alternatives,
        "dataQuality": {
            "nutrition": enough_nutrition,
            "ingredients": bool(p["ingredients"]),
            "claims": bool(p["claims"]),
        },
    }
    report["quickTake"] = await summary_service.quick_take(report, user.get("language", "en"))
    return report
