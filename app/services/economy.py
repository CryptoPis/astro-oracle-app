"""The coin economy: what readings cost, how coins are earned, and the ledger every change goes through.

Rules (docs/ECONOMY_PROPOSAL.md, approved):
- Prices live only here (PRICES); the Mini App shows what the server sends and never sends a price.
- A reading is paid only after its answer is good: `bill()` holds the price first (one conditional UPDATE, 402 if short),
  the station calls `b.ok()` once the AI answer is accepted, and the ledger records the spend when the block ends. An AI
  error, a refused photo or a cancelled request gives the held coins and the free slot back.
- Daily free uses (sphere, astrologer) are action_counters rows ("free:<item>"), like every other daily limit.
- Stations no longer pay coins. Coins come from: the welcome bonus, the chest (+ streak bonuses), invites, one-time
  quests and sharing to a story once a day.
- Every balance change writes a coin_transactions row; claims are single conditional UPDATEs (no double claims).
"""
import contextvars
import hashlib
import logging
import random
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import case, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import ActionCounter, CoinTransaction, Reading, Referral, User

log = logging.getLogger(__name__)

# ── earning ──
WELCOME_BONUS = 100
CHEST_MIN, CHEST_MAX = 10, 25
STREAK_REWARDS = {3: 10, 7: 25, 30: 75}        # on top of the day's chest
QUESTS = {"channel": 30, "profile": 20}         # once per person
SHARE_REWARD = 10                               # sharing a reading to a story, once a day
REFERRAL_REWARD_INVITER = 50                    # both paid when the invited friend finishes a first reading
REFERRAL_REWARD_NEW = 50
NEWYEAR_GIFT = 100                              # the New Year chest: once a year, inside the season (core/newyear.py)
NEWYEAR_REFERRAL_FACTOR = 2                     # an invite paid inside the New Year season pays both sides double

# ── prices: coins per reading ──
PRICES = {"horoscope_week": 10, "horoscope_month": 20, "tarot_single": 5, "tarot_three": 15, "sphere": 5,
          "advisor": 10, "dream": 20, "numerology": 20, "compat": 25, "aura": 30, "coffee": 30, "kundli": 60,
          "compat_pair": 40,   # Two candles: the deep reading, paid by one of the two, seen by both
          "tarot_year": 30}    # the New Year spread (12 cards, one per month): free inside the season
FREE_DAILY = {"sphere": 1, "advisor": 1}        # free uses a day before the price applies
# Always free (they still go through bill(), so a first reading counts for an invite): the own sign's day horoscope,
# the card of the day (one a day, tarot_daily), the moon ritual. Other signs' horoscopes are shared texts, also free.
ALWAYS_FREE = ("horoscope_day", "tarot_daily", "moon")

# Coin packs sold for Telegram Stars (the owner's final numbers). The ONLY place amounts are defined: the invoice, the
# pre-checkout answer and the credit all read this table and never trust an amount from the client.
PACKS = {"s50": {"stars": 50, "coins": 100}, "s150": {"stars": 150, "coins": 330},
         "s400": {"stars": 400, "coins": 950}, "s1000": {"stars": 1000, "coins": 2600}}

# Medea's Circle: the owner's approved numbers. Recorded only, the feature is not built and never for sale yet.
CIRCLE_PRICE_STARS = 299
CIRCLE_PERIOD_DAYS = 30
CIRCLE_DAILY_COINS = 20
CIRCLE_DISCOUNT_PCT = 30
CIRCLE_ASTROLOGER_FREE_PER_DAY = 15

# Shown on the "not enough coins" parchment: the packs as "coming soon" while STARS_ENABLED is false (the app shows them as
# buttons when it is true); Medea's Circle is not built and is never for sale.
COMING_SOON = {"packs": [{"stars": p["stars"], "coins": p["coins"]} for p in PACKS.values()],
               "circle": {"stars": CIRCLE_PRICE_STARS, "days": CIRCLE_PERIOD_DAYS, "daily_coins": CIRCLE_DAILY_COINS,
                          "discount": CIRCLE_DISCOUNT_PCT}}

