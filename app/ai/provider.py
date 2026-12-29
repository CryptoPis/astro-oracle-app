"""AI provider layer.

- AsyncGroq instead of the legacy sync client. The old bot froze the event
  loop for every user during each AI call.
- JSON mode plus Pydantic validation, with one automatic repair retry.
- Switchable provider: AI_PROVIDER=groq | mock. Add OpenAI or Claude by
  implementing `complete_json` in another class.
- Georgian and Russian answers pass a quality guard (app/ai/quality.py). A rejected answer is retried once
  (lower temperature, repetition penalties), then the next model is tried, then a short hand-written text
  (app/ai/fallbacks.py) is returned and marked so it is never cached.
- Per-language routing: GROQ_MODEL_KA / GROQ_MODEL_RU pick the model; AI_PROVIDER_KA / AI_PROVIDER_RU can
  send one language to another provider (Gemini is implemented in app/ai/gemini.py; Anthropic and OpenAI
  are stubs for now).
"""
import asyncio
import contextvars
import json
import logging
import random
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Protocol, TypeVar

from pydantic import BaseModel, ValidationError

from app.ai import prompts as P
from app.ai import quality, stats
from app.ai.fallbacks import safe_payload
from app.config import get_settings

log = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)
_budget: contextvars.ContextVar[float | None] = contextvars.ContextVar("ai_deadline", default=None)


class AIError(Exception):
    """Any failure to get an answer. `code` is what the API reports; subclasses are the distinct causes."""
    code = "ai_unavailable"


class AIBusy(AIError):
    """Rate-limited or out of daily tokens on every model we may use, or no free slot in time: try again soon."""
    code = "ai_busy"

    def __init__(self, msg: str = "AI is busy", retry_after: int = 60):
        super().__init__(msg)
        self.retry_after = retry_after


class AITimeout(AIBusy):
    """The model did not answer within the time budget."""
    code = "ai_timeout"


_cap_warned: set[str] = set()   # the days the app-wide cap was hit (one warning a day)


async def daily_cap_check() -> None:
    """AI_DAILY_REQUESTS_CAP: the whole app's raw model requests today (stats "requests", kept in the database) against
    the cap. Over it: AIBusy until midnight UTC (the reading is not charged; economy.bill gives the slot back)."""
    from app.config import get_settings
    cap = get_settings().ai_daily_requests_cap
    if cap <= 0:
        return
    used = (await stats.today()).get("requests", 0)
    if used < cap:
        return
    now = datetime.now(timezone.utc)
    if (day := now.date().isoformat()) not in _cap_warned:
        _cap_warned.add(day)
        log.warning("AI_DAILY_REQUESTS_CAP reached (%s requests today): readings wait until midnight UTC", used)
    midnight = datetime.combine(now.date() + timedelta(days=1), datetime.min.time(), timezone.utc)
    raise AIBusy("app-wide daily AI limit", max(60, int((midnight - now).total_seconds())))


_LANG = re.compile(r"Output language code: ([a-z]{2})")


def lang_of(system: str) -> str:
    """The prompt builders write 'Output language code: xx' into every system prompt."""
    m = _LANG.search(system or "")
    return m.group(1) if m else "en"


class AIProvider(Protocol):
    async def complete_json(self, system: str, user: str, schema: type[T], *,
                            fast: bool = False, max_tokens: int = 900, image: bytes | None = None) -> T: ...


def extract_json(raw: str) -> dict:
    """Parses a JSON object even if the model wrapped it in ```json fences or added a sentence around it."""
    raw = (raw or "").strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    i, j = raw.find("{"), raw.rfind("}")
    if i == -1 or j <= i:
        raise json.JSONDecodeError("no JSON object found", raw, 0)
    return json.loads(raw[i:j + 1])


# ── classifying Groq failures (by status code and class name, so any client or fake can raise them) ──
RETRY_WAIT_MAX = 6.0     # a 429 asking us to wait longer than this is not waited out: the next model is tried
BACKOFF = (0.8, 2.0)     # waits before retry 1 and 2 when the API gives no retry-after (plus jitter)
_TRY_AGAIN = re.compile(r"try again in\s+(?:(\d+)h)?\s*(?:(\d+)m(?!s))?\s*(?:([\d.]+)s)?\s*(?:([\d.]+)ms)?", re.I)


