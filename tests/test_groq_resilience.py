"""Phase 2: the AI gateway (retries, fallback model, concurrency cap) with a fake Groq client, and what the reader
sees when Medea is busy: a short translated line, no charge, the free slot given back."""
import asyncio

import pytest

from app.ai import prompts as P
from app.ai.provider import AIBusy, AIError, AITimeout, GroqProvider, retry_after_seconds
from tests.test_api import auth, client, offline_geocoding  # noqa: F401  (fixtures)
from tests.test_economy import STATIONS, balance, call, ledger, person, sql, _keep_client  # noqa: F401


class Limited(Exception):
    def __init__(self, msg="Rate limit reached", status=429, retry_after=None):
        super().__init__(msg)
        self.status_code = status
        self.response = type("R", (), {"headers": {"retry-after": str(retry_after)} if retry_after is not None else {}})()


class FakeClient:
    """chat.completions.create runs a script per model: an item is an exception to raise or a JSON string to return."""

    def __init__(self, script: dict[str, list], delay: float = 0):
        self.script, self.delay, self.calls, self.inflight, self.peak = script, delay, [], 0, 0
        self.chat = type("C", (), {"completions": self})()

    async def create(self, **kw):
        model = kw["model"]
        self.calls.append(model)
        self.inflight += 1
        self.peak = max(self.peak, self.inflight)
        try:
            if self.delay:
                await asyncio.sleep(self.delay)
            step = self.script[model].pop(0) if len(self.script[model]) > 1 else self.script[model][0]
            if isinstance(step, BaseException):
                raise step
            return type("Resp", (), {"choices": [type("Ch", (), {"message": type("M", (), {"content": step})()})()]})()
        finally:
            self.inflight -= 1


GOOD = '{"quote": "Today the universe rewards patience.", "affirmation": "I welcome what is meant for me.", "focus": "Patience"}'
SYSTEM, USER = P.energy_prompt("en", "Leo", "Full Moon", "2026-01-01")


def provider(script, **kw):
    sleeps = []

    async def fake_sleep(s):
        sleeps.append(s)
    kw.setdefault("fallbacks", ["big", "small"])
    p = GroqProvider("k", "big", "small", "vision", 5, client=FakeClient(script, kw.pop("delay", 0)), sleep=fake_sleep, **kw)
    p.sleeps = sleeps
    return p


def run(coro):
    return asyncio.run(coro)


def test_429_then_success_retries_with_the_wait_asked_for():
    p = provider({"big": [Limited(retry_after=2), GOOD]})
    out = run(p.complete_json(SYSTEM, USER, P.EnergyAI))
    assert out.focus == "Patience" and p.client.calls == ["big", "big"]
    assert 2 <= p.sleeps[0] < 2.5            # Retry-After honored, plus jitter


def test_429_forever_is_busy_and_the_model_cools_down():
    p = provider({"big": [Limited(retry_after=1)], "small": [Limited(retry_after=1)]})
    with pytest.raises(AIBusy) as e:
        run(p.complete_json(SYSTEM, USER, P.EnergyAI))
    assert e.value.code == "ai_busy" and e.value.retry_after >= 1
    first = len(p.client.calls)
    assert first == 6                        # 2 models x (1 try + 2 retries): bounded
    with pytest.raises(AIBusy):              # both are cooling down now: no new request reaches Groq
        run(p.complete_json(SYSTEM, USER, P.EnergyAI))
    assert len(p.client.calls) == first


def test_daily_cap_falls_back_to_the_smaller_model_without_waiting():
    cap = Limited("Rate limit reached on tokens per day (TPD): Limit 100000. Please try again in 7m12s.")
    p = provider({"big": [cap], "small": [GOOD]})
    assert run(p.complete_json(SYSTEM, USER, P.EnergyAI)).focus == "Patience"
    assert p.client.calls == ["big", "small"] and not p.sleeps
    run(p.complete_json(SYSTEM, USER, P.EnergyAI))
    assert p.client.calls == ["big", "small", "small"]       # the capped model is skipped while it cools down


def test_long_retry_after_is_not_waited_out():
    p = provider({"big": [Limited(retry_after=120)], "small": [GOOD]})
    run(p.complete_json(SYSTEM, USER, P.EnergyAI))
    assert p.client.calls == ["big", "small"] and not p.sleeps


def test_server_errors_are_retried_then_the_next_model_answers():
    p = provider({"big": [Limited(status=503)], "small": [GOOD]})
    assert run(p.complete_json(SYSTEM, USER, P.EnergyAI)).focus == "Patience"
    assert p.client.calls == ["big", "big", "big", "small"] and len(p.sleeps) == 2


