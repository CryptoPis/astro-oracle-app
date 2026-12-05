"""Audit fixes, batch 2: /send needs a confirmation button, a second Stars charge for a paid invoice goes to review,
refunds stuck in `refunding` are reconciled from Telegram's own list, the webhook never answers 500 for a bad update
(and production refuses to fall back to polling), and the bot has one error handler."""
import asyncio
from datetime import timedelta
from types import SimpleNamespace

import pytest

from tests.test_api import auth, client, offline_geocoding  # noqa: F401  (fixtures)
from tests.test_economy import balance, ledger, person, sql, _keep_client  # noqa: F401
from tests.test_stars import FakeTelegram, invoice, pay, payload_of, payment_rows, stars_on  # noqa: F401


def run(coro):
    return asyncio.run(coro)


# ───────── 10. /send: a preview and a button; nothing is sent without the button ─────────
class AdminMsg:
    def __init__(self, uid):
        self.from_user = SimpleNamespace(id=uid, language_code="en")
        self.chat = SimpleNamespace(type="private")
        self.sent = []

    async def answer(self, text, reply_markup=None, **kw):
        self.sent.append((text, reply_markup))


class ButtonPress:
    def __init__(self, uid, data):
        self.from_user = SimpleNamespace(id=uid, language_code="en")
        self.data, self.alerts, self.edits = data, [], []
        self.message = SimpleNamespace(edit_text=self._edit)

    async def _edit(self, text, **kw):
        self.edits.append(text)

    async def answer(self, text=None, show_alert=False, **kw):
        self.alerts.append(text)


def test_send_shows_a_preview_and_only_the_same_admins_button_sends_once(client, monkeypatch):
    from app.bot import handlers
    from app.config import get_settings
    admin, other_admin = 9_000_001, 9_000_002
    monkeypatch.setattr(get_settings(), "admin_ids", [admin, other_admin])
    monkeypatch.setattr(handlers, "BROADCAST_PAUSE", 0)
    person(0), person(0)
    sent = []

    async def fake_send(bot, uid, text):
        sent.append((uid, text))
        return "sent"
    monkeypatch.setattr(handlers, "send_safely", fake_send)
    bot = FakeTelegram()
    m = AdminMsg(admin)
    run(handlers.cmd_broadcast(m, SimpleNamespace(args="Full moon <tonight>")))
    preview, kb = m.sent[0]
    n = len(run(handlers._broadcast_ids()))
    assert sent == [] and "Preview" in preview and "Full moon &lt;tonight&gt;" in preview and f"({n} recipients" in preview
    go, cancel = kb.inline_keyboard[0]
    assert go.text == f"Send to {n} users" and go.callback_data.startswith("bc:go:") and cancel.callback_data.startswith("bc:no:")

    stranger = ButtonPress(other_admin, go.callback_data)            # another admin cannot fire someone else's preview
    run(handlers.on_broadcast_choice(stranger, bot))
    assert sent == [] and "Nothing was sent" in stranger.alerts[0]
    press = ButtonPress(admin, go.callback_data)
    run(handlers.on_broadcast_choice(press, bot))
    assert len(sent) == n and all(t == "Full moon &lt;tonight&gt;" for _, t in sent)
    again = ButtonPress(admin, go.callback_data)                     # one-shot
    run(handlers.on_broadcast_choice(again, bot))
    assert len(sent) == n and "Nothing was sent" in again.alerts[0]

    m2 = AdminMsg(admin)                                             # Cancel, and an expired preview, send nothing
    run(handlers.cmd_broadcast(m2, SimpleNamespace(args="x")))
    go2, cancel2 = m2.sent[0][1].inline_keyboard[0]
    run(handlers.on_broadcast_choice(ButtonPress(admin, cancel2.callback_data), bot))
    run(handlers.on_broadcast_choice(ButtonPress(admin, go2.callback_data), bot))
    m3 = AdminMsg(admin)
    run(handlers.cmd_broadcast(m3, SimpleNamespace(args="y")))
    go3 = m3.sent[0][1].inline_keyboard[0][0]
    token = go3.callback_data.split(":", 2)[2]
    uid_, text_, t = handlers._pending_broadcasts[token]
    handlers._pending_broadcasts[token] = (uid_, text_, t - handlers.BROADCAST_TTL - 1)
    late = ButtonPress(admin, go3.callback_data)
    run(handlers.on_broadcast_choice(late, bot))
    assert len(sent) == n and "expired" in late.edits[0]