def _status(e: Exception) -> int | None:
    return getattr(e, "status_code", None) or getattr(getattr(e, "response", None), "status_code", None)


def _is_timeout(e: Exception) -> bool:
    return isinstance(e, (asyncio.TimeoutError, TimeoutError)) or "timeout" in type(e).__name__.lower()


def _is_connection(e: Exception) -> bool:
    return "connection" in type(e).__name__.lower()


def retry_after_seconds(e: Exception) -> float | None:
    """The wait a 429 asks for: the Retry-After header, else Groq's 'Please try again in 7m12s.' text."""
    headers = getattr(getattr(e, "response", None), "headers", None) or {}
    try:
        if (v := headers.get("retry-after")) is not None:
            return max(0.0, float(v))
    except (TypeError, ValueError, AttributeError):
        pass
    m = _TRY_AGAIN.search(str(e))
    if m and any(m.groups()):
        h, mi, sec, ms = (float(x) if x else 0.0 for x in m.groups())
        return h * 3600 + mi * 60 + sec + ms / 1000
    return None


def _daily_cap(e: Exception) -> bool:
    msg = str(e).lower()
    return "per day" in msg or "(tpd)" in msg or "(rpd)" in msg


def _is_model_gone(e: Exception) -> bool:
    msg = str(e).lower()
    return getattr(e, "status_code", None) == 404 or any(k in msg for k in (
        "model_decommissioned", "decommissioned", "model_not_found", "does not exist", "not found",
        "no longer supported", "model_permission_blocked"))