# Hard caps on paid AI calls per user per day (cost control, separate from prices)
AI_DAILY_CAPS = {"tarot": 10, "dream": 10, "advisor": 15, "horoscope": 40, "vision": 8, "compat": 10, "compat_pair": 10, "kundli": 5,
                 "energy": 3}

ONCE_DAY = date(2000, 1, 1)   # the "day" of one-time action_counters rows (quests): the unique key blocks a second claim


# ── the day ──
# "Today" is the person's own calendar day: during a request the server sets their timezone (use_timezone, called by
# security.current_user) and every day boundary (the card of the day, the day's horoscope, the free daily uses, the chest,
# the streak) follows it. Background jobs have no person and use UTC. The name is historic: tests and call sites use it.
_day_tz: contextvars.ContextVar[ZoneInfo | None] = contextvars.ContextVar("day_tz", default=None)
CLAIM_GAP_HOURS = 20          # a chest cannot be opened again sooner than this after the last one, whatever the clock says
TZ_CHANGE_DAYS = 7            # a person's timezone can change once in this many days


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)   # the one clock the day logic reads (tests move it)


def utcnow() -> datetime:
    """Naive UTC, like the database's timestamps."""
    return _now_utc().replace(tzinfo=None)


def valid_timezone(name: str | None) -> str | None:
    """An IANA name the server knows ('Asia/Tbilisi'), else None. Never raises on garbage."""
    if not name or len(name) > 64 or not all(c.isalnum() or c in "_+-/" for c in name):
        return None
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return None
    return name


def use_timezone(name: str | None) -> None:
    """Makes today_utc() follow this timezone for the rest of the request (UTC when unknown)."""
    _day_tz.set(ZoneInfo(name) if valid_timezone(name) else None)


def today_utc() -> date:
    return _now_utc().astimezone(_day_tz.get() or timezone.utc).date()


def propose_timezone(user: User, name: str | None) -> bool:
    """The client reports its timezone with every request. The first one is taken; a different one replaces it only if the
    last change was at least TZ_CHANGE_DAYS ago (changing it to chase a new "day" is the farming this prevents).
    Returns True if the user row changed (the caller commits)."""
    name = valid_timezone(name)
    if name is None or name == user.tz:
        return False
    now = utcnow()
    if user.tz is not None:
        if user.tz_changed_at is not None and now - user.tz_changed_at < timedelta(days=TZ_CHANGE_DAYS):
            return False
        user.tz_changed_at = now
    user.tz = name
    return True


def _insert(session: AsyncSession):
    if session.bind.dialect.name == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    else:
        from sqlalchemy.dialects.sqlite import insert
    return insert


async def credit(session: AsyncSession, user_id: int, amount: int, reason: str) -> None:
    if amount == 0:
        return
    await session.execute(update(User).where(User.telegram_id == user_id)
                          .values(astro_coins=User.astro_coins + amount))
    session.add(CoinTransaction(user_id=user_id, amount=amount, reason=reason))


async def balance_of(session: AsyncSession, user_id: int) -> int:
    return await session.scalar(select(User.astro_coins).where(User.telegram_id == user_id)) or 0


async def bump_counter(session: AsyncSession, user_id: int, action: str, cap: int, day: date | None = None) -> bool:
    """Atomically increments the day's counter if it's below cap. Returns True if allowed."""
    day = day or today_utc()
    insert = _insert(session)
    await session.execute(insert(ActionCounter)
                          .values(user_id=user_id, action=action, day=day, count=0)
                          .on_conflict_do_nothing(index_elements=["user_id", "action", "day"]))
    res = await session.execute(
        update(ActionCounter)
        .where(ActionCounter.user_id == user_id, ActionCounter.action == action,
               ActionCounter.day == day, ActionCounter.count < cap)
        .values(count=ActionCounter.count + 1))
    return res.rowcount == 1


async def release_counter(session: AsyncSession, user_id: int, action: str) -> None:
    """Gives a quota slot back, e.g. when the AI call failed."""
    await session.execute(
        update(ActionCounter)
        .where(ActionCounter.user_id == user_id, ActionCounter.action == action,
               ActionCounter.day == today_utc(), ActionCounter.count > 0)
        .values(count=ActionCounter.count - 1))


