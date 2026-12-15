"""Coin packs for Telegram Stars (XTR). Behind STARS_ENABLED (default false). Nothing here is reachable while it is off,
except finishing a payment Telegram already took.

The path of one purchase:
  1. POST /api/stars/invoice  -> create_invoice_link: a `payments` row (status created) with payload "<user>:<pack>:<nonce>"
     and a Telegram invoice link (currency XTR, empty provider token). The amount comes from economy.PACKS, never the client.
  2. The app opens the link (Telegram.WebApp.openInvoice). Telegram asks the bot: pre_checkout_query -> check_pre_checkout.
  3. Telegram sends successful_payment -> receive_payment records it durably first (created -> received, with the unique
     charge id); settle() then credits the coins and marks it paid in ONE transaction (received -> paid), ledger reason
     purchase_<pack>. A duplicate update, two updates at once, or a crash between the two steps credits exactly once:
     the status flip is an atomic conditional UPDATE and reconcile() finishes anything left in `received`.
  4. Admin refund: refund() calls refundStarPayment, marks the row refunded and takes the coins back, never below zero.
Money that cannot be matched (wrong amount, unknown pack, wrong person) is stored as `review` and never credited.
"""
import contextlib
import logging
import re
import secrets
from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Payment, User
from app.services import economy

log = logging.getLogger(__name__)
PAYLOAD = re.compile(r"^(\d{1,15}):(s\d{2,5}):([A-Za-z0-9_-]{6,24})$")
INVOICE_TTL = timedelta(hours=48)
INVOICE_DAILY_CAP = 20          # invoices a person can start in a day
PAID_STATES = ("paid", "refunding", "refunded")

TITLE = {"en": "Astro Room coins", "ka": "Astro Room-ის მონეტები", "ru": "Монеты Astro Room"}
DESCRIPTION = {"en": "{coins} coins for readings in Astro Room", "ka": "{coins} მონეტა Astro Room-ში მკითხაობებისთვის",
               "ru": "{coins} монет для гаданий в Astro Room"}


class StarsError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def enabled() -> bool:
    return get_settings().stars_enabled


def parse_payload(payload: str | None) -> tuple[int, str, str] | None:
    m = PAYLOAD.match(payload or "")
    return (int(m.group(1)), m.group(2), m.group(3)) if m else None


def pack_list() -> list[dict]:
    return [{"id": k, **v} for k, v in economy.PACKS.items()]


# ───────── 1. the invoice ─────────
async def create_invoice_link(session: AsyncSession, bot, user: User, pack_id: str) -> str:
    if not enabled():
        raise StarsError("not_available")
    pack = economy.PACKS.get(pack_id)
    if pack is None:
        raise StarsError("unknown_pack")
    if not await economy.bump_counter(session, user.telegram_id, "stars:invoice", INVOICE_DAILY_CAP):
        raise StarsError("daily_quota")
    payload = f"{user.telegram_id}:{pack_id}:{secrets.token_urlsafe(9)}"
    session.add(Payment(user_id=user.telegram_id, pack=pack_id, stars=pack["stars"], coins=pack["coins"], payload=payload, status="created"))
    await session.commit()
    from aiogram.types import LabeledPrice
    lang = user.lang if user.lang in TITLE else "en"
    try:
        return await bot.create_invoice_link(
            title=TITLE[lang], description=DESCRIPTION[lang].format(coins=pack["coins"]), payload=payload, provider_token="",
            currency="XTR", prices=[LabeledPrice(label=f"{pack['coins']}", amount=pack["stars"])])
    except Exception as e:   # noqa: BLE001 - Telegram or the network: the unused row is harmless
        log.warning("createInvoiceLink failed: %s", type(e).__name__)
        raise StarsError("unavailable") from e