class GroqProvider:
    """Groq with model fallback.

    - Each call tries the preferred model, then GROQ_FALLBACK_MODELS. A model that Groq reports as
      retired/missing is skipped for the rest of the process, so one dead model never breaks the app.
    - gpt-oss models are reasoning models: we ask for low reasoning effort (fast, cheap) and leave room
      for the hidden reasoning tokens.
    - If a model rejects JSON mode or reasoning_effort, the call is retried without that option.
    """

    def __init__(self, api_key: str, text_model: str, fast_model: str, vision_model: str, timeout: float,
                 fallbacks: list[str] | None = None, client=None, lang_models: dict[str, str] | None = None,
                 max_concurrency: int = 3, total_timeout: float = 50, max_retries: int = 2, sleep=asyncio.sleep):
        if client is None:
            from groq import AsyncGroq
            client = AsyncGroq(api_key=api_key, timeout=timeout, max_retries=0)   # retries are ours (_request)
        self.client = client
        self.timeout, self.total_timeout, self.max_retries = timeout, total_timeout, max_retries
        self.max_concurrency, self._sleep = max(1, max_concurrency), sleep
        self._sems: dict[int, asyncio.Semaphore] = {}      # one per event loop
        self.cooldown: dict[str, float] = {}               # model -> monotonic time until which it is skipped
        self.text_model, self.fast_model, self.vision_model = text_model, fast_model, vision_model
        self.fallbacks = [m for m in (fallbacks or []) if m]
        self.dead: set[str] = set()
        self.no_json_mode: set[str] = set()
        self.no_reasoning_param: set[str] = set()
        self.no_penalty: set[str] = set()
        self.lang_models = {k: v for k, v in (lang_models or {}).items() if v}

    def _chain(self, preferred: str, image: bool) -> list[str]:
        chain = [preferred] if image else [preferred, *self.fallbacks]
        seen, out = set(), []
        for m in chain:
            if m and m not in seen and m not in self.dead:
                seen.add(m); out.append(m)
        return out

    def _sem(self) -> asyncio.Semaphore:
        return self._sems.setdefault(id(asyncio.get_running_loop()), asyncio.Semaphore(self.max_concurrency))

    def _cooling(self, model: str) -> float:
        """Seconds this model is still being skipped (0 = usable)."""
        return max(0.0, self.cooldown.get(model, 0.0) - time.monotonic())

    async def _request(self, model: str, kwargs: dict, deadline: float):
        """One chat completion through the gateway: at most `max_concurrency` requests at once across the whole app,
        and on 429 / 5xx / timeout up to `max_retries` retries with backoff + jitter (honoring Retry-After), all inside
        the call's time budget (`deadline`). Raises AIBusy when the model stays limited (and cools it down), AITimeout,
        or the original error for anything else (a bad request, a retired model...)."""
        attempt = 0
        while True:
            left = deadline - time.monotonic()
            if left <= 0.5:
                stats.count("timeouts")
                raise AITimeout("time budget used up")
            try:
                try:
                    await asyncio.wait_for(self._sem().acquire(), timeout=min(left, 20))
                except asyncio.TimeoutError:
                    stats.count("queue_timeouts")
                    raise AIBusy("no free AI slot in time", 15)
                try:
                    return await asyncio.wait_for(self.client.chat.completions.create(**kwargs),
                                                  timeout=min(self.timeout, max(1.0, deadline - time.monotonic())))
                finally:
                    self._sem().release()
            except AIError:
                raise
            except Exception as e:
                status = _status(e)
                if status == 429:
                    stats.count("rate_limited")
                    wait = retry_after_seconds(e)
                    if _daily_cap(e) or (wait is not None and wait > RETRY_WAIT_MAX):
                        self.cooldown[model] = time.monotonic() + min(wait if wait is not None else 1800, 3600)
                        raise AIBusy(f"{model} is limited", int(min(wait or 1800, 3600))) from e
                    delay = wait if wait is not None else BACKOFF[min(attempt, len(BACKOFF) - 1)]
                    fail: AIError = AIBusy(f"{model} rate limited", int(delay) + 1)
                elif (status and status >= 500) or _is_timeout(e) or _is_connection(e):
                    delay = BACKOFF[min(attempt, len(BACKOFF) - 1)]
                    fail = AITimeout(f"{model} timed out") if _is_timeout(e) else AIError(f"{model} unavailable ({status or type(e).__name__})")
                    stats.count("timeouts" if _is_timeout(e) else "server_errors")
                else:
                    raise
                attempt += 1
                delay += random.uniform(0, 0.4)
                if attempt > self.max_retries or time.monotonic() + delay >= deadline:
                    if status == 429:
                        self.cooldown[model] = time.monotonic() + 20   # let the minute window pass before asking again
                    raise fail from e
                log.info("AI %s: %s, retry %s in %.1fs", model, status or type(e).__name__, attempt, delay)
                await self._sleep(delay)

    async def _call(self, model: str, messages: list, max_tokens: int, temperature: float, penalties: bool = False) -> str:
        await daily_cap_check()
        stats.count("requests")   # every raw request counts against the Groq quota
        kwargs = {"model": model, "messages": messages, "temperature": temperature}
        if penalties and model not in self.no_penalty:
            kwargs["frequency_penalty"], kwargs["presence_penalty"] = 0.6, 0.3
        reasoning = model.startswith("openai/gpt-oss")
        kwargs["max_tokens"] = max_tokens + (800 if reasoning else 0)
        if model not in self.no_json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        if reasoning and model not in self.no_reasoning_param:
            kwargs["extra_body"] = {"reasoning_effort": "low"}
        try:
            resp = await self._request(model, kwargs, _budget.get() or time.monotonic() + self.total_timeout)
        except AIError:
            raise
        except Exception as e:
            msg = str(e).lower()
            if "response_format" in msg or "json_object" in msg or "json mode" in msg:
                self.no_json_mode.add(model)
                return await self._call(model, messages, max_tokens, temperature)
            if "reasoning" in msg and model not in self.no_reasoning_param:
                self.no_reasoning_param.add(model)
                return await self._call(model, messages, max_tokens, temperature, penalties)
            if "penalty" in msg and model not in self.no_penalty:
                self.no_penalty.add(model)
                return await self._call(model, messages, max_tokens, temperature)
            raise
        return resp.choices[0].message.content or ""

    async def complete_json(self, system, user, schema, *, fast=False, max_tokens=900, image=None):
        token = _budget.set(time.monotonic() + self.total_timeout)   # one time budget for the whole answer
        try:
            return await self._complete(system, user, schema, fast=fast, max_tokens=max_tokens, image=image)
        finally:
            _budget.reset(token)

    async def _complete(self, system, user, schema, *, fast, max_tokens, image):
        lang = lang_of(system)
        guarded = lang in ("ka", "ru")
        preferred = self.vision_model if image else (self.lang_models.get(lang) or (self.fast_model if fast else self.text_model))
        content = user
        if image:  # sent inline as base64; never as a Telegram file URL (that would leak the bot token)
            import base64
            content = [{"type": "text", "text": user},
                       {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(image).decode()}}]
        base_messages = [{"role": "system", "content": system}, {"role": "user", "content": content}]
        last_err: Exception | None = None
        busy: AIError | None = None   # the last limit / outage we stepped over to reach the next model
        rejected = False
        for model in self._chain(preferred, bool(image)):
            if (cool := self._cooling(model)):   # rate-limited or out of daily tokens a moment ago: do not ask again
                busy = AIBusy(f"{model} is cooling down", int(cool) + 1)
                stats.count("fallback")
                continue
            messages = list(base_messages)
            for attempt in range(2):
                raw = ""
                try:
                    raw = await self._call(model, messages, max_tokens, 0.7 if attempt == 0 else 0.3, penalties=attempt > 0)
                    out = schema.model_validate(extract_json(raw))
                    if guarded and (bad := quality.payload_problems(out.model_dump(), lang)):
                        # no user text in the log: only the model, language, schema and the reasons
                        log.warning("AI quality reject: model=%s lang=%s schema=%s attempt=%s reasons=%s",
                                    model, lang, schema.__name__, attempt + 1, bad)
                        rejected = True
                        messages = list(base_messages)
                        continue
                    return out
                except (json.JSONDecodeError, ValidationError) as e:
                    last_err = e
                    log.warning("AI %s returned invalid JSON (attempt %s): %s", model, attempt + 1, e)
                    messages = base_messages + [
                        {"role": "assistant", "content": raw[:4000]},
                        {"role": "user", "content": f"That JSON was invalid: {str(e)[:500]}. Return the corrected JSON object only."}]
                except AIError as e:   # limited / timed out / down after the gateway's retries: the next model
                    last_err = busy = e
                    stats.count("fallback")
                    log.warning("AI %s unavailable (%s: %s); trying the next model", model, type(e).__name__, e)
                    break
                except Exception as e:
                    last_err = e
                    if _is_model_gone(e):
                        log.error("Groq model %s is unavailable (%s); switching to the next model", model, e)
                        self.dead.add(model)
                        break
                    log.exception("Groq call failed on %s", model)
                    raise AIError(str(e)) from e
        if rejected:   # the models answered, but only with text we must not show
            log.error("AI quality: every model failed for lang=%s schema=%s; using the safe text", lang, schema.__name__)
            quality.fallback_used.set(True)
            return safe_payload(schema, lang)
        if isinstance(busy, AIBusy):   # every model we may use is limited: the reader is asked to come back in a minute
            stats.count("busy")
            raise type(busy)(str(busy), busy.retry_after)
        stats.count("failed")
        raise AIError(f"no working AI model: {last_err}")

    async def list_models(self) -> list[str]:
        res = await self.client.models.list()
        return sorted(m.id for m in res.data)