async def counter_value(session: AsyncSession, user_id: int, action: str, day: date | None = None) -> int:
    res = await session.scalar(select(ActionCounter.count).where(
        ActionCounter.user_id == user_id, ActionCounter.action == action,
        ActionCounter.day == (day or today_utc())))
    return res or 0


async def consume_ai_quota(session: AsyncSession, user_id: int, kind: str) -> bool:
    return await bump_counter(session, user_id, f"ai:{kind}", AI_DAILY_CAPS[kind])


# ───────────────────────── paying for a reading ─────────────────────────
class NotEnoughCoins(Exception):
    def __init__(self, item: str, price: int, balance: int):
        super().__init__(item)
        self.item, self.price, self.balance = item, price, balance


class InProgress(Exception):
    """The same reading is already being made for this person (a double tap)."""


_inflight: set[tuple[int, str]] = set()


class Bill:
    """One reading's payment. The station calls ok() once its answer is good; `receipt` is filled when the block ends."""

    def __init__(self, user_id: int, item: str, price: int, free: bool, owned: bool):
        self.user_id, self.item, self.price, self.free, self.owned = user_id, item, price, free, owned
        self.done = False
        self.receipt: dict | None = None

    def ok(self) -> None:
        self.done = True


def charging_on() -> bool:
    """The kill switch: ECONOMY_CHARGING=false makes every reading free (no charge, no 402). An env change on Render
    restarts the service without a new build."""
    return get_settings().economy_charging


async def free_left(session: AsyncSession, user_id: int) -> dict:
    return {k: max(0, n - await counter_value(session, user_id, f"free:{k}")) for k, n in FREE_DAILY.items()}


async def _give_back(session: AsyncSession, user_id: int, item: str) -> None:
    try:
        await release_counter(session, user_id, f"free:{item}")
        await session.commit()
    except Exception:   # the request is failing anyway; never hide its own error behind this one
        log.exception("could not give the free slot back")


async def _hold(session: AsyncSession, user_id: int, item: str, price: int) -> None:
    """Takes the price off the balance before any work, in ONE conditional UPDATE (never below zero), and commits it: two
    readings at once (any items, any number of processes) can never both be paid by the same coins. The ledger row is
    written only when the reading succeeds (_settle); a failed reading gets the hold back (_release_hold)."""
    res = await session.execute(update(User).where(User.telegram_id == user_id, User.astro_coins >= price)
                                .values(astro_coins=User.astro_coins - price))
    if res.rowcount != 1:
        raise NotEnoughCoins(item, price, await balance_of(session, user_id))
    await session.commit()


async def _release_hold(session: AsyncSession, user_id: int, price: int) -> None:
    for _ in range(2):   # the request is failing anyway; the coins must come back even if its transaction broke
        try:
            await session.execute(update(User).where(User.telegram_id == user_id).values(astro_coins=User.astro_coins + price))
            await session.commit()
            return
        except Exception:
            log.exception("could not give a held price back")
            await session.rollback()


async def _settle(session: AsyncSession, b: Bill) -> None:
    charged = 0
    if b.price:   # the coins were taken by _hold before the reading; this records it
        session.add(CoinTransaction(user_id=b.user_id, amount=-b.price, reason=f"spend_{b.item}"))
        charged = b.price
    await bump_counter(session, b.user_id, f"done:{b.item}", 10_000)   # practices this week
    await pay_referral(session, b.user_id)
    b.receipt = {"item": b.item, "price": PRICES.get(b.item, 0), "charged": charged, "free": b.free, "owned": b.owned,
                 "balance": await balance_of(session, b.user_id)}
    if b.item in FREE_DAILY:
        b.receipt["free_left"] = (await free_left(session, b.user_id))[b.item]


