"""Phase 9: coin packs for Telegram Stars, with a fake Telegram. Nothing here calls Telegram. The flag is off by default."""
import asyncio
from types import SimpleNamespace

import pytest

from tests.test_api import auth, client, offline_geocoding  # noqa: F401  (fixtures)
from tests.test_economy import balance, ledger, person, sql, _keep_client  # noqa: F401


def run(coro):
    return asyncio.run(coro)


class FakeTelegram:
    """The few Bot API calls the Stars code makes."""

    def __init__(self, refund_ok=True):
        self.invoices, self.refunds, self.sent, self.refund_ok = [], [], [], refund_ok
        self.star_transactions = []

    async def create_invoice_link(self, **kw):
        self.invoices.append(kw)
        return f"https://t.me/$fake_invoice_{len(self.invoices)}"

    async def refund_star_payment(self, user_id, telegram_payment_charge_id):
        self.refunds.append((user_id, telegram_payment_charge_id))
        if self.refund_ok is not True:
            raise RuntimeError("telegram said no")
        return True

    async def get_star_transactions(self, offset=0, limit=100):
        return SimpleNamespace(transactions=[SimpleNamespace(id=i) for i in self.star_transactions])

    async def send_message(self, uid, text, **kw):
        self.sent.append((uid, text))


@pytest.fixture
def stars_on(monkeypatch, client):
    from app.config import get_settings
    bot = FakeTelegram()
    monkeypatch.setattr(get_settings(), "stars_enabled", True)
    monkeypatch.setattr(client.app.state, "bot", bot, raising=False)
    return bot


def invoice(client, uid, pack="s150"):
    return client.post("/api/stars/invoice", headers=auth(uid), json={"pack": pack})


def payment_rows(uid):
    return sql("SELECT pack, stars, coins, status, telegram_payment_charge_id, payload FROM payments WHERE user_id=:u ORDER BY id", u=uid)


def pay(uid, payload, charge, amount, currency="XTR"):
    from app.db import SessionLocal
    from app.services import stars
    return run(stars.handle_successful_payment(SessionLocal, uid, payload, charge, "prov-" + charge, currency, amount))


def pre_checkout(uid, payload, amount, currency="XTR"):
    from app.db import SessionLocal
    from app.services import stars

    async def go():
        async with SessionLocal() as s:
            return await stars.check_pre_checkout(s, uid, payload, currency, amount)
    return run(go())


def payload_of(uid):
    return payment_rows(uid)[-1][5]


# ───────── off by default ─────────
def test_flag_is_off_by_default_and_nothing_is_reachable(client):
    from app.config import get_settings
    from pathlib import Path
    assert get_settings().stars_enabled is False
    assert 'value: "false"' in Path("render.yaml").read_text(encoding="utf-8").split("STARS_ENABLED")[1].splitlines()[1]
    uid = person(500)
    r = invoice(client, uid)
    assert r.status_code == 404 and r.json()["detail"]["code"] == "not_available"
    assert not payment_rows(uid)
    w = client.get("/api/user/wallet", headers=auth(uid)).json()
    assert w["stars"] == {"enabled": False, "packs": []} and len(w["soon"]["packs"]) == 4        # "coming soon", as before
    assert w["soon"]["circle"]["stars"] == 299 and "circle" not in str(w["stars"])                # the Circle is shown as soon, never sold
    ok, why = pre_checkout(uid, f"{uid}:s150:abcdefgh", 150)
    assert (ok, why) == (False, "off")


def test_pack_table_is_the_owners_numbers():
    from app.services.economy import PACKS
    assert {k: (v["stars"], v["coins"]) for k, v in PACKS.items()} == {"s50": (50, 100), "s150": (150, 330), "s400": (400, 950), "s1000": (1000, 2600)}


# ───────── the happy path ─────────
def test_happy_path_invoice_precheckout_payment_credit(client, stars_on):
    uid = person(10)
    r = invoice(client, uid, "s150")
    assert r.status_code == 200 and r.json()["link"].startswith("https://t.me/") and (r.json()["stars"], r.json()["coins"]) == (150, 330)
    sent = stars_on.invoices[0]
    assert sent["currency"] == "XTR" and sent["provider_token"] == "" and sent["prices"][0].amount == 150      # the server's amount
    payload = payload_of(uid)
    assert payload.startswith(f"{uid}:s150:") and len(payload) <= 128
    assert payment_rows(uid)[0][3] == "created"
    assert pre_checkout(uid, payload, 150) == (True, "")
    assert balance(uid) == 10                                                                                # nothing before payment
    outcome, row = pay(uid, payload, "chg-1", 150)
    assert outcome == "credited" and row.coins == 330
    assert balance(uid) == 340 and ledger(uid, "purchase_%") == [(330, "purchase_s150")]
    assert payment_rows(uid)[0][3:5] == ("paid", "chg-1")
    w = client.get("/api/user/wallet", headers=auth(uid)).json()
    assert w["stars"]["enabled"] and [(p["id"], p["stars"], p["coins"]) for p in w["stars"]["packs"]][1] == ("s150", 150, 330)