class MockProvider:
    """Offline provider for frontend work and tests. Never calls a network API."""

    _DATA = {
        P.HoroscopeAI: lambda: {
            "title": "Stars align in your favor", "summary": "A balanced day with room to grow.",
            "sections": [{"area": a, "title": a.title(), "text": f"Mock {a} text.", "score": 4}
                         for a in ("love", "career", "health", "finance")],
            "advice": "Trust the small signs.", "lucky_color": "Gold", "mood": "Hopeful"},
        P.TarotAI: lambda: {"cards": [{"position": "today", "card_title": "Mock card",
                                       "keywords": ["insight", "change", "courage"],
                                       "interpretation": "Mock interpretation."}],
                            "synthesis": "Mock synthesis.", "advice": "Mock advice."},
        P.DreamAI: lambda: {"title": "The Silver River", "mood": "Calm",
                            "symbols": [{"symbol": "Water", "meaning": "Emotions in motion."}],
                            "interpretation": "Mock dream interpretation.", "advice": "Rest well.",
                            "tags": ["emotion", "change"]},
        P.EnergyAI: lambda: {"quote": "Today the universe rewards patience.",
                             "affirmation": "I welcome what is meant for me.", "focus": "Patience"},
        P.NumerologyAI: lambda: {"title": "The Seeker", "essence": "Mock essence.",
                                 "strengths": ["insight", "depth", "intuition"], "challenges": ["isolation", "doubt"],
                                 "purpose": "Mock purpose.", "love": "Mock love.", "career": "Mock career.",
                                 "advice": "Mock advice."},
        P.PersonalYearAI: lambda: {"theme": "Inner search", "text": "Mock year text.", "advice": "Mock year advice."},
        P.MoonRitualAI: lambda: {"title": "Silver water", "intention": "Mock intention.",
                                 "steps": ["Light a candle.", "Pour a glass of water.", "Write one wish."],
                                 "affirmation": "I grow with the moon.", "avoid": "Avoid haste."},
        P.CompatAI: lambda: {"title": "Fire and air", "summary": "Mock summary.",
                             "areas": [{"area": a, "score": 4, "text": f"Mock {a}."} for a in ("love", "communication", "trust", "growth")],
                             "strengths": ["passion", "humor"], "challenges": ["impatience"], "advice": "Mock advice."},
        P.PairAI: lambda: {"title": "Two flames", "essence": "Mock essence.",
                           "areas": [{"area": a, "score": 4, "text": f"Mock {a}."} for a in ("love", "talk", "conflict", "growth")],
                           "for_a": "Mock for A.", "for_b": "Mock for B.", "ritual": "Mock ritual."},
        P.ChineseAI: lambda: {"title": "Fire horse", "essence": "Mock essence.", "year": "Mock year.", "love": "Mock love.",
                              "work": "Mock work.", "advice": "Mock advice."},
        P.LetterAI: lambda: {"title": "A letter by moonlight", "greeting": "Mock greeting.", "body": "Mock body.",
                             "sky": "Mock sky.", "advice": "Mock advice.", "sign_off": "Yours, Medea"},
        P.ChineseCompatAI: lambda: {"title": "Two animals", "summary": "Mock summary.", "advice": "Mock advice."},
        P.AdvisorAI: lambda: {"answer": "Mock astrologer answer.", "follow_ups": ["What about love?", "And career?"]},
        P.AuraAI: lambda: {"image_ok": True, "subject": "face", "title": "Violet dawn",
                           "colors": [{"name": "Violet", "hex": "#8b6cff", "meaning": "Intuition."},
                                      {"name": "Gold", "hex": "#e2bd6a", "meaning": "Confidence."}],
                           "reading": "Mock aura reading.", "energy": "Calm", "advice": "Mock advice."},
        P.CoffeeAI: lambda: {"image_ok": True, "subject": "grounds", "title": "The open road",
                             "symbols": [{"symbol": "Bird", "meaning": "News."}, {"symbol": "Road", "meaning": "A journey."}],
                             "past": "Mock past.", "present": "Mock present.", "future": "Mock future.", "advice": "Mock advice."},
        P.YearHoroscopeAI: lambda: {"title": "A year of quiet courage", "overview": "Mock year overview.", "love": "Mock love.",
                                    "career": "Mock career.", "advice": "Mock year advice.",
                                    "months": [{"month": m, "text": f"Mock month {m}.", "score": 3 + m % 3} for m in range(1, 13)]},
        P.ChineseYearAI: lambda: {"year": "Mock Chinese year.", "advice": "Mock advice."},
        P.KundliAI: lambda: {"title": "Mock chart", "overview": "Mock overview.", "ascendant": "Mock lagna.",
                             "moon": "Mock moon.", "sun": "Mock sun.", "strengths": ["focus"], "challenges": ["doubt"],
                             "advice": "Mock advice."},
    }

    async def complete_json(self, system, user, schema, *, fast=False, max_tokens=900, image=None):
        data = self._DATA[schema]()
        if schema is P.HoroscopeAI and "T1: transiting" in user:   # personal reading: cite the strongest transit
            data["sections"] = [{**sec, "why": ["T1"]} for sec in data["sections"]]
        if schema is P.TarotAI:  # mirror the requested positions
            positions = [line.split("position=")[1].split(":")[0]
                         for line in user.splitlines() if "position=" in line]
            data["cards"] = [{**data["cards"][0], "position": p} for p in positions] or data["cards"]
        return schema.model_validate(data)