@asynccontextmanager
async def bill(session: AsyncSession, user_id: int, item: str, *, owned: bool = False):
    """Pays for one reading: today's free use first, else PRICES[item]; nothing for `owned` (re-opening a reading the
    person already paid for) or ALWAYS_FREE items. Raises NotEnoughCoins before any work, InProgress on a double tap.
    Coins move only if the block calls b.ok() and ends without an error."""
    key = (user_id, item)
    if key in _inflight:
        raise InProgress()
    _inflight.add(key)   # before any await: a second tap must see it at once
    free, held = False, 0
    try:
        priced = item in PRICES and not owned and charging_on()
        free = priced and item in FREE_DAILY and await bump_counter(session, user_id, f"free:{item}", FREE_DAILY[item])
        price = PRICES[item] if priced and not free else 0
        if price:
            await _hold(session, user_id, item, price)   # 402 here, before any work, if the coins are not there
            held = price
        b = Bill(user_id, item, price, free, owned)
        yield b
        if b.done:
            await _settle(session, b)   # still marked in progress: a tap now waits for the coins to move
            held = 0
        elif free:
            await _give_back(session, user_id, item)
        elif held:
            await _release_hold(session, user_id, held)
            held = 0
    except BaseException:
        if free:
            await _give_back(session, user_id, item)
        if held:
            await _release_hold(session, user_id, held)
        raise
    finally:
        _inflight.discard(key)


async def pay_referral(session: AsyncSession, invitee_id: int) -> bool:
    """An invite pays both sides once the friend finishes a first reading (any station, free ones too).
    The conditional UPDATE makes it happen once even if two readings end at the same moment."""
    inviter = await session.scalar(select(Referral.inviter_id).where(Referral.invitee_id == invitee_id,
                                                                     Referral.rewarded.is_(False)))
    if inviter is None:
        return False
    res = await session.execute(update(Referral).where(Referral.invitee_id == invitee_id, Referral.rewarded.is_(False))
                                .values(rewarded=True))
    if res.rowcount != 1:
        return False
    k = NEWYEAR_REFERRAL_FACTOR if newyear_on() else 1
    await credit(session, inviter, REFERRAL_REWARD_INVITER * k, "referral_inviter")
    await credit(session, invitee_id, REFERRAL_REWARD_NEW * k, "referral_new")
    return True


def newyear_on() -> bool:
    """Inside the New Year season (20 December .. 14 January, the person's own day)."""
    from app.core.newyear import season
    return season(today_utc())["on"]


def referral_rewards() -> dict:
    """What an invite pays today (doubled inside the New Year season): the app shows these numbers."""
    k = NEWYEAR_REFERRAL_FACTOR if newyear_on() else 1
    return {"inviter": REFERRAL_REWARD_INVITER * k, "new": REFERRAL_REWARD_NEW * k, "boosted": k > 1}


# ── owning a reading: re-opening it is free ──
def period_start(period: str, day: date) -> date:
    return {"day": day, "week": week_start(day), "month": day.replace(day=1)}[period]


def birth_key(user: User) -> str:
    """Who the natal chart is for: the same birth data is the same paid chart, in any language."""
    raw = f"{user.birth_date}|{user.birth_time}|{(user.birth_city or '').strip().lower()}"
    return "b:" + hashlib.sha256(raw.encode()).hexdigest()[:30]


async def owns(session: AsyncSession, user_id: int, kind: str, variant: str, day: date | None = None) -> bool:
    q = select(Reading.id).where(Reading.user_id == user_id, Reading.kind == kind, Reading.variant == variant)
    if day is not None:
        q = q.where(Reading.day == day)
    return await session.scalar(q.limit(1)) is not None


# ───────────────────────── earning ─────────────────────────
def chest_roll() -> int:
    """The day's chest: 10-25 coins, weighted toward the low end (about 15 on average)."""
    return min(CHEST_MAX, CHEST_MIN + int((CHEST_MAX - CHEST_MIN + 1) * random.random() ** 2))


async def claim_once(session: AsyncSession, user_id: int, key: str, amount: int, reason: str) -> bool:
    """A one-time reward (a quest): the action_counters unique key makes a second claim impossible."""
    if not await bump_counter(session, user_id, f"once:{key}", 1, day=ONCE_DAY):
        return False
    await credit(session, user_id, amount, reason)
    return True


async def claimed_once(session: AsyncSession, user_id: int, key: str) -> bool:
    return await counter_value(session, user_id, f"once:{key}", day=ONCE_DAY) > 0


async def share_reward(session: AsyncSession, user_id: int) -> int:
    """Sharing a reading to a story: SHARE_REWARD once a day."""
    if not await bump_counter(session, user_id, "earn:share", 1):
        return 0
    await credit(session, user_id, SHARE_REWARD, "share_story")
    return SHARE_REWARD