def test_the_client_cannot_name_a_price_or_an_unknown_pack(client, stars_on):
    uid = person(0)
    assert invoice(client, uid, "s77").status_code == 400
    assert invoice(client, uid, "s1000").json()["coins"] == 2600
    r = client.post("/api/stars/invoice", headers=auth(uid), json={"pack": "s50", "stars": 1, "coins": 99999})
    assert r.status_code == 200 and r.json()["coins"] == 100 and stars_on.invoices[-1]["prices"][0].amount == 50
    assert client.post("/api/stars/invoice", json={"pack": "s50"}).status_code == 401                         # needs a login


def test_invoice_daily_cap(client, stars_on):
    uid = person(0)
    codes = [invoice(client, uid, "s50").status_code for _ in range(22)]
    assert codes[:20] == [200] * 20 and codes[20:] == [429, 429]


# ───────── duplicates, concurrency, bad money ─────────
def test_a_duplicate_successful_payment_credits_once(client, stars_on):
    uid = person(0)
    invoice(client, uid, "s400")
    payload = payload_of(uid)
    assert pay(uid, payload, "chg-dup", 400)[0] == "credited"
    for _ in range(3):
        assert pay(uid, payload, "chg-dup", 400)[0] == "duplicate"
    assert balance(uid) == 950 and ledger(uid, "purchase_%") == [(950, "purchase_s400")]
    assert len(payment_rows(uid)) == 1


def test_concurrent_updates_of_one_payment_credit_once(client, stars_on):
    from app.db import SessionLocal
    from app.services import stars
    uid = person(0)
    invoice(client, uid, "s150")
    payload = payload_of(uid)

    async def race():
        return await asyncio.gather(*[stars.handle_successful_payment(SessionLocal, uid, payload, "chg-race", None, "XTR", 150) for _ in range(6)])
    results = run(race())
    assert [o for o, _ in results].count("credited") == 1
    assert balance(uid) == 330 and ledger(uid, "purchase_%") == [(330, "purchase_s150")]


def test_wrong_amount_or_payload_is_never_credited(client, stars_on):
    uid, other = person(0), person(0)
    invoice(client, uid, "s400")
    payload = payload_of(uid)
    assert pre_checkout(uid, payload, 1) == (False, "amount")                                                # asked for less than the pack costs
    assert pre_checkout(uid, payload, 400, "USD") == (False, "amount")
    assert pre_checkout(other, payload, 400) == (False, "user")                                              # someone else's invoice
    assert pre_checkout(uid, "not a payload", 400) == (False, "payload")
    assert pre_checkout(uid, f"{uid}:s77:abcdefgh", 400) == (False, "pack")                                  # an unknown pack
    assert pre_checkout(uid, f"{uid}:s400:neverissued1", 400) == (False, "invoice")                           # a nonce we never made
    # money that arrived anyway (forged or mismatched) is recorded for the owner and not credited
    assert pay(uid, payload, "chg-low", 1)[0] == "review"
    assert pay(uid, f"{uid}:s400:neverissued1", "chg-fake", 400)[0] == "review"
    assert pay(other, payload, "chg-theft", 400)[0] == "review"
    assert pay(uid, "garbage", "chg-garbage", 400)[0] == "review"
    assert balance(uid) == 0 and balance(other) == 0 and not ledger(uid, "purchase_%")
    rows = payment_rows(uid)
    assert [r[3] for r in rows].count("review") == 3 and rows[0][3] == "created"                              # the real invoice stays unpaid
    assert pay(uid, payload, "chg-ok", 400)[0] == "credited" and balance(uid) == 950                          # and still works afterwards


def test_a_payment_already_taken_is_credited_even_if_the_flag_was_turned_off(client, stars_on, monkeypatch):
    from app.config import get_settings
    uid = person(0)
    invoice(client, uid, "s50")
    payload = payload_of(uid)
    monkeypatch.setattr(get_settings(), "stars_enabled", False)                                               # the kill switch, mid-flight
    assert pre_checkout(uid, payload, 50) == (False, "off")                                                    # no NEW payment goes through
    assert pay(uid, payload, "chg-late", 50)[0] == "credited" and balance(uid) == 100                          # one that was already taken does