# ───────── 2. the pre-checkout answer ─────────
async def check_pre_checkout(session: AsyncSession, user_id: int, payload: str, currency: str, total_amount: int) -> tuple[bool, str]:
    """(ok, reason). Telegram wants the answer within 10 seconds, so this is only reads."""
    if not enabled():
        return False, "off"
    parsed = parse_payload(payload)
    if parsed is None:
        return False, "payload"
    uid, pack_id, _ = parsed
    pack = economy.PACKS.get(pack_id)
    if pack is None:
        return False, "pack"
    if uid != user_id:
        return False, "user"
    if currency != "XTR" or total_amount != pack["stars"]:
        return False, "amount"
    user = await session.get(User, user_id)
    if user is None or user.is_blocked:
        return False, "user"
    row = await session.scalar(select(Payment).where(Payment.payload == payload))
    if row is None or row.status != "created" or row.user_id != user_id or row.pack != pack_id or row.stars != pack["stars"]:
        return False, "invoice"
    if economy.utcnow() - row.created_at > INVOICE_TTL:
        return False, "expired"
    return True, ""


# ───────── 3. the payment arrived ─────────
async def receive_payment(session: AsyncSession, user_id: int, payload: str, charge_id: str, provider_charge_id: str | None,
                          currency: str, total_amount: int) -> str:
    """Step one: the payment is recorded durably (and the caller commits). 'received' | 'duplicate' | 'review'.
    Works whatever STARS_ENABLED says: the money is already taken."""
    if await session.scalar(select(Payment.id).where(Payment.telegram_payment_charge_id == charge_id)) is not None:
        return "duplicate"
    parsed = parse_payload(payload)
    pack = economy.PACKS.get(parsed[1]) if parsed else None
    row = await session.scalar(select(Payment).where(Payment.payload == payload)) if parsed else None
    matches = bool(pack and parsed[0] == user_id and currency == "XTR" and total_amount == pack["stars"]
                   and row is not None and row.user_id == user_id and row.pack == parsed[1] and row.stars == pack["stars"])
    note = f"unmatched: pack={'ok' if pack else 'unknown'} amount={total_amount} {currency}"
    try:
        if matches:
            res = await session.execute(update(Payment).where(Payment.id == row.id, Payment.status == "created").values(
                status="received", telegram_payment_charge_id=charge_id, provider_payment_charge_id=provider_charge_id))
            if res.rowcount == 1:
                return "received"
            winner = await session.scalar(select(Payment.telegram_payment_charge_id).where(Payment.id == row.id)
                                          .execution_options(populate_existing=True))
            if winner == charge_id:
                return "duplicate"   # another update of this same charge won
            # A second, different charge for an invoice already paid (two pre-checkouts passed at once): the Stars were
            # taken twice. Never credited; kept as `review` so the owner sees it and can refund it.
            log.warning("Stars: second charge %s for invoice %s, already paid by another charge", charge_id, row.id)
            note = f"second charge for invoice #{row.id}, already paid"
        if await session.get(User, user_id) is None:
            log.error("Stars payment from an unknown user could not be recorded: charge %s", charge_id)
            return "review"
        session.add(Payment(user_id=user_id, pack=(parsed[1] if parsed else "?")[:16], stars=int(total_amount), coins=0,
                            payload=f"review:{charge_id}"[:128], status="review", telegram_payment_charge_id=charge_id,
                            provider_payment_charge_id=provider_charge_id, note=note[:160]))
        await session.flush()
        log.error("Stars payment not credited, needs review: charge %s", charge_id)
        return "review"
    except IntegrityError:   # the same charge id arrived twice at the same moment
        await session.rollback()
        return "duplicate"


async def apply_received(session: AsyncSession, payment_id: int) -> bool:
    """Step two: coins + status in ONE transaction (the caller commits). False if someone already did it."""
    res = await session.execute(update(Payment).where(Payment.id == payment_id, Payment.status == "received")
                                .values(status="paid", paid_at=economy.utcnow()))
    if res.rowcount != 1:
        return False
    p = await session.get(Payment, payment_id)
    await economy.credit(session, p.user_id, p.coins, f"purchase_{p.pack}")
    return True


