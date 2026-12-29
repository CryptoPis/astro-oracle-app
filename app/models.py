"""Database models.

Changes vs. the legacy bot schema (astro_bot.db):
- birth_date is a real DATE (legacy stored "15.08.1990" as text).
- birth_time / lat / lon / tz added, ready for real natal charts later.
- Every coin movement goes through coin_transactions (legacy bypassed it for
  referrals, tasks and cashouts).
- Referrals are recorded (legacy paid out but never stored who invited whom).
- New tables: readings (tarot + horoscope history), dream_journal, ai_cache.
"""
from datetime import date, datetime, time

from sqlalchemy import (JSON, BigInteger, Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text,
                        Time, UniqueConstraint, false, func)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class User(Base):
    __tablename__ = "users"

    telegram_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    username: Mapped[str | None] = mapped_column(String(64))
    first_name: Mapped[str | None] = mapped_column(String(128))
    photo_url: Mapped[str | None] = mapped_column(String(512))
    is_premium: Mapped[bool] = mapped_column(default=False)

    lang: Mapped[str] = mapped_column(String(2), default="en")
    # True once the person picked the language themselves (the first-entry picker or Profile); until then `lang`
    # is only a guess from Telegram and the Mini App asks on its first open
    lang_chosen: Mapped[bool] = mapped_column(default=False, server_default=false())
    birth_date: Mapped[date | None] = mapped_column(Date)
    birth_time: Mapped[time | None] = mapped_column(Time)
    birth_city: Mapped[str | None] = mapped_column(String(128))
    birth_lat: Mapped[float | None]
    birth_lon: Mapped[float | None]
    birth_tz: Mapped[str | None] = mapped_column(String(64))

    astro_coins: Mapped[int] = mapped_column(Integer, default=0)
    streak: Mapped[int] = mapped_column(Integer, default=0)
    last_daily_claim: Mapped[date | None] = mapped_column(Date)
    last_daily_claim_at: Mapped[datetime | None] = mapped_column(DateTime)   # when (UTC): the 20-hour gap between chests
    # the person's IANA timezone (their "day" starts at its midnight); sent by the app, changeable once a week
    tz: Mapped[str | None] = mapped_column(String(64))
    tz_changed_at: Mapped[datetime | None] = mapped_column(DateTime)

    referred_by: Mapped[int | None] = mapped_column(BigInteger)
    is_blocked: Mapped[bool] = mapped_column(default=False)
    # True once Telegram said the person blocked the bot or left the chat: no pushes until they write to the bot again
    push_blocked: Mapped[bool] = mapped_column(default=False, server_default=false())
    # where a new person came from (first touch): a link tag startapp=src_<tag> (e.g. src_tiktok), "ref" for an invite,
    # "candle" for a Two candles link, NULL = opened directly. Read only by the admin /stats.
    source: Mapped[str | None] = mapped_column(String(32))

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class CoinTransaction(Base):
    __tablename__ = "coin_transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id"), index=True)
    amount: Mapped[int]
    reason: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class ActionCounter(Base):
    """Per-user, per-day counters, used for coin limits ("reward:tarot") and
    AI cost quotas ("ai:dream")."""
    __tablename__ = "action_counters"
    __table_args__ = (UniqueConstraint("user_id", "action", "day"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id"), index=True)
    action: Mapped[str] = mapped_column(String(32))
    day: Mapped[date] = mapped_column(Date)
    count: Mapped[int] = mapped_column(Integer, default=0)


class AICache(Base):
    """AI output shared by all users with identical inputs, e.g. today's Leo
    horoscope in Georgian. The legacy bot cached per *user*, paying for one
    AI call per user per day for the same text."""
    __tablename__ = "ai_cache"
    __table_args__ = (UniqueConstraint("kind", "cache_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(32))
    cache_key: Mapped[str] = mapped_column(String(128))
    payload: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Reading(Base):
    """History of tarot draws and horoscope views."""
    __tablename__ = "readings"
    # "does this person already own this reading?" (economy.owns) and the history lists: user + kind (+ variant)
    __table_args__ = (Index("ix_readings_user_kind_variant", "user_id", "kind", "variant"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id"), index=True)
    kind: Mapped[str] = mapped_column(String(32))            # tarot | horoscope
    variant: Mapped[str | None] = mapped_column(String(32))  # daily | three | day | week | month
    day: Mapped[date] = mapped_column(Date, index=True)
    question: Mapped[str | None] = mapped_column(Text)
    payload: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    # the book of fate (app/api/fate.py): did it come true? yes | partly | no ; NULL until the person says
    fate: Mapped[str | None] = mapped_column(String(10))
    fate_at: Mapped[datetime | None] = mapped_column(DateTime)


class DreamEntry(Base):
    __tablename__ = "dream_journal"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id"), index=True)
    dream_text: Mapped[str] = mapped_column(Text)
    analysis: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Referral(Base):
    __tablename__ = "referrals"

    invitee_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id"), primary_key=True)
    inviter_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id"), index=True)
    # False until the friend finishes a first reading, then both are paid (economy.pay_referral). Rows from before
    # this rule were paid at join, so the column is added to old tables with DEFAULT TRUE (db.ADDED_COLUMNS).
    rewarded: Mapped[bool] = mapped_column(default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class DeletedAccount(Base):
    """A person who asked for their data to be deleted. Only a keyed hash of their Telegram id (no name, no data), so the
    welcome bonus cannot be collected again by deleting and returning. Created by services/erasure.py."""
    __tablename__ = "deleted_accounts"

    id_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    deleted_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Payment(Base):
    """A coin-pack purchase with Telegram Stars (services/stars.py). One row per invoice we created; the row moves
    created -> received (Telegram says it was paid, nothing credited yet) -> paid (coins credited) -> refunding -> refunded.
    `review` = money arrived that could not be matched to a pack (wrong amount, unknown payload): never credited, for the owner.
    The unique charge id is what makes a duplicate successful_payment harmless."""
    __tablename__ = "payments"
    __table_args__ = (UniqueConstraint("telegram_payment_charge_id"), UniqueConstraint("payload"))

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id"), index=True)
    pack: Mapped[str] = mapped_column(String(16))
    stars: Mapped[int] = mapped_column(Integer)
    coins: Mapped[int] = mapped_column(Integer)
    payload: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(16), default="created", index=True)
    telegram_payment_charge_id: Mapped[str | None] = mapped_column(String(128))
    provider_payment_charge_id: Mapped[str | None] = mapped_column(String(128))
    note: Mapped[str | None] = mapped_column(String(160))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    paid_at: Mapped[datetime | None] = mapped_column(DateTime)
    refunded_at: Mapped[datetime | None] = mapped_column(DateTime)


class CandlePair(Base):
    """Two candles (docs/TWO_CANDLES_PLAN.md): compatibility with a friend through a link. The inviter creates the pair
    (a random token, link startapp=c_<token>, 72 h); one friend lights the second candle (joins) once. Both see the free
    percent; one of the two may pay for the deep reading and then both see it. Only signs and the percent are copied
    here, never a birth date. Deleted with either person's data (services/erasure.py)."""
    __tablename__ = "candle_pairs"
    __table_args__ = (Index("ix_candle_pairs_inviter_status", "inviter_id", "status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    token: Mapped[str] = mapped_column(String(24), unique=True)
    inviter_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id"))
    invitee_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.telegram_id"), index=True)
    status: Mapped[str] = mapped_column(String(12), default="open")      # open | joined | cancelled (expired = open + past)
    lang: Mapped[str] = mapped_column(String(8), default="en")
    inviter_sign: Mapped[str | None] = mapped_column(String(12))         # filled when the friend joins
    invitee_sign: Mapped[str | None] = mapped_column(String(12))
    percent: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    joined_at: Mapped[datetime | None] = mapped_column(DateTime)
    # the deep reading: NULL -> paying (one person holds the claim while paying) -> done. Paid once, by deep_by, for both.
    deep_state: Mapped[str | None] = mapped_column(String(10))
    deep_by: Mapped[int | None] = mapped_column(BigInteger)
    deep_started_at: Mapped[datetime | None] = mapped_column(DateTime)
    deep_lang: Mapped[str | None] = mapped_column(String(8))
    deep: Mapped[dict | None] = mapped_column(JSON)


class WishCandle(Base):
    """The wish candle (knowledge/claude/ROOM_OBJECTS.md): a wish (optional, private, never sent anywhere) under a black
    candle that burns WISH_HOURS; once it has burned down Medea asks "did it come true?" and the answer is kept here.
    One unanswered candle at a time. Deleted with the person's data (services/erasure.py)."""
    __tablename__ = "wish_candles"
    __table_args__ = (Index("ix_wish_candles_user_lit", "user_id", "lit_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id"))
    wish: Mapped[str | None] = mapped_column(String(200))
    lit_at: Mapped[datetime] = mapped_column(DateTime)
    burns_until: Mapped[datetime] = mapped_column(DateTime)
    outcome: Mapped[str | None] = mapped_column(String(10))        # yes | not_yet | no ; NULL until answered
    answered_at: Mapped[datetime | None] = mapped_column(DateTime)


class NewYearWish(Base):
    """The New Year wish (app/api/newyear.py): written to Medea in December, sealed, and opened by her on 1 January of
    `year`. One per person and year; private (only its owner ever reads it). Deleted with the person's data."""
    __tablename__ = "newyear_wishes"
    __table_args__ = (UniqueConstraint("user_id", "year", name="uq_newyear_wishes_user_year"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id"))
    year: Mapped[int] = mapped_column(Integer)
    wish: Mapped[str] = mapped_column(String(200))
    written_at: Mapped[datetime] = mapped_column(DateTime)
    opened_at: Mapped[datetime | None] = mapped_column(DateTime)


class AcademyLesson(Base):
    """Medea's Academy (knowledge/claude/ROOM_OBJECTS.md, the shelf books): one row per lesson the person has passed (its
    quiz answered right). `paid` records whether this pass earned coins (only the first ACADEMY_DAILY_PAID passes of a
    day do). Deleted with the person's data (services/erasure.py)."""
    __tablename__ = "academy_lessons"
    __table_args__ = (UniqueConstraint("user_id", "lesson"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id"), index=True)
    lesson: Mapped[str] = mapped_column(String(40))            # "<course>.<key>", e.g. "tarot.fool", "zodiac.Aries"
    passed_at: Mapped[datetime] = mapped_column(DateTime)
    paid: Mapped[bool] = mapped_column(Boolean, default=False)
