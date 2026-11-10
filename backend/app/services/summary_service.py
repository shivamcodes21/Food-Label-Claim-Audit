"""
The "Quick take": a 3-line summary at the top of every result, written for shoppers.

Step 1 always runs: rules_quick_take() builds the summary from the audit facts. No AI needed.
Step 2 runs if AI is available: the AI rewrites those same facts in friendlier words and in
the user's language (English / Hindi / Marathi). If the AI is slow or returns something odd,
we keep the step-1 version. So the summary can never contradict the rule engine.
"""
import asyncio
import json
import logging

from app.services import llm_client

logger = logging.getLogger("auditor.summary")

LANG_NAMES = {"en": "English", "hi": "Hindi", "mr": "Marathi"}

HEADLINES = {
    "good": "A good choice.",
    "okay": "Fine now and then.",
    "poor": "Best kept as an occasional treat.",
    "unknown": "Not enough nutrition info to judge this one.",
    "avoid": "Not for you.",
}


def rules_quick_take(report: dict) -> dict:
    verdict = report["verdict"]["level"]
    warnings = report["warnings"]
    misleading = [c for c in report["claims"] if c["status"] == "misleading"]
    critical = [w for w in warnings if w["level"] == "critical"]

    headline = HEADLINES[verdict]
    if critical:
        headline = f"Not for you — {critical[0]['title'].split(' — ')[0].lower()}."
    elif misleading:
        n = len(misleading)
        headline = f"{HEADLINES[verdict]} {n} claim{'s' if n > 1 else ''} on the pack {'don’t' if n > 1 else 'doesn’t'} hold up."

    points = []
    # Critical clashes are already in the headline and in a red banner, so the points cover the rest
    for w in [w for w in warnings if w["level"] != "critical"][:2]:
        points.append(f"{w['title']}: {w['detail']}")
    for c in misleading[:1]:
        points.append(f"“{c['claim']}” — {c['plain']}")
    nutrition = {row["key"]: row for row in report["nutrition"]}
    for key, label in (("proteinG", "protein"), ("fibreG", "fibre")):
        if len(points) < 3 and nutrition.get(key, {}).get("level") == "good":
            points.append(f"Good source of {label} ({nutrition[key]['value']} g per 100).")
    if not points and critical:
        points.append(critical[0]["detail"])
    elif not points:
        points.append("No major red flags in the nutrition or claims we could read.")

    alt = (report.get("alternatives") or [None])[0]
    if critical and alt:
        tip = f"Try {alt['name']} instead."
    elif critical:
        tip = "Look for a version without this ingredient."
    elif alt:
        tip = f"Healthier pick: {alt['name']} (score {alt['score']})."
    elif verdict in ("poor", "okay"):
        tip = "Keep portions small."
    else:
        tip = "Always check the ingredient list for your allergies."
    return {"headline": headline, "points": points[:3], "tip": tip, "by": "rules"}


def _facts_for_ai(report: dict) -> dict:
    p = report["product"]
    return {
        "product": f"{p.get('name') or 'Unknown'} ({p.get('brand') or 'unknown brand'})",
        "score": report["score"], "verdict": report["verdict"]["label"],
        "warnings": [f"{w['title']}: {w['detail']}" for w in report["warnings"][:4]],
        "claims": [f"{c['claim']} -> {c['status']}: {c['plain']}" for c in report["claims"][:4]],
        "nutritionPer100": {r["label"]: f"{r['value']} {r['unit']}" for r in report["nutrition"]},
        "healthierAlternative": (report.get("alternatives") or [{}])[0].get("name"),
    }


async def ai_quick_take(report: dict, language: str) -> dict | None:
    lang = LANG_NAMES.get(language, "English")
    prompt = f"""Write a very short summary of this food scan for a busy shopper in {lang}.
Use ONLY these facts. Do not add new numbers, health claims or advice that isn't supported by them.

FACTS:
{json.dumps(_facts_for_ai(report), ensure_ascii=False)}

Return ONLY JSON:
{{"headline": "max 10 words, plain verdict", "points": ["max 3 points, each max 15 words, most important first"], "tip": "one practical tip, max 12 words"}}
Simple everyday words. No jargon, no regulation names, no emojis."""
    try:
        answer = await asyncio.wait_for(
            llm_client.chat([{"role": "user", "content": prompt}], max_tokens=300, temperature=0.2), timeout=15)
        data = llm_client.parse_json(answer)
        points = [str(p).strip() for p in data.get("points", []) if str(p).strip()][:3]
        headline, tip = str(data.get("headline", "")).strip(), str(data.get("tip", "")).strip()
        if not headline or not points or len(headline) > 120 or any(len(p) > 200 for p in points):
            return None
        return {"headline": headline, "points": points, "tip": tip[:140], "by": "ai"}
    except (llm_client.AIUnavailable, asyncio.TimeoutError, ValueError, json.JSONDecodeError) as e:
        logger.info("AI quick take skipped: %s", e)
        return None


async def quick_take(report: dict, language: str = "en") -> dict:
    return await ai_quick_take(report, language) or rules_quick_take(report)
