"""
"Ask AI" — short answers to the shopper's questions about a scanned product.

The AI gets: the user's profile + the facts from that scan's report + the last few messages.
It is told to answer in at most ~60 words, lead with a direct answer, and only use those facts.
If the AI is unavailable, a simple rule-based answer is given instead, so the button always works.
"""
import json
import logging

from app.services import llm_client

logger = logging.getLogger("auditor.assistant")

LANG_NAMES = {"en": "English", "hi": "Hindi", "mr": "Marathi"}

SYSTEM = """You are the shopping helper inside the Food Label Claims Auditor app (India).
Answer like a knowledgeable friend in the supermarket aisle.

HOW TO ANSWER
- Start with the direct answer in the first sentence ("Yes", "No", "Better not", "In small amounts").
- Max 60 words in total. At most 3 short bullet points. No headings, no tables, no emojis.
- Everyday words. If you must use a term like "INS 211", explain it in 3–4 words.
- Use ONLY the product facts and profile given below. If the answer isn't in them, say so in one sentence.
- Never diagnose or give medical treatment advice. For medical conditions, add: "Check with your doctor."
- Only talk about food, nutrition, ingredients, labels and this app. Politely decline anything else.
- Reply in {language}."""


def _context(user: dict, report: dict | None) -> str:
    profile = {
        "name": user.get("name"),
        "diet": user.get("diet_type"),
        "allergies": user.get("allergies"),
        "avoid": user.get("avoid_ingredients"),
        "conditions": user.get("conditions"),
    }
    text = "USER PROFILE: " + json.dumps(profile, ensure_ascii=False)
    if report:
        p = report["product"]
        facts = {
            "product": f"{p.get('name')} by {p.get('brand')}",
            "score": report.get("score"), "verdict": report["verdict"]["label"],
            "per100": {r["label"]: f"{r['value']} {r['unit']} ({r['level'] or '-'})" for r in report["nutrition"]},
            "claims": [f"{c['claim']}: {c['status']} — {c['plain']}" for c in report["claims"]],
            "warnings": [f"{w['title']}: {w['detail']}" for w in report["warnings"]],
            "additives": [f"{a['code']} {a['name']} ({a['function']}, concern: {a['risk']})" for a in report["additives"]],
            "allergens": report.get("allergens"), "diet": report.get("diet"),
            "ingredients": report.get("ingredients", [])[:25],
            "healthierAlternatives": [a["name"] for a in report.get("alternatives", [])],
        }
        text += "\nSCANNED PRODUCT FACTS: " + json.dumps(facts, ensure_ascii=False)
    else:
        text += "\nNo product selected — answer general food-label questions."
    return text


def fallback_answer(message: str, report: dict | None) -> str:
    """Used only when the AI can't be reached."""
    if not report:
        return "The AI helper is offline right now. Scan a product and its result page will still show all the checks."
    m = message.lower()
    name = report["product"].get("name") or "This product"
    if any(w in m for w in ("allerg", "safe", "eat", "can i", "should i", "kid", "child")):
        critical = [w for w in report["warnings"] if w["level"] == "critical"]
        if critical:
            return f"No — {critical[0]['title']}. {critical[0]['detail']}"
        allergens = ", ".join(report["allergens"]) or "none of the common allergens"
        return f"{name}: {report['verdict']['label']}. Contains {allergens}. (AI helper offline — this is from the rule checks.)"
    if any(w in m for w in ("claim", "true", "lie", "mislead")):
        bad = [c for c in report["claims"] if c["status"] == "misleading"]
        if bad:
            return " ".join(f"“{c['claim']}”: {c['plain']}" for c in bad[:2])
        return "None of the claims we could read were found to be misleading."
    if any(w in m for w in ("ins", "additive", "preservative", "colour", "color")):
        if not report["additives"]:
            return "No numbered additives (INS codes) were found in the ingredient list."
        return "; ".join(f"{a['code']} = {a['name']} ({a['function']})" for a in report["additives"][:4]) + "."
    return f"{name}: {report['verdict']['label']} (score {report['score']}). {report['quickTake']['headline']} The AI helper is offline, so detailed answers aren't available."


async def answer(message: str, user: dict, report: dict | None, history: list[dict]) -> dict:
    language = LANG_NAMES.get(user.get("language", "en"), "English")
    messages = [{"role": "system", "content": SYSTEM.format(language=language) + "\n\n" + _context(user, report)}]
    for h in history[-6:]:
        messages.append({"role": "assistant" if h["role"] == "assistant" else "user", "content": h["content"]})
    messages.append({"role": "user", "content": message})
    try:
        reply = await llm_client.chat(messages, max_tokens=220, temperature=0.3)
        return {"reply": reply, "by": "ai"}
    except llm_client.AIUnavailable as e:
        logger.info("Assistant fallback: %s", e)
        return {"reply": fallback_answer(message, report), "by": "rules"}