# Soft streak: one missed day per ISO week is forgiven automatically (a "freeze"). The use is recorded as an
# action_counters row (action "streak_freeze", day = Monday of the week), so no table changes are needed.
FREEZE_ACTION = "streak_freeze"


def week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())


async def freeze_used_this_week(session: AsyncSession, user_id: int, today: date | None = None) -> bool:
    used = await session.scalar(select(ActionCounter.count).where(
        ActionCounter.user_id == user_id, ActionCounter.action == FREEZE_ACTION,
        ActionCounter.day == week_start(today or today_utc())))
    return bool(used)


async def claim_daily(session: AsyncSession, user_id: int) -> dict | None:
    """The chest. Returns None if already claimed today. Streak continues if the last claim was yesterday, or the day
    before yesterday when this week's freeze is still unused (the freeze is then spent)."""
    today = today_utc()
    yesterday = today - timedelta(days=1)
    two_days_ago = today - timedelta(days=2)
    last = await session.scalar(select(User.last_daily_claim).where(User.telegram_id == user_id))
    use_freeze = last == two_days_ago and not await freeze_used_this_week(session, user_id, today)
    continues = [yesterday, two_days_ago] if use_freeze else [yesterday]
    now = utcnow()
    res = await session.execute(
        update(User)
        .where(User.telegram_id == user_id,
               or_(User.last_daily_claim.is_(None), User.last_daily_claim < today),
               or_(User.last_daily_claim_at.is_(None), User.last_daily_claim_at <= now - timedelta(hours=CLAIM_GAP_HOURS)))
        .values(streak=case((User.last_daily_claim.in_(continues), User.streak + 1), else_=1),
                last_daily_claim=today, last_daily_claim_at=now))
    if res.rowcount != 1:
        return None
    if use_freeze:
        insert = _insert(session)
        await session.execute(insert(ActionCounter)
                              .values(user_id=user_id, action=FREEZE_ACTION, day=week_start(today), count=1)
                              .on_conflict_do_nothing(index_elements=["user_id", "action", "day"]))
    streak = await session.scalar(select(User.streak).where(User.telegram_id == user_id))
    base = chest_roll()
    streak_bonus = STREAK_REWARDS.get(streak, 0)
    await credit(session, user_id, base, "daily_bonus")
    if streak_bonus:
        await credit(session, user_id, streak_bonus, f"streak_{streak}")
    return {"coins_earned": base + streak_bonus, "base": base, "streak_bonus": streak_bonus, "streak": streak,
            "balance": await balance_of(session, user_id), "freeze_used": use_freeze}


def daily_available(user: User) -> bool:
    new_day = user.last_daily_claim is None or user.last_daily_claim < today_utc()
    rested = user.last_daily_claim_at is None or utcnow() - user.last_daily_claim_at >= timedelta(hours=CLAIM_GAP_HOURS)
    return new_day and rested


async def streak_state(session: AsyncSession, user: User) -> dict:
    """Streak as the UI should show it, with the weekly freeze taken into account.
    freeze.ready: this week's freeze is unused; freeze.saving: a day was missed and the next claim will be saved."""
    today = today_utc()
    ready = not await freeze_used_this_week(session, user.telegram_id, today)
    saving = ready and user.last_daily_claim == today - timedelta(days=2)
    streak = user.streak if saving else effective_streak(user)
    return {"streak": streak, "streak_freeze": {"ready": ready, "saving": saving}}


async def practices_this_week(session: AsyncSession, user_id: int) -> int:
    """How many readings the user did in the last 7 days ("done:" counters; "reward:" ones from before the paid
    economy still count while they are in the window)."""
    total = await session.scalar(select(func.coalesce(func.sum(ActionCounter.count), 0)).where(
        ActionCounter.user_id == user_id,
        or_(ActionCounter.action.like("done:%"), ActionCounter.action.like("reward:%")),
        ActionCounter.day >= today_utc() - timedelta(days=6)))
    return int(total or 0)


def effective_streak(user: User) -> int:
    """The stored streak is stale if the user skipped a day. Show 0 in that case."""
    if user.last_daily_claim and user.last_daily_claim >= today_utc() - timedelta(days=1):
        return user.streak
    return 0
