"""
Reads label photos with an AI vision model (Gemini API by default) and returns structured product data.

The AI is only asked to COPY what is printed (name, ingredients, nutrition table, claims).
It is told never to guess. The judging (are the claims true? is it healthy?) is done
afterwards by our own rule engine, not by the AI.

Some models accept only one image per request, so each photo is read separately (in parallel)
and the results are merged (front of pack + back of pack + nutrition table ...).
"""
import asyncio
import base64
import logging

from app.services import llm_client
from app.services.nutrition_service import NUTRIENT_KEYS, clean_nutrition, clean_number, to_per_100

logger = logging.getLogger("auditor.vision")

class LabelUnreadable(Exception):
    """The AI replied, but not with usable label data."""


PROMPT = """You are reading a photo of a packaged food label sold in India.
Copy ONLY what is printed. Never guess or invent values. Use null for anything you cannot read.

Return ONLY this JSON (no markdown, no explanation):
{
  "isFoodPackage": true,
  "notFoodReason": null,
  "productName": null,
  "brand": null,
  "barcodeDigits": null,
  "servingSize": {"value": null, "unit": "g"},
  "isLiquid": null,
  "nutritionBasis": null,
  "nutrition": {"energyKcal": null, "proteinG": null, "carbsG": null, "sugarsG": null, "addedSugarsG": null,
                "fatG": null, "saturatedFatG": null, "transFatG": null, "fibreG": null, "sodiumMg": null},
  "ingredients": [],
  "claims": [],
  "vegMark": null
}

Rules:
- isFoodPackage: false only if the photo is clearly not food or food packaging; then explain in notFoodReason.
- barcodeDigits: the digits printed under a barcode, only if clearly readable.
- nutritionBasis: "per100" if you copied a "per 100 g / 100 ml" column (prefer it when present), else "perServing".
- servingSize: the serving size printed on the nutrition table, unit "g" or "ml".
- isLiquid: true for drinks (values per 100 ml).
- energyKcal in kcal (if only kJ is printed, divide by 4.184). sodiumMg in mg (if only salt in g is printed, sodium mg = salt g × 400).
- ingredients: one item per ingredient as printed, keep INS/E numbers, e.g. "Sodium Benzoate (INS 211)".
- claims: marketing or health claims printed on the pack, e.g. "No Added Sugar", "High Protein", "100% Natural".
- vegMark: "veg" for the green dot symbol, "non-veg" for the brown/red symbol, else null."""


async def read_one(jpeg: bytes) -> dict:
    b64 = base64.b64encode(jpeg).decode()
    messages = [{"role": "user", "content": [
        {"type": "text", "text": PROMPT},
        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
    ]}]
    answer = await llm_client.chat(messages, vision=True, max_tokens=1500, temperature=0.0)
    return llm_client.parse_json(answer)


def _str_list(value) -> list[str]:
    if isinstance(value, str):
        value = [v for v in value.split(",")]
    return [str(v).strip() for v in (value or []) if str(v).strip() and str(v).strip().lower() != "null"]


def merge_readings(readings: list[dict]) -> dict:
    """Combine the AI readings of several photos of the same pack into one product."""
    product = {"name": None, "brand": None, "barcode": None, "servingSize": None, "isLiquid": False,
               "nutrition100": {k: None for k in NUTRIENT_KEYS}, "ingredients": [], "claims": [],
               "allergens": [], "vegMark": None}
    food_seen, reasons = False, []

    for r in readings:
        if r.get("isFoodPackage") is False:
            reasons.append(r.get("notFoodReason") or "This doesn't look like a food label.")
            continue
        food_seen = True
        product["name"] = product["name"] or (r.get("productName") or None)
        product["brand"] = product["brand"] or (r.get("brand") or None)
        product["barcode"] = product["barcode"] or (r.get("barcodeDigits") or None)
        product["vegMark"] = product["vegMark"] or r.get("vegMark")
        if r.get("isLiquid"):
            product["isLiquid"] = True

        serving = r.get("servingSize") or {}
        size = clean_number(serving.get("value"))
        if size and not product["servingSize"]:
            unit = "ml" if str(serving.get("unit", "")).lower().startswith("m") else "g"
            product["servingSize"] = {"value": size, "unit": unit}
            if unit == "ml":
                product["isLiquid"] = True

        raw = clean_nutrition(r.get("nutrition"))
        if any(v is not None for v in raw.values()):
            if r.get("nutritionBasis") == "perServing" and size:
                raw = to_per_100(raw, {"value": size})
            for k, v in raw.items():
                if product["nutrition100"][k] is None and v is not None:
                    product["nutrition100"][k] = v

        product["ingredients"] += _str_list(r.get("ingredients"))
        product["claims"] += _str_list(r.get("claims"))

    product["ingredients"] = list(dict.fromkeys(product["ingredients"]))
    product["claims"] = list(dict.fromkeys(product["claims"]))
    product["isFood"] = food_seen
    product["notFoodReason"] = None if food_seen else (reasons[0] if reasons else "No food label found in the photos.")
    return product


async def read_label_photos(jpegs: list[bytes]) -> dict:
    """Raises llm_client.AIUnavailable if the AI can't be reached at all."""
    results = await asyncio.gather(*(read_one(j) for j in jpegs), return_exceptions=True)  # photos read in parallel
    readings, errors = [], []
    for res in results:
        if isinstance(res, llm_client.AIUnavailable):
            errors.append(str(res))
        elif isinstance(res, Exception):   # bad JSON from the model, etc. — skip this photo
            logger.warning("Could not read one photo: %s", res)
            errors.append(str(res))
        else:
            readings.append(res)
    if not readings:
        if any(isinstance(r, llm_client.AIUnavailable) for r in results):
            raise llm_client.AIUnavailable("; ".join(errors[:1]))
        raise LabelUnreadable("The AI answered but its reading couldn't be understood.")
    return merge_readings(readings)
