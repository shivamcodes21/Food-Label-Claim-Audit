"""
AI client for any OpenAI-compatible "chat completions" API.
Default provider: Google's Gemini API (free tier). Settings live in backend/.env (see config.py).

Used for exactly three things:
  1. reading a label photo            -> vision_service.py
  2. writing the short "Quick take"   -> summary_service.py
  3. answering the user's questions   -> assistant_service.py

The API key stays on the server (backend/.env) and is never sent to the browser.
If one model fails (busy, rate-limited, removed), the next one in the list is tried.
"""
import json
import logging
import re

import httpx

from app.config import settings

logger = logging.getLogger("auditor.llm")

# Gemini 3.x models think before answering, and those thinking tokens count against max_tokens.
# Without extra room the visible answer can come back empty or cut off.
THINKING_HEADROOM = 1024


class AIUnavailable(Exception):
    """Raised when no model could answer (no key, no internet, all models failed)."""


def _is_auth_error(res: httpx.Response) -> bool:
    # OpenAI-style APIs answer 401/403 for a bad key; Gemini answers 400 "API key not valid"
    return res.status_code in (401, 403) or (res.status_code == 400 and "api key" in res.text.lower())


def _without_system_role(messages: list[dict]) -> list[dict]:
    """Some models (e.g. some Gemma deployments) reject the 'system' role.
    Fold the system text into the first user message instead."""
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    rest = [dict(m) for m in messages if m["role"] != "system"]
    if system and rest and isinstance(rest[0]["content"], str):
        rest[0]["content"] = f"{system}\n\n---\n\n{rest[0]['content']}"
    return rest


def _payload(model: str, messages: list[dict], max_tokens: int, temperature: float) -> dict:
    payload = {"model": model, "messages": messages, "max_tokens": max_tokens, "temperature": temperature}
    if model.startswith("gemini-"):
        payload["max_tokens"] = max_tokens + THINKING_HEADROOM
        if settings.LLM_REASONING_EFFORT:
            payload["reasoning_effort"] = settings.LLM_REASONING_EFFORT
    return payload


async def _post(client: httpx.AsyncClient, model: str, messages: list[dict], max_tokens: int, temperature: float) -> httpx.Response:
    headers = {"Authorization": f"Bearer {settings.LLM_API_KEY}", "Content-Type": "application/json"}
    url = f"{settings.LLM_BASE_URL}/chat/completions"
    res = await client.post(url, headers=headers, json=_payload(model, messages, max_tokens, temperature))
    rejected_system_role = res.status_code == 400 and any(w in res.text.lower() for w in ("system", "instruction"))
    if rejected_system_role and any(m["role"] == "system" for m in messages):
        res = await client.post(url, headers=headers, json=_payload(model, _without_system_role(messages), max_tokens, temperature))
    return res


async def chat(messages: list[dict], *, vision: bool = False, max_tokens: int = 400, temperature: float = 0.2) -> str:
    if not settings.ai_enabled:
        raise AIUnavailable("LLM_API_KEY is not set in backend/.env")

    models = settings.VISION_MODELS if vision else settings.TEXT_MODELS
    provider = settings.LLM_PROVIDER_NAME
    last_error = "no models configured"

    async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=10.0)) as client:
        for model in models:
            try:
                res = await _post(client, model, messages, max_tokens, temperature)
            except httpx.HTTPError as e:
                last_error = f"{model}: {type(e).__name__}"
                logger.warning("%s request failed for %s: %s", provider, model, e)
                continue

            if res.status_code == 200:
                content = res.json()["choices"][0]["message"].get("content") or ""
                # Some reasoning models wrap their thinking in <think> tags — drop it
                content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
                if content:
                    return content
                last_error = f"{model}: empty answer"
                continue

            last_error = f"{model}: HTTP {res.status_code}"
            if _is_auth_error(res):
                logger.warning("%s rejected the API key: %s", provider, res.text[:200])
                last_error = f"{provider} rejected the API key (HTTP {res.status_code})"
                break   # wrong key — other models won't work either
            if res.status_code == 429:
                logger.warning("%s: %s is rate-limited (free quota used up for now), trying the next model", provider, model)
            else:
                logger.warning("%s: %s returned %s: %s", provider, model, res.status_code, res.text[:200])

    raise AIUnavailable(last_error)


def parse_json(text: str) -> dict:
    """Models sometimes wrap JSON in ```json fences or add a sentence before it."""
    text = text.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.DOTALL)
    if fenced:
        text = fenced.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object in AI answer")
    return json.loads(text[start:end + 1])
