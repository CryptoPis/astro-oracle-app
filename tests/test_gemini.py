"""The Gemini adapter (app/ai/gemini.py) against a fake HTTP server, its routing for Georgian, and the comparison report."""
import asyncio
import json

import httpx
import pytest

from tests.test_api import client  # noqa: F401  (sets the test settings before the app is imported)
from app.ai import prompts as P
from app.ai.provider import AIBusy, AIError, LanguageRouter, MockProvider

KA_SYSTEM, KA_USER = P.numerology_prompt("ka", 7)
GOOD_KA = {"title": "შვიდი: ჭეშმარიტების მაძიებელი",
           "essence": "შვიდიანი ჩუმი და ღრმა რიცხვია. ის გეხმარება, რომ კითხვებს ბოლომდე ჩაუღრმავდე.",
           "strengths": ["ინტუიცია", "სიღრმე"], "challenges": ["განმარტოება"],
           "purpose": "შენი გზა ცოდნის ძიებაა და იმის გაზიარება, რაც გაიგე.",
           "love": "სიყვარულში ნდობა გჭირდება და მშვიდი, გულწრფელი საუბარი.",
           "career": "კარგად გამოგდის კვლევა, ანალიზი და ყველაფერი, რაც სიღრმეს ითხოვს.",
           "advice": "დღეს ცოტა დრო მარტო გაატარე და მოუსმინე საკუთარ თავს."}


def fake(responses: list, seen: list):
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        status, body = responses.pop(0) if len(responses) > 1 else responses[0]
        return httpx.Response(status, json=body)
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def answer(payload) -> dict:
    return {"candidates": [{"content": {"parts": [{"text": json.dumps(payload, ensure_ascii=False)}]}}],
            "usageMetadata": {"promptTokenCount": 800, "candidatesTokenCount": 300, "thoughtsTokenCount": 50}}


def provider(responses, seen):
    from app.ai.gemini import GeminiProvider
    return GeminiProvider("test-key", "gemini-3.5-flash-lite", client=fake(responses, seen))


def schema_for_numerology():
    return P.NumerologyAI


def test_valid_answer_key_in_header_not_url():
    seen = []
    p = provider([(200, answer(GOOD_KA))], seen)
    try:
        out = asyncio.run(p.complete_json(KA_SYSTEM, KA_USER, schema_for_numerology()))
    except Exception as e:   # the fixture text may not fit the schema exactly: show why
        pytest.fail(f"unexpected: {e}")
    assert out.title.startswith("შვიდი")
    req = seen[0]
    assert "test-key" not in str(req.url) and req.headers["x-goog-api-key"] == "test-key"
    body = json.loads(req.content)
    assert body["generationConfig"]["responseMimeType"] == "application/json"
    assert body["systemInstruction"]["parts"][0]["text"] == KA_SYSTEM
    assert p.last_usage["thoughtsTokenCount"] == 50


def test_rate_limit_is_busy_and_cools_down():
    seen = []
    p = provider([(429, {"error": {"code": 429}})], seen)
    with pytest.raises(AIBusy):
        asyncio.run(p.complete_json(KA_SYSTEM, KA_USER, schema_for_numerology()))
    with pytest.raises(AIBusy):   # cooling: no second request goes out
        asyncio.run(p.complete_json(KA_SYSTEM, KA_USER, schema_for_numerology()))
    assert len(seen) == 1


def test_bad_json_twice_is_an_error():
    seen = []
    bad = {"candidates": [{"content": {"parts": [{"text": "not json"}]}}]}
    with pytest.raises(AIError):
        asyncio.run(provider([(200, bad)], seen).complete_json(KA_SYSTEM, KA_USER, schema_for_numerology()))
    assert len(seen) == 2


def test_thinking_option_dropped_when_refused():
    seen = []
    p = provider([(400, {"error": {"message": "thinking_level is not supported"}}), (200, answer(GOOD_KA))], seen)
    asyncio.run(p.complete_json(KA_SYSTEM, KA_USER, schema_for_numerology()))
    assert "thinkingConfig" in json.loads(seen[0].content)["generationConfig"]
    assert "thinkingConfig" not in json.loads(seen[1].content)["generationConfig"]


def test_server_error_falls_back_to_the_default_provider():
    seen = []
    router = LanguageRouter(MockProvider(), {"ka": provider([(500, {})], seen)})
    out = asyncio.run(router.complete_json(KA_SYSTEM, KA_USER, schema_for_numerology()))
    assert out is not None and len(seen) == 1   # Gemini was asked once, then the default answered


def test_get_ai_routes_georgian_to_gemini(monkeypatch):
    from app.ai import provider as prov
    from app.config import get_settings
    s = get_settings()
    monkeypatch.setattr(s, "ai_provider", "mock")
    monkeypatch.setattr(s, "ai_provider_ka", "gemini")
    monkeypatch.setattr(s, "gemini_api_key", "k")
    monkeypatch.setattr(prov, "_provider", None)
    ai = prov.get_ai()
    from app.ai.gemini import GeminiProvider
    router = ai.inner
    assert isinstance(router, LanguageRouter)
    assert isinstance(router.per_lang["ka"], GeminiProvider) and router.per_lang["ka"].text_model == "gemini-3.5-flash-lite"
    monkeypatch.setattr(prov, "_provider", None)


def test_compare_report_and_cost():
    from scripts.ai_compare import cost_per_1000, render, summarize
    rows = {"openai/gpt-oss-120b": [{"case": "dream", "valid": True, "answer": {"t": "პასუხი"}, "problems": ["loop"],
                                     "seconds": 2.0, "tokens_in": 1000, "tokens_out": 500}],
            "gemini-3.5-flash-lite": [{"case": "dream", "valid": False, "error": "AIError: x"}]}
    s = summarize(rows)
    assert s["openai/gpt-oss-120b"]["clean"] == 0 and s["openai/gpt-oss-120b"]["usd_per_1000"] == cost_per_1000("openai/gpt-oss-120b", 1000, 500)
    assert cost_per_1000("gemini-3.5-flash-lite", 1000, 1000) == 2.8 and cost_per_1000("unknown", 1, 1) is None
    page = render(rows, s)
    assert "სიზმრის ახსნა" in page and "დაიწუნა" in page and "შეცდომა" in page and "<script" not in page