# ───────── crash between payment and credit ─────────
def test_crash_between_payment_and_credit_is_retried_safely(client, stars_on, monkeypatch):
    from app.db import SessionLocal
    from app.services import stars
    uid = person(0)
    invoice(client, uid, "s150")
    payload = payload_of(uid)
    real = stars.apply_received

    async def crash(session, pid):
        raise RuntimeError("process died after recording the payment")
    monkeypatch.setattr(stars, "apply_received", crash)
    with pytest.raises(RuntimeError):
        pay(uid, payload, "chg-crash", 150)
    assert payment_rows(uid)[0][3] == "received" and balance(uid) == 0                                          # recorded, not yet credited
    monkeypatch.setattr(stars, "apply_received", real)
    assert run(stars.reconcile(SessionLocal)) == 1                                                              # the next start finishes it
    assert balance(uid) == 330 and payment_rows(uid)[0][3] == "paid"
    assert run(stars.reconcile(SessionLocal)) == 0 and pay(uid, payload, "chg-crash", 150)[0] == "duplicate"
    assert balance(uid) == 330 and ledger(uid, "purchase_%") == [(330, "purchase_s150")]


def test_a_credit_that_fails_leaves_no_half_state(client, stars_on, monkeypatch):
    """Status and coins move in one transaction: if the credit itself fails, the payment is still `received` (retried later)."""
    from app.services import economy
    uid = person(0)
    invoice(client, uid, "s50")

    async def boom(*a, **k):
        raise RuntimeError("db hiccup")
    monkeypatch.setattr(economy, "credit", boom)
    with pytest.raises(RuntimeError):
        pay(uid, payload_of(uid), "chg-half", 50)
    assert payment_rows(uid)[0][3] == "received" and balance(uid) == 0


# ───────── refunds ─────────
def test_admin_refund_takes_the_coins_back_and_never_below_zero(client, stars_on):
    from app.db import SessionLocal
    from app.services import stars
    uid = person(0)
    invoice(client, uid, "s150")
    pay(uid, payload_of(uid), "chg-r1", 150)
    assert balance(uid) == 330
    assert run(stars.refund(SessionLocal, stars_on, "chg-r1")) == "refunded"
    assert stars_on.refunds == [(uid, "chg-r1")] and balance(uid) == 0
    assert ledger(uid, "refund_%") == [(-330, "refund_s150")] and payment_rows(uid)[0][3] == "refunded"
    assert run(stars.refund(SessionLocal, stars_on, "chg-r1")) == "already" and len(stars_on.refunds) == 1
    assert run(stars.refund(SessionLocal, stars_on, "nope")) == "unknown"
    # the coins were partly spent: only what is left is taken, the balance stops at 0
    invoice(client, uid, "s400")
    pay(uid, payload_of(uid), "chg-r2", 400)
    sql("UPDATE users SET astro_coins=120 WHERE telegram_id=:u", u=uid)
    assert run(stars.refund(SessionLocal, stars_on, "chg-r2")) == "refunded" and balance(uid) == 0
    assert ledger(uid, "refund_s400") == [(-120, "refund_s400")]


def test_a_refund_telegram_refuses_changes_nothing(client, stars_on):
    from app.db import SessionLocal
    from app.services import stars
    uid = person(0)
    invoice(client, uid, "s50")
    pay(uid, payload_of(uid), "chg-no", 50)
    stars_on.refund_ok = "fail"
    assert run(stars.refund(SessionLocal, stars_on, "chg-no")) == "failed"
    assert balance(uid) == 100 and payment_rows(uid)[0][3] == "paid" and not ledger(uid, "refund_%")           # still refundable later
    stars_on.refund_ok = True
    assert run(stars.refund(SessionLocal, stars_on, "chg-no")) == "refunded"


def test_a_review_row_cannot_be_refunded_as_paid(client, stars_on):
    from app.db import SessionLocal
    from app.services import stars
    uid = person(0)
    pay(uid, "garbage", "chg-rev", 99)
    assert run(stars.refund(SessionLocal, stars_on, "chg-rev")) == "not_paid"


# ───────── the bot's side, /stats, audit, deletion ─────────
class Query:
    def __init__(self, uid, payload, amount, currency="XTR"):
        self.from_user = SimpleNamespace(id=uid, language_code="en")
        self.invoice_payload, self.total_amount, self.currency, self.answers = payload, amount, currency, []

    async def answer(self, ok, error_message=None):
        self.answers.append((ok, error_message))