def test_timeout_everywhere_is_ai_timeout_inside_the_budget():
    class Hang(FakeClient):
        async def create(self, **kw):
            self.calls.append(kw["model"])
            await asyncio.sleep(30)
    p = provider({}, total_timeout=3)
    p.client = Hang({})
    p.timeout = 0.2
    with pytest.raises(AITimeout) as e:
        run(p.complete_json(SYSTEM, USER, P.EnergyAI))
    assert e.value.code == "ai_timeout" and isinstance(e.value, AIBusy)


def test_concurrency_cap():
    p = provider({"big": [GOOD]}, delay=0.05, max_concurrency=3)

    async def burst():
        return await asyncio.gather(*[p.complete_json(SYSTEM, USER, P.EnergyAI) for _ in range(10)])
    assert len(run(burst())) == 10
    assert p.client.peak == 3 and len(p.client.calls) == 10


def test_other_errors_are_not_retried():
    p = provider({"big": [Limited("bad request", status=400)]})
    with pytest.raises(AIError) as e:
        run(p.complete_json(SYSTEM, USER, P.EnergyAI))
    assert not isinstance(e.value, AIBusy) and p.client.calls == ["big"]


def test_retry_after_parsing():
    assert retry_after_seconds(Limited(retry_after=3)) == 3
    assert retry_after_seconds(Limited("Please try again in 7m12.5s.")) == 432.5
    assert retry_after_seconds(Limited("Please try again in 1h2m.")) == 3720
    assert retry_after_seconds(Limited("try again in 350ms")) == 0.35
    assert retry_after_seconds(Limited("nothing here")) is None


class Busy:
    async def complete_json(self, *a, **k):
        raise AIBusy("limited", 30)


@pytest.mark.parametrize("item,method,path,body,photo", STATIONS)
def test_busy_is_translated_charges_nothing_and_frees_the_slot(client, monkeypatch, item, method, path, body, photo):
    from app.ai import provider as prov
    from app.services import content
    uid = person(500)
    monkeypatch.setattr(prov, "_provider", Busy())

    async def nothing_cached(*a, **k):
        return False
    monkeypatch.setattr(content, "is_cached", nothing_cached)
    client.patch("/api/user/profile", headers=auth(uid), json={"lang": "ru"})
    sql("DELETE FROM ai_cache")
    r = call(client, uid, method, path, body, photo)
    if item.startswith("horoscope"):
        assert r.status_code == 503 or r.json()["charge"] is None
    else:
        d = r.json()["detail"]
        assert r.status_code == 503 and d["code"] == "ai_busy" and d["retry_after"] == 30, r.text
        assert "Медея" in d["message"] and r.headers["retry-after"] == "30"
    assert balance(uid) == 500 and not ledger(uid, "spend_%")
    used = sql("SELECT action, count FROM action_counters WHERE user_id=:u AND (action LIKE 'ai:%' OR action LIKE 'free:%') "
               "AND action <> 'ai:all'", u=uid)
    assert all(c == 0 for _, c in used), used


def test_free_astrologer_question_is_not_lost_when_medea_is_busy(client, monkeypatch):
    from app.ai import provider as prov
    uid = person(500)
    monkeypatch.setattr(prov, "_provider", Busy())
    assert client.post("/api/advisor", headers=auth(uid), json={"message": "What is next for me?"}).status_code == 503
    monkeypatch.undo()
    r = client.post("/api/advisor", headers=auth(uid), json={"message": "What is next for me?"})
    assert r.status_code == 200 and r.json()["charge"]["free"] is True and balance(uid) == 500


def test_stats_report_counts_only(client):
    from app.ai import stats
    from app.db import SessionLocal
    from app.services import report
    uid = person(500)
    client.post("/api/dreams/analyze", headers=auth(uid), json={"text": "I was flying over a silver river"})
    stats.count("rate_limited", 2); stats.count("fallback"); stats.count("cache_hit", 3); stats.count("cache_miss")

    async def go():
        async with SessionLocal() as s:
            return await report.build(s)
    data = run(go())
    assert data["users"] >= 1 and data["new_24h"] >= 1 and data["spent"]["24h"].get("dream", 0) >= 20
    assert sum(data["langs"].values()) == data["users"]
    text = report.format_text(data)
    assert "429s" in text and "cache hit rate" in text and "Languages" in text
    assert str(uid) not in text and "U9" not in text           # no ids or names
    assert set(data) == {"users", "coins_in_circulation", "new_24h", "new_7d", "langs", "spent", "ai", "client_errors", "stars",
                         "active_24h", "active_7d", "sources_7d", "retention"}   # counts only, no ids