async def reconcile(session_factory, bot=None) -> int:
    """Finishes every payment left in `received` (a crash between the two steps) and, given the bot, every refund left in
    `refunding` (reconcile_refunds). Safe to run any time, any number of times."""
    done = await reconcile_refunds(session_factory, bot) if bot is not None else 0
    async with session_factory() as s:
        ids = (await s.scalars(select(Payment.id).where(Payment.status == "received"))).all()
    for pid in ids:
        async with session_factory() as s:
            if await apply_received(s, pid):
                await s.commit()
                done += 1
    return done


async def handle_successful_payment(session_factory, user_id: int, payload: str, charge_id: str, provider_charge_id: str | None,
                                    currency: str, total_amount: int) -> tuple[str, Payment | None]:
    """The whole of step 3 for the bot. Returns (outcome, payment): outcome 'credited' | 'duplicate' | 'review'."""
    async with session_factory() as s:
        outcome = await receive_payment(s, user_id, payload, charge_id, provider_charge_id, currency, total_amount)
        await s.commit()
    if outcome == "review":
        return "review", None
    async with session_factory() as s:
        row = await s.scalar(select(Payment).where(Payment.telegram_payment_charge_id == charge_id))
        if row is None:
            return "review", None
        credited = row.status == "received" and await apply_received(s, row.id)
        await s.commit()
        await s.refresh(row)
        return ("credited" if credited else "duplicate"), row


# ───────── 4. refunds (admin) ─────────
async def refund(session_factory, bot, charge_id: str) -> str:
    """'refunded' | 'unknown' | 'already' | 'not_paid' | 'failed'. The coins come back out of the balance, never below 0."""
    async with session_factory() as s:
        row = await s.scalar(select(Payment).where(Payment.telegram_payment_charge_id == charge_id))
        if row is None:
            return "unknown"
        if row.status == "refunded":
            return "already"
        # the start time lives in `note` (a paid row has none), so reconcile_refunds() can tell a crash from a refund in flight
        res = await s.execute(update(Payment).where(Payment.id == row.id, Payment.status == "paid").values(
            status="refunding", note=f"{REFUNDING_MARK}{economy.utcnow().isoformat()}"))
        await s.commit()
        if res.rowcount != 1:
            return "not_paid"
        pid = row.id
    try:
        ok = await bot.refund_star_payment(user_id=row.user_id, telegram_payment_charge_id=charge_id)
    except Exception as e:   # noqa: BLE001
        log.warning("refundStarPayment failed: %s", type(e).__name__)
        ok = False
    if not ok:
        await _settle_refund(session_factory, pid, "paid")
        return "failed"
    await _settle_refund(session_factory, pid, "refunded")
    return "refunded"


REFUNDING_MARK = "refunding since "
REFUND_STALE = timedelta(minutes=10)
TX_PAGE, TX_MAX_PAGES = 100, 50


async def _settle_refund(session_factory, pid: int, status: str, note: str | None = None) -> bool:
    """refunding -> paid | refunded | review, once (a conditional UPDATE). Only `refunded` takes the coins back, never below 0,
    in the same transaction as the status: either both happened or neither."""
    async with session_factory() as s:
        values = {"status": status, "note": note} | ({"refunded_at": economy.utcnow()} if status == "refunded" else {})
        res = await s.execute(update(Payment).where(Payment.id == pid, Payment.status == "refunding").values(**values))
        if res.rowcount != 1:
            return False
        if status == "refunded":
            p = await s.get(Payment, pid)
            uid, coins, pack = p.user_id, p.coins, p.pack
            for _ in range(3):   # never below zero; the balance may move meanwhile
                take = min(await economy.balance_of(s, uid), coins)
                if take == 0:
                    break
                res2 = await s.execute(update(User).where(User.telegram_id == uid, User.astro_coins >= take)
                                       .values(astro_coins=User.astro_coins - take))
                if res2.rowcount == 1:
                    from app.models import CoinTransaction
                    s.add(CoinTransaction(user_id=uid, amount=-take, reason=f"refund_{pack}"))
                    break
        await s.commit()
        return True