def test_bot_handlers_answer_pre_checkout_and_credit_on_payment(client, stars_on):
    from app.bot import handlers
    uid = person(0)
    client.patch("/api/user/profile", headers=auth(uid), json={"lang": "en"})
    invoice(client, uid, "s150")
    payload = payload_of(uid)
    good, bad = Query(uid, payload, 150), Query(uid, payload, 149)
    run(handlers.on_pre_checkout(good)); run(handlers.on_pre_checkout(bad))
    assert good.answers == [(True, None)] and bad.answers[0][0] is False and "Nothing was charged" in bad.answers[0][1]
    msg = SimpleNamespace(from_user=SimpleNamespace(id=uid, language_code="en"), answers=[],
                          successful_payment=SimpleNamespace(invoice_payload=payload, telegram_payment_charge_id="chg-bot", provider_payment_charge_id="p", currency="XTR", total_amount=150))

    async def answer(text, **kw):
        msg.answers.append(text)
    msg.answer = answer
    run(handlers.on_successful_payment(msg))
    run(handlers.on_successful_payment(msg))                                                                   # Telegram resends: still once
    assert balance(uid) == 330 and msg.answers == ["✨ +330 coins are yours. Thank you."]


def test_stats_report_stars_revenue_and_audit(client, stars_on):
    from app.db import SessionLocal
    from app.services import report, stars
    a, b = person(0), person(0)
    for uid, pack, charge in ((a, "s50", "chg-s1"), (a, "s150", "chg-s2"), (b, "s1000", "chg-s3")):
        invoice(client, uid, pack)
        pay(uid, payload_of(uid), charge, int(pack[1:]))
    pay(a, "garbage", "chg-s4", 5)                                                                             # one needing review
    run(stars.refund(SessionLocal, stars_on, "chg-s3"))

    async def go():
        async with SessionLocal() as s:
            return await report.build(s)
    data = run(go())
    sv = data["stars"]
    assert sv["today"] >= 200 and sv["days30"] >= 200 and sv["payers30"] >= 2 and sv["refunded30"] >= 1000 and sv["review"] >= 1
    assert sv["packs30"].get("s50", 0) >= 1 and sv["packs30"].get("s150", 0) >= 1
    text = report.format_text(data)
    assert "Stars:" in text and "to review" in text and "chg-" not in text and str(a) not in text                # counts, no ids
    stars_on.star_transactions = ["chg-s1", "chg-unknown-1", "chg-unknown-2"]
    res = run(stars.audit(SessionLocal, stars_on))
    assert res["checked"] == 3 and res["missing"] == ["chg-unknown-1", "chg-unknown-2"]


def test_erasing_a_payer_keeps_the_payment_without_the_person(client, stars_on):
    from app.services import erasure
    from app.db import SessionLocal
    uid = person(0)
    invoice(client, uid, "s50")
    pay(uid, payload_of(uid), "chg-erase", 50)

    async def go():
        async with SessionLocal() as s:
            res = await erasure.delete_personal_data(s, uid)
            await s.commit()
            return res
    res = run(go())
    assert res["kept_anonymised"]["payments"] == 1
    row = sql("SELECT user_id, stars, coins, status, payload, telegram_payment_charge_id FROM payments WHERE telegram_payment_charge_id='chg-erase'")[0]
    assert row[0] < 0 and row[0] != -uid and row[1:4] == (50, 100, "paid") and str(uid) not in row[4] and row[4].startswith("deleted:")


def test_the_status_flip_alone_makes_the_credit_happen_once(client, stars_on):
    """Even if two workers both reach the credit step, the conditional UPDATE lets only one through."""
    from app.db import SessionLocal
    from app.services import stars
    uid = person(0)
    invoice(client, uid, "s150")
    payload = payload_of(uid)

    async def go():
        async with SessionLocal() as s:
            assert await stars.receive_payment(s, uid, payload, "chg-flip", None, "XTR", 150) == "received"
            await s.commit()
            from sqlalchemy import select
            from app.models import Payment
            pid = await s.scalar(select(Payment.id).where(Payment.user_id == uid))

        async def one():
            async with SessionLocal() as s:
                ok = await stars.apply_received(s, pid)
                await s.commit()
                return ok
        return await asyncio.gather(*[one() for _ in range(5)])
    results = run(go())
    assert results.count(True) == 1 and balance(uid) == 330 and ledger(uid, "purchase_%") == [(330, "purchase_s150")]


def test_paysupport_command_for_bots_with_payments(client, monkeypatch):
    from app.bot import handlers
    from app.config import get_settings
    uid = person(0)
    client.patch("/api/user/profile", headers=auth(uid), json={"lang": "en"})

    class M:
        from_user = SimpleNamespace(id=uid, language_code="en")
        sent = []

        async def answer(self, text, **kw):
            self.sent.append(text)
    m = M()
    run(handlers.cmd_paysupport(m))
    assert "being set up" in m.sent[0]
    monkeypatch.setattr(get_settings(), "support_contact", "@helper_example")
    m2 = M(); m2.sent = []
    run(handlers.cmd_paysupport(m2))
    assert "@helper_example" in m2.sent[0] and "Telegram's rules for Stars" in m2.sent[0]