# ───────── 4. a second charge for an invoice already paid: recorded for review, never credited twice ─────────
def test_a_second_charge_for_a_paid_invoice_lands_in_review(client, stars_on):
    from app.bot import handlers
    uid = person(0)
    invoice(client, uid, "s150")
    payload = payload_of(uid)
    assert pay(uid, payload, "chg-first", 150)[0] == "credited"
    assert pay(uid, payload, "chg-second", 150)[0] == "review"      # two pre-checkouts passed: Telegram took the Stars twice
    assert pay(uid, payload, "chg-second", 150)[0] == "duplicate"   # Telegram resends it: still one review row
    rows = payment_rows(uid)
    assert [(r[3], r[2], r[4]) for r in rows] == [("paid", 330, "chg-first"), ("review", 0, "chg-second")]
    note = sql("SELECT note FROM payments WHERE telegram_payment_charge_id='chg-second'")[0][0]
    assert "second charge" in note
    assert balance(uid) == 330 and ledger(uid, "purchase_%") == [(330, "purchase_s150")]
    assert all("/paysupport" in t for t in handlers.PAY_REVIEW.values())


# ───────── 5. a refund left in `refunding` is settled from Telegram's transaction list, never refunded twice ─────────
class TxTelegram(FakeTelegram):
    def __init__(self, txs=None, fail=False):
        super().__init__()
        self.txs, self.fail = txs or [], fail

    async def get_star_transactions(self, offset=0, limit=100):
        if self.fail:
            raise RuntimeError("telegram is down")
        return SimpleNamespace(transactions=self.txs[offset:offset + limit])


def _stuck(uid, charge, minutes_ago):
    from app.services import economy, stars
    started = (economy.utcnow() - timedelta(minutes=minutes_ago)).isoformat()
    sql("UPDATE payments SET status='refunding', note=:n WHERE telegram_payment_charge_id=:c", n=stars.REFUNDING_MARK + started, c=charge)


def test_reconcile_settles_stuck_refunds_from_telegrams_list(client, stars_on):
    from app.db import SessionLocal
    from app.services import stars
    status = lambda c: sql("SELECT status FROM payments WHERE telegram_payment_charge_id=:c", c=c)[0][0]  # noqa: E731
    a, b, c = person(0), person(0), person(0)
    for uid, charge in ((a, "chg-rf-a"), (b, "chg-rf-b"), (c, "chg-rf-c")):
        invoice(client, uid, "s150")
        assert pay(uid, payload_of(uid), charge, 150)[0] == "credited"
    charge_tx = lambda i: SimpleNamespace(id=i, source=SimpleNamespace(type="user"), receiver=None)  # noqa: E731
    refund_tx = lambda i: SimpleNamespace(id=i, source=None, receiver=SimpleNamespace(type="user"))  # noqa: E731

    _stuck(a, "chg-rf-a", 1)                                       # fresh: a refund may still be in flight
    tg = TxTelegram([charge_tx("chg-rf-a"), refund_tx("chg-rf-a")])
    assert run(stars.reconcile(SessionLocal, tg)) == 0 and status("chg-rf-a") == "refunding"
    _stuck(a, "chg-rf-a", 11)                                      # Telegram refunded it, the process died before settling
    assert run(stars.reconcile(SessionLocal, tg)) == 1
    assert status("chg-rf-a") == "refunded" and balance(a) == 0 and ledger(a, "refund_%") == [(-330, "refund_s150")]
    assert run(stars.reconcile(SessionLocal, tg)) == 0 and balance(a) == 0          # once

    _stuck(b, "chg-rf-b", 30)                                      # the charge is there, no refund after it: back to paid
    filler = [charge_tx(f"other-{i}") for i in range(150)]          # more than one page
    assert run(stars.reconcile(SessionLocal, TxTelegram(filler + [charge_tx("chg-rf-b")]))) == 1
    assert status("chg-rf-b") == "paid" and balance(b) == 330

    _stuck(c, "chg-rf-c", 30)                                      # Telegram cannot be asked: review, coins untouched
    assert run(stars.reconcile(SessionLocal, TxTelegram(fail=True))) == 1
    assert status("chg-rf-c") == "review" and balance(c) == 330
    assert tg.refunds == []                                        # reconcile never calls refundStarPayment