async def _refund_seen(bot, charge_id: str) -> bool | None:
    """Telegram's own word on one charge: True = refunded (a refund transaction carries the charge's id and a `receiver`),
    False = the charge is there and no refund after it, None = cannot tell (an error, or the history is longer than we read)."""
    seen_charge = False
    try:
        for page in range(TX_MAX_PAGES):
            txs = list(getattr(await bot.get_star_transactions(offset=page * TX_PAGE, limit=TX_PAGE), "transactions", None) or [])
            for t in txs:
                if getattr(t, "id", None) == charge_id:
                    if getattr(t, "receiver", None) is not None:
                        return True
                    seen_charge = True
            if len(txs) < TX_PAGE:
                return False if seen_charge else None
    except Exception as e:   # noqa: BLE001
        log.warning("getStarTransactions failed: %s", type(e).__name__)
    return None


async def reconcile_refunds(session_factory, bot) -> int:
    """Rows left in `refunding` for over REFUND_STALE (a process died between refundStarPayment and settling). Never calls
    refundStarPayment: Telegram's transaction list says whether the refund happened -> refunded (coins taken back) or paid
    (the admin may /refund again); when that cannot be told -> review."""
    cutoff = economy.utcnow() - REFUND_STALE
    async with session_factory() as s:
        rows = (await s.execute(select(Payment.id, Payment.telegram_payment_charge_id, Payment.note)
                                .where(Payment.status == "refunding"))).all()
    done = 0
    for pid, charge_id, note in rows:
        started = None
        if note and note.startswith(REFUNDING_MARK):
            with contextlib.suppress(ValueError):
                started = datetime.fromisoformat(note[len(REFUNDING_MARK):])
        if started is not None and started > cutoff:
            continue   # a refund may still be in flight
        seen = await _refund_seen(bot, charge_id) if charge_id else None
        if seen is True:
            moved = await _settle_refund(session_factory, pid, "refunded")
        elif seen is False:
            moved = await _settle_refund(session_factory, pid, "paid")
        else:
            moved = await _settle_refund(session_factory, pid, "review", "stuck in refunding: check the refund by hand")
            if moved:
                log.warning("Stars: payment %s stuck in refunding, moved to review", pid)
        done += moved
    return done


# ───────── the admin's view ─────────
async def audit(session_factory, bot) -> dict:
    """Charges Telegram knows about that this database does not: money that arrived while the app was down."""
    txs = await bot.get_star_transactions(offset=0, limit=100)
    ids = [t.id for t in getattr(txs, "transactions", []) if getattr(t, "id", None)]
    async with session_factory() as s:
        known = set((await s.scalars(select(Payment.telegram_payment_charge_id).where(Payment.telegram_payment_charge_id.in_(ids)))).all()) if ids else set()
    return {"checked": len(ids), "latest": ids[:5], "missing": [i for i in ids if i not in known]}


async def revenue(session: AsyncSession) -> dict:
    """Counts only: Stars taken today and in 30 days, paying people, packs sold. (Refunded ones are shown apart.)"""
    now = economy.utcnow()
    today0, month0 = now.replace(hour=0, minute=0, second=0, microsecond=0), now - timedelta(days=30)

    async def stars(since, states):
        return int(await session.scalar(select(func.coalesce(func.sum(Payment.stars), 0)).where(Payment.paid_at >= since, Payment.status.in_(states))) or 0)
    packs = (await session.execute(select(Payment.pack, func.count()).where(Payment.paid_at >= month0, Payment.status.in_(PAID_STATES))
                                   .group_by(Payment.pack))).all()
    return {"today": await stars(today0, ("paid", "refunding")), "days30": await stars(month0, ("paid", "refunding")),
            "refunded30": await stars(month0, ("refunded",)),
            "payers30": int(await session.scalar(select(func.count(func.distinct(Payment.user_id))).where(
                Payment.paid_at >= month0, Payment.status.in_(PAID_STATES))) or 0),
            "packs30": {k: n for k, n in packs}, "review": int(await session.scalar(select(func.count()).select_from(Payment).where(Payment.status == "review")) or 0)}
