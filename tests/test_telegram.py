"""Phase 4: Mini App readiness. The closing-confirmation guard (run in Node), the invite deep link, the bot's handling of
people who blocked it, and the bot-text script (dry-run only: no token, no network)."""
import asyncio
import json
import re
from pathlib import Path

import pytest

from tests.test_api import auth, client, offline_geocoding  # noqa: F401  (fixtures)
from tests.test_economy import balance, person, sql, _keep_client  # noqa: F401
from tests.test_i18n import node

APP = Path(__file__).resolve().parent.parent / "frontend" / "app.html"


def test_closing_confirmation_guards_a_reading_in_progress():
    src = APP.read_text(encoding="utf-8")
    block = src[src.index("/* GUARD:"):src.index("/* /GUARD */")]
    calls = node("""
      const calls = []; const tg = { enableClosingConfirmation: () => calls.push("on"), disableClosingConfirmation: () => calls.push("off") };
      const S = { langPick: false };
      """ + block + """
      const a = Guard.on("/api/advisor"), b = Guard.on("/api/tarot/draw"), c = Guard.on("/api/user/profile");
      calls.push(["guarded", a, b, c]);
      Guard.off(); calls.push("after one"); Guard.off();                 // two readings at once: off only after both
      S.langPick = true; Guard.on("/api/numerology?x=1"); Guard.off();   // the language picker keeps its own confirmation
      S.langPick = false; Guard.on("/api/vision/aura"); Guard.off();
      console.log(JSON.stringify(calls));""")
    assert calls == ["on", ["guarded", True, True, False], "after one", "off", "on", "on", "off"], calls
    assert "const guarded = Guard.on(path);" in src and "if (guarded) Guard.off();" in src
    assert 'tg.onEvent("themeChanged", paintBars)' in src and "tg.ready(); tg.expand();" in src


def test_invite_link_is_a_startapp_deep_link_and_the_friend_arrives_through_it(client):
    inviter = person(0)
    link = client.get("/api/user/profile", headers=auth(inviter)).json()["user"]["referral_link"]
    m = re.fullmatch(r"https://t\.me/(\w+)/(\w+)\?startapp=ref_(\d+)", link)
    assert m and int(m.group(3)) == inviter
    friend = person(0, start_param=f"ref_{m.group(3)}")          # opened from the link: initData carries start_param
    assert sql("SELECT inviter_id FROM referrals WHERE invitee_id=:u", u=friend) == [(inviter,)]
    assert client.get("/api/moon/ritual", headers=auth(friend)).status_code == 200
    assert balance(inviter) == 50 and balance(friend) == 50       # both, after the friend's first reading
    # a stranger's garbage start_param never breaks the open
    assert person(0, start_param="ref_abc") and person(0, start_param="x" * 400)


# ───────── people who blocked the bot ─────────
class FakeBot:
    def __init__(self, script):
        self.script, self.sent = script, []

    async def send_message(self, uid, text, **kw):
        step = self.script.get(uid, "ok")
        if isinstance(step, list):
            step = step.pop(0)
        if isinstance(step, Exception):
            raise step
        self.sent.append(uid)


def _forbidden():
    from aiogram.exceptions import TelegramForbiddenError
    return TelegramForbiddenError(method=None, message="Forbidden: bot was blocked by the user")


def run(coro):
    return asyncio.run(coro)


def test_send_safely_outcomes(monkeypatch):
    from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter
    from app.bot import delivery
    waited = []

    async def fake_sleep(s):
        waited.append(s)
    monkeypatch.setattr(delivery.asyncio, "sleep", fake_sleep)
    bot = FakeBot({1: "ok", 2: _forbidden(), 3: TelegramBadRequest(method=None, message="Bad Request: chat not found"),
                   4: TelegramBadRequest(method=None, message="Bad Request: message is too long"),
                   5: [TelegramRetryAfter(method=None, message="Flood", retry_after=3), "ok"], 6: RuntimeError("network")})
    out = {u: run(delivery.send_safely(bot, u, "hi")) for u in range(1, 7)}
    assert out == {1: "sent", 2: "blocked", 3: "blocked", 4: "failed", 5: "sent", 6: "failed"}
    assert waited == [3.0]


def test_morning_push_marks_blockers_and_skips_them_next_time(client, monkeypatch):
    from app.bot import scheduler
    a, b, c = (person(0) for _ in range(3))
    sql("UPDATE users SET push_blocked=FALSE")
    bot = FakeBot({b: _forbidden()})

    async def go():
        await scheduler.send_morning_horoscopes(bot)
    run(go())
    assert a in bot.sent and c in bot.sent and b not in bot.sent
    assert sql("SELECT push_blocked FROM users WHERE telegram_id=:u", u=b)[0][0] in (1, True)
    assert sql("SELECT push_blocked FROM users WHERE telegram_id=:u", u=a)[0][0] in (0, False)
    bot2 = FakeBot({})
    run(scheduler.send_morning_horoscopes(bot2))
    assert b not in bot2.sent and a in bot2.sent                  # not tried again
    # writing to the bot again makes them reachable: /start clears the flag
    from app.bot.delivery import set_push_blocked
    run(set_push_blocked([b], False))
    bot3 = FakeBot({})
    run(scheduler.send_morning_horoscopes(bot3))
    assert b in bot3.sent


def test_blocking_and_unblocking_updates_the_flag(client):
    from aiogram.types import Chat, ChatMemberUpdated, User as TgUser
    from app.bot.handlers import on_my_chat_member
    uid = person(0)

    def update(status, chat_type="private"):
        me = TgUser(id=1, is_bot=True, first_name="bot")
        member = lambda st: type("M", (), {"status": st})()
        ev = type("Ev", (), {"chat": type("C", (), {"type": chat_type, "id": uid})(), "new_chat_member": member(status)})()
        return ev
    run(on_my_chat_member(update("kicked")))
    assert sql("SELECT push_blocked FROM users WHERE telegram_id=:u", u=uid)[0][0] in (1, True)
    run(on_my_chat_member(update("member")))
    assert sql("SELECT push_blocked FROM users WHERE telegram_id=:u", u=uid)[0][0] in (0, False)
    run(on_my_chat_member(update("kicked", chat_type="group")))     # groups are ignored
    assert sql("SELECT push_blocked FROM users WHERE telegram_id=:u", u=uid)[0][0] in (0, False)


# ───────── the bot-text script ─────────
def test_bot_texts_script_is_a_dry_run_by_default(capsys, monkeypatch):
    from scripts import set_bot_texts as S
    monkeypatch.delenv("BOT_TOKEN", raising=False)
    assert S.problems() == []
    assert S.main([]) == 0
    out = capsys.readouterr().out
    assert "DRY RUN" in out and "setMyCommands [ka]" in out and "setMyDescription [ru]" in out
    assert S.main(["--apply"]) == 1                                    # no token in the environment: refuses, calls nothing
    assert "BOT_TOKEN" in capsys.readouterr().out
    src = Path(S.__file__).read_text(encoding="utf-8")
    assert "app.config" not in src and "get_settings" not in src      # never reads .env
    from app.i18n import LANGUAGES
    assert set(LANGUAGES) - {"en"} <= set(S.TEXTS)