class PaidProviderStub:
    """Adapter slot for a paid model (Anthropic Claude, OpenAI, Google Gemini) for one language.

    Disabled by default and makes no network call: it only exists so a language can be switched by env vars
    (AI_PROVIDER_KA=anthropic + ANTHROPIC_API_KEY=...) once the adapter is written. To implement it, send
    `system` + `user` to the provider's chat API asking for JSON, then return schema.model_validate(...);
    the LanguageRouter already runs the quality guard's fallback chain through the default provider.
    """

    def __init__(self, name: str):
        self.name = name

    async def complete_json(self, system, user, schema, *, fast=False, max_tokens=900, image=None):
        raise AIError(f"{self.name} adapter is not implemented yet")


class LanguageRouter:
    """Sends a language to its own provider if one is configured; on any failure uses the default one."""

    def __init__(self, default: AIProvider, per_lang: dict[str, AIProvider]):
        self.default, self.per_lang = default, per_lang

    async def complete_json(self, system, user, schema, **kw):
        special = self.per_lang.get(lang_of(system))
        if special is not None:
            try:
                return await special.complete_json(system, user, schema, **kw)
            except AIError as e:
                log.warning("language provider failed (%s); using the default provider", e)
        return await self.default.complete_json(system, user, schema, **kw)

    async def list_models(self) -> list[str]:
        return await self.default.list_models()