# ───────── 7. the webhook answers 200 to a bad update; production never falls back to polling ─────────
def test_webhook_bad_update_is_200_and_production_needs_a_webhook(client, monkeypatch):
    from app.config import Settings, get_settings
    monkeypatch.setattr(get_settings(), "webhook_secret", "hook-secret")
    h = {"X-Telegram-Bot-Api-Secret-Token": "hook-secret", "Content-Type": "application/json"}
    assert client.post("/telegram/webhook", content=b"{not json", headers=h).status_code == 200
    assert client.post("/telegram/webhook", json={"update_id": "not a number"}, headers=h).status_code == 200
    assert client.post("/telegram/webhook", json={"update_id": 1}, headers={**h, "X-Telegram-Bot-Api-Secret-Token": "x"}).status_code == 403

    def settings(**kw):
        base = {"bot_token": "123456:TEST-TOKEN", "erasure_salt": "s", "env": "production", "bot_enabled": True,
                "public_base_url": "https://astro.test", "webhook_secret": "w", "_env_file": None}
        return Settings(**{**base, **kw})
    settings().check_production()
    with pytest.raises(RuntimeError, match="WEBHOOK_SECRET"):
        settings(webhook_secret="").check_production()
    with pytest.raises(RuntimeError, match="https"):
        settings(public_base_url="http://localhost:8000").check_production()
    settings(bot_enabled=False, webhook_secret="").check_production()          # API only: no webhook needed
    settings(env="development", webhook_secret="").check_production()          # local polling stays allowed


# ───────── 8. one error handler; no sender is not a crash; a failed edit still tells the person ─────────
def test_bot_error_handler_missing_sender_and_failed_edit(client):
    from app.bot import handlers
    bot = FakeTelegram()
    msg = SimpleNamespace(chat=SimpleNamespace(id=4242), from_user=SimpleNamespace(id=4242, language_code="ru"))
    event = SimpleNamespace(update=SimpleNamespace(message=msg, callback_query=None, bot=None), exception=RuntimeError("boom"))
    assert run(handlers.on_error(event, bot)) is True
    assert bot.sent == [(4242, "Что-то пошло не так. Попробуй ещё раз.")]
    quiet = SimpleNamespace(update=SimpleNamespace(message=None, callback_query=None, bot=None), exception=RuntimeError("x"))
    assert run(handlers.on_error(quiet, bot)) is True and len(bot.sent) == 1   # no chat: nothing to say, no crash

    anon = AdminMsg(1)
    anon.from_user = None                                          # a channel post / anonymous sender
    for cmd in (handlers.cmd_privacy, handlers.cmd_paysupport):
        run(cmd(anon))
    assert len(anon.sent) == 2
    run(handlers.cmd_delete_me(anon))
    run(handlers.cmd_start(anon, SimpleNamespace(args=None)))
    assert len(anon.sent) == 2                                     # these need a person: silently skipped

    uid = person(0)

    async def stale_edit(text, **kw):
        raise RuntimeError("message can't be edited")
    q = SimpleNamespace(from_user=SimpleNamespace(id=uid, language_code="en"), data="del:yes", bot=bot,
                        message=SimpleNamespace(edit_text=stale_edit))
    q.answer = lambda *a, **k: asyncio.sleep(0)
    run(handlers.on_delete_choice(q))
    assert sql("SELECT count(*) FROM users WHERE telegram_id=:u", u=uid)[0][0] == 0
    assert bot.sent[-1][0] == uid and bot.sent[-1][1] in handlers.DELETE_DONE.values()   # a new message instead of the edit
