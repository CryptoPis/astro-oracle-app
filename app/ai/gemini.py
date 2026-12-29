"""Google Gemini as a second AI provider (e.g. only for Georgian: AI_PROVIDER_KA=gemini + GEMINI_API_KEY).

The REST API (generativelanguage.googleapis.com, v1beta generateContent) through httpx, in JSON mode
(responseMimeType application/json). The key goes in the x-goog-api-key header, never in the URL or a log.
Georgian and Russian answers pass the same quality guard as Groq's: a rejected answer is retried once at a lower
temperature; if it is still bad, or Gemini is limited / down / slow, this raises AIError and the LanguageRouter
answers with the default provider (Groq), so a Gemini problem never leaves a reader without a reading.
"""
import asyncio
import base64
import json
import logging
import time

import httpx
from pydantic import ValidationError

from app.ai import quality, stats
from app.ai.provider import AIBusy, AIError, AITimeout, daily_cap_check, extract_json, lang_of

log = logging.getLogger(__name__)
API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class GeminiProvider:
    def __init__(self, api_key: str, text_model: str, fast_model: str = "", vision_model: str = "",
                 timeout: float = 25, max_concurrency: int = 3, client: httpx.AsyncClient | None = None):
        if not api_key:
            raise ValueError("GEMINI_API_KEY is empty")
        self._key = api_key
        self.text_model, self.fast_model = text_model, fast_model or text_model
        self.vision_model = vision_model or text_model
        self.timeout = timeout
        self.client = client or httpx.AsyncClient(timeout=timeout)
        self.max_concurrency = max(1, max_concurrency)
        self._sems: dict[int, asyncio.Semaphore] = {}
        self.no_thinking_param: set[str] = set()
        self.cooldown_until = 0.0
        self.last_usage: dict = {}

    def _sem(self) -> asyncio.Semaphore:
        return self._sems.setdefault(id(asyncio.get_running_loop()), asyncio.Semaphore(self.max_concurrency))

    def _body(self, model: str, system: str, user: str, max_tokens: int, temperature: float, image: bytes | None) -> dict:
        parts: list[dict] = [{"text": user}]
        if image:   # inline base64, never a URL (a Telegram file URL would carry the bot token)
            parts.append({"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(image).decode()}})
        cfg: dict = {"responseMimeType": "application/json", "temperature": temperature, "maxOutputTokens": max_tokens + 800}
        if model not in self.no_thinking_param:
            cfg["thinkingConfig"] = {"thinkingLevel": "low"}   # short, cheap thinking; thinking tokens bill as output
        return {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": parts}], "generationConfig": cfg}

    async def raw(self, model: str, system: str, user: str, *, max_tokens: int = 900, temperature: float = 0.7,
                  image: bytes | None = None) -> str:
        """One request; returns the model's text. Sets self.last_usage (tokens) for cost estimates."""
        if time.monotonic() < self.cooldown_until:
            raise AIBusy("gemini is cooling down", int(self.cooldown_until - time.monotonic()) + 1)
        await daily_cap_check()   # AI_DAILY_REQUESTS_CAP counts every model request, Groq's and Gemini's
        stats.count("requests")
        try:
            async with self._sem():
                r = await self.client.post(API.format(model=model), headers={"x-goog-api-key": self._key},
                                           json=self._body(model, system, user, max_tokens, temperature, image),
                                           timeout=self.timeout)
        except httpx.TimeoutException as e:
            stats.count("timeouts")
            raise AITimeout("gemini timed out") from e
        except httpx.HTTPError as e:
            raise AIError(f"gemini unreachable ({type(e).__name__})") from e
        if r.status_code == 400 and "thinking" in r.text.lower() and model not in self.no_thinking_param:
            self.no_thinking_param.add(model)   # a model without thinking levels: ask again without the option
            return await self.raw(model, system, user, max_tokens=max_tokens, temperature=temperature, image=image)
        if r.status_code == 429:
            stats.count("rate_limited")
            self.cooldown_until = time.monotonic() + 60
            raise AIBusy("gemini is limited", 60)
        if r.status_code >= 400:
            # the body may echo the request, so only the status goes to the log
            raise AIError(f"gemini error {r.status_code}")
        data = r.json()
        self.last_usage = data.get("usageMetadata") or {}
        try:
            parts = data["candidates"][0]["content"]["parts"]
        except (KeyError, IndexError, TypeError):
            raise AIError(f"gemini gave no answer ({(data.get('candidates') or [{}])[0].get('finishReason', '?')})")
        return "".join(p.get("text", "") for p in parts if not p.get("thought"))

    async def complete_json(self, system, user, schema, *, fast=False, max_tokens=900, image=None):
        lang = lang_of(system)
        model = self.vision_model if image else (self.fast_model if fast else self.text_model)
        for attempt in range(2):
            raw = await self.raw(model, system, user, max_tokens=max_tokens, temperature=0.7 if attempt == 0 else 0.3,
                                 image=image)
            try:
                out = schema.model_validate(extract_json(raw))
            except (json.JSONDecodeError, ValidationError) as e:
                log.warning("gemini %s returned invalid JSON (attempt %s): %s", model, attempt + 1, type(e).__name__)
                continue
            if lang in ("ka", "ru") and (bad := quality.payload_problems(out.model_dump(), lang)):
                log.warning("AI quality reject: model=%s lang=%s schema=%s attempt=%s reasons=%s",
                            model, lang, schema.__name__, attempt + 1, bad)
                continue
            return out
        raise AIError(f"gemini {model}: no usable answer")

    async def list_models(self) -> list[str]:
        return [self.text_model]