PAID_KEYS = {"anthropic": "anthropic_api_key", "openai": "openai_api_key", "gemini": "gemini_api_key"}

_provider: AIProvider | None = None


def get_ai() -> AIProvider:
    global _provider
    if _provider is None:
        s = get_settings()
        if s.ai_provider == "mock":
            default: AIProvider = MockProvider()
        else:
            if not s.groq_api_key:
                raise RuntimeError("GROQ_API_KEY is not set (or set AI_PROVIDER=mock for offline dev)")
            default = GroqProvider(s.groq_api_key, s.groq_text_model, s.groq_fast_model, s.groq_vision_model,
                                   s.ai_timeout_seconds, s.groq_fallback_models,
                                   lang_models={"ka": s.groq_model_ka, "ru": s.groq_model_ru},
                                   max_concurrency=s.ai_max_concurrency, total_timeout=s.ai_total_timeout_seconds)
        per_lang: dict[str, AIProvider] = {}
        for lang, name in (("ka", s.ai_provider_ka), ("ru", s.ai_provider_ru)):
            name = (name or "").strip().lower()
            if name in PAID_KEYS:
                if name == "gemini" and s.gemini_api_key:
                    from app.ai.gemini import GeminiProvider
                    per_lang[lang] = GeminiProvider(s.gemini_api_key, s.gemini_text_model, s.gemini_fast_model,
                                                    s.gemini_vision_model, timeout=s.ai_timeout_seconds,
                                                    max_concurrency=s.ai_max_concurrency)
                elif getattr(s, PAID_KEYS[name]):
                    per_lang[lang] = PaidProviderStub(name)
                else:
                    log.warning("AI_PROVIDER_%s=%s but its API key is not set; using the default", lang.upper(), name)
        from app.ai.stats import CountingProvider
        _provider = CountingProvider(LanguageRouter(default, per_lang) if per_lang else default)
    return _provider
