"""
Finding a product from its barcode.

Order of lookup:
  1. Our own database (products table): demo products + everything looked up or scanned before
  2. Open Food Facts — a free, open, worldwide product database (needs internet)
     Whatever we find there is saved to our database, so the next lookup is instant and works offline.

All products are stored in one shape (the "product dict") used everywhere else:
  barcode, name, brand, category, imageUrl, servingSize{value,unit}, isLiquid,
  nutrition100{energyKcal, proteinG, ...  per 100 g/ml, None = unknown},
  ingredients[], claims[], allergens[], vegMark, source
"""
import json
import logging
import re
from pathlib import Path

import httpx

from app import database as db
from app.config import settings
from app.services.nutrition_service import NUTRIENT_KEYS, clean_number

logger = logging.getLogger("auditor.products")

SEED_FILE = Path(__file__).resolve().parent.parent / "data" / "products_seed.json"
OFF_URL = "https://world.openfoodfacts.org/api/v2/product/{code}.json"
OFF_FIELDS = ("product_name,product_name_en,brands,categories,image_front_url,image_front_small_url,"
              "ingredients_text_en,ingredients_text,nutriments,labels_tags,allergens_tags,quantity,"
              "serving_size,serving_quantity,product_quantity_unit")
OFF_HEADERS = {"User-Agent": "FoodLabelClaimsAuditor/3.0 (VIT Pune student project)"}

# Open Food Facts label tags that are real claims (others like "green-dot" are recycling marks etc.)
CLAIM_TAG_WORDS = ("sugar", "fat", "salt", "protein", "fibre", "fiber", "organic", "natural", "gluten",
                   "vegan", "vegetarian", "preservative", "colour", "color", "flavour", "flavor", "palm",
                   "vitamin", "calorie", "lactose", "gmo")


def seed_products() -> int:
    """Load the demo products into the database (runs on every startup; existing rows are updated)."""
    with open(SEED_FILE, encoding="utf-8") as f:
        products = json.load(f)
    for p in products:
        p.setdefault("vegMark", None)
        db.save_product(p)
    return len(products)


def split_ingredients(text: str) -> list[str]:
    """Split on commas that are NOT inside brackets: 'Salt, Spices (Chilli, Cumin)' -> 2 items."""
    items, depth, current = [], 0, ""
    for ch in text.replace("_", ""):
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        if ch in ",;" and depth == 0:
            items.append(current)
            current = ""
        else:
            current += ch
    items.append(current)
    return [re.sub(r"\s+", " ", i).strip(" .*") for i in items if i.strip(" .*")]


def from_open_food_facts(code: str, data: dict) -> dict:
    nm = data.get("nutriments") or {}
    unit = (data.get("product_quantity_unit") or "").lower()
    quantity = (data.get("quantity") or "").lower()
    is_liquid = unit == "ml" or bool(re.search(r"\d\s*(ml|l|cl)\b", quantity))

    energy = clean_number(nm.get("energy-kcal_100g"))
    if energy is None and clean_number(nm.get("energy_100g")) is not None:
        energy = round(clean_number(nm.get("energy_100g")) / 4.184, 1)      # kJ -> kcal
    sodium_g = clean_number(nm.get("sodium_100g"))
    if sodium_g is None and clean_number(nm.get("salt_100g")) is not None:
        sodium_g = clean_number(nm.get("salt_100g")) / 2.5
    n100 = {
        "energyKcal": energy,
        "proteinG": clean_number(nm.get("proteins_100g")),
        "carbsG": clean_number(nm.get("carbohydrates_100g")),
        "sugarsG": clean_number(nm.get("sugars_100g")),
        "addedSugarsG": clean_number(nm.get("added-sugars_100g")),
        "fatG": clean_number(nm.get("fat_100g")),
        "saturatedFatG": clean_number(nm.get("saturated-fat_100g")),
        "transFatG": clean_number(nm.get("trans-fat_100g")),
        "fibreG": clean_number(nm.get("fiber_100g")),
        "sodiumMg": round(sodium_g * 1000, 1) if sodium_g is not None else None,
    }
    tags = [t.split(":", 1)[-1] for t in data.get("labels_tags") or [] if isinstance(t, str)]
    claims = [t.replace("-", " ").title() for t in tags if any(w in t for w in CLAIM_TAG_WORDS)]
    serving = clean_number(data.get("serving_quantity"))
    ingredients_text = data.get("ingredients_text_en") or data.get("ingredients_text") or ""

    return {
        "barcode": code,
        "name": data.get("product_name_en") or data.get("product_name") or "Unnamed product",
        "brand": (data.get("brands") or "").split(",")[0].strip() or None,
        "category": (data.get("categories") or "").split(",")[0].strip(),
        "imageUrl": data.get("image_front_small_url") or data.get("image_front_url") or "",
        "servingSize": {"value": serving, "unit": "ml" if is_liquid else "g"} if serving else None,
        "isLiquid": is_liquid,
        "nutrition100": {k: n100.get(k) for k in NUTRIENT_KEYS},
        "ingredients": split_ingredients(ingredients_text) if ingredients_text else [],
        "claims": claims,
        "allergens": [t.split(":", 1)[-1].replace("-", " ").title() for t in data.get("allergens_tags") or []],
        "vegMark": None,
        "source": "Open Food Facts",
        "sourceUrl": f"https://world.openfoodfacts.org/product/{code}",
    }


async def lookup_open_food_facts(code: str) -> dict | None:
    if not settings.USE_OPENFOODFACTS:
        return None
    try:
        async with httpx.AsyncClient(timeout=8.0, headers=OFF_HEADERS) as client:
            res = await client.get(OFF_URL.format(code=code), params={"fields": OFF_FIELDS})
        if res.status_code != 200:
            return None
        body = res.json()
        if body.get("status") != 1 or not body.get("product"):
            return None
        return from_open_food_facts(code, body["product"])
    except (httpx.HTTPError, ValueError) as e:
        logger.warning("Open Food Facts lookup failed for %s: %s", code, e)
        return None


async def find_product(code: str) -> dict | None:
    product = db.get_product(code)
    if product:
        return product
    # Some scanners read a 12-digit UPC as a 13-digit EAN with a leading 0 (or the other way round)
    alt = code[1:] if len(code) == 13 and code.startswith("0") else ("0" + code if len(code) == 12 else None)
    if alt and (product := db.get_product(alt)):
        return product
    product = await lookup_open_food_facts(code)
    if product:
        db.save_product(product)
    return product


def save_scanned_label(product: dict) -> None:
    """When a user photographs a label that has a barcode, remember it for future barcode scans."""
    if product.get("barcode") and (product.get("ingredients") or any(v is not None for v in product["nutrition100"].values())):
        if not db.get_product(product["barcode"]):
            db.save_product({**product, "source": "Scanned label (read by AI)"})


def sample_products() -> list[dict]:
    """Products for the 'Try a sample barcode' buttons."""
    with open(SEED_FILE, encoding="utf-8") as f:
        return [{"barcode": p["barcode"], "name": p["name"], "brand": p["brand"]} for p in json.load(f)]
