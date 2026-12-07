"""Two candles: compatibility with a friend through a link (docs/TWO_CANDLES_PLAN.md).

I light my candle (POST /api/candles) and send the link t.me/<bot>/<app>?startapp=c_<token>. One friend opens it, has a
birth date (a new person goes through onboarding first) and lights the second candle (POST .../join): both see the free
percent and the short text of the sign pair. One of the two may pay for the deep reading (POST .../deep); it is stored on
the pair and the other opens it free. When the second candle is lit, the bot tells both.

Rules (each has a test in tests/test_candles.py):
- one friend per token: the join is ONE conditional UPDATE (status open, not expired, not my own); a second join is 410
- no pair with oneself; a birth date is needed to create and to join
- at most 3 open candles per person, 10 new and 10 joins a day; the link lives 72 h
- the deep reading is paid once per pair: a claim on the pair row (deep_state NULL -> paying) before the coins move;
  a failed reading gives both the claim and the coins back
- the other person never gets a birth date, a life path number, a username or an id: only the first name and the sign
- unknown, used, expired and cancelled tokens look the same (404/410) to anyone who is not one of the two
"""
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai import prompts as P
from app.ai.provider import get_ai
from app.api.common import quota_exceeded, sign_info
from app.api.limits import ai_rate_limit
from app.config import get_settings
from app.core import astro
from app.db import SessionLocal, get_session
from app.models import CandlePair, User
from app.security import current_user
from app.services import economy
from app.services.content import cached_ai

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/candles", tags=["candles"])

TTL = timedelta(hours=72)
MAX_OPEN = 3
NEW_PER_DAY = 10
JOINS_PER_DAY = 10
PUSHES_PER_DAY = 20
DEEP_CLAIM_STALE = timedelta(minutes=5)   # a payer whose request died: after this the claim can be taken again
TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{22}$")


def now_utc() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def parse_candle(start_param: str | None) -> str | None:
    """'c_<22 url-safe chars>' -> the token, else None. Never clashes with ref_<id> (app/services/users.parse_ref)."""
    if not start_param or not start_param.startswith("c_"):
        return None
    tok = start_param[2:]
    return tok if TOKEN_RE.match(tok) else None


def link_for(token: str) -> str:
    s = get_settings()
    return f"https://t.me/{s.bot_username}/{s.mini_app_short_name}?startapp=c_{token}"


def _need_birth(user: User) -> None:
    if not user.birth_date:
        raise HTTPException(status.HTTP_409_CONFLICT, {"code": "needs_birth_date"})


def _gone() -> HTTPException:
    return HTTPException(status.HTTP_410_GONE, {"code": "candle_gone"})


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, {"code": "candle_gone"})


def _state(p: CandlePair, now: datetime) -> str:
    return "expired" if p.status == "open" and p.expires_at <= now else p.status


async def _pair(session: AsyncSession, token: str) -> CandlePair | None:
    if not TOKEN_RE.match(token):
        return None
    return await session.scalar(select(CandlePair).where(CandlePair.token == token))


async def _first_name(session: AsyncSession, uid: int | None) -> str | None:
    if uid is None:
        return None
    name = await session.scalar(select(User.first_name).where(User.telegram_id == uid))
    return (name or "").strip()[:40] or None


async def _short_text(session: AsyncSession, a: str, b: str, percent: int, lang: str) -> dict:
    """The free part: title + summary of the sign pair's cached compatibility reading (the scroll's own cache key)."""
    async def gen():
        system, prompt = P.compat_prompt(lang, a, b, percent)
        return (await get_ai().complete_json(system, prompt, P.CompatAI, max_tokens=900)).model_dump()
    reading, _ = await cached_ai(session, "compat", f"{a}:{b}:{lang}", gen)
    return {"title": reading.get("title"), "summary": reading.get("summary")}


def _sorted_pair(p: CandlePair) -> tuple[str, str]:
    a, b = sorted([p.inviter_sign, p.invitee_sign], key=astro.SIGNS.index)
    return a, b


async def view(session: AsyncSession, p: CandlePair, me: User, now: datetime, *, with_text: bool = True) -> dict:
    """The pair as `me` sees it. Never a birth date, a life path, a username or an id of the other person."""
    role = "inviter" if p.inviter_id == me.telegram_id else "invitee"
    other_id = p.invitee_id if role == "inviter" else p.inviter_id
    out = {"token": p.token, "role": role, "status": _state(p, now), "expires_at": p.expires_at.isoformat() + "Z",
           "other": {"first_name": await _first_name(session, other_id)} if other_id else None,
           "link": link_for(p.token) if role == "inviter" and _state(p, now) == "open" else None,
           "deep_price": economy.PRICES["compat_pair"], "deep_owned": p.deep_state == "done",
           "deep_by_me": p.deep_by == me.telegram_id if p.deep_state == "done" else False}
    if p.status == "joined":
        mine, theirs = (p.inviter_sign, p.invitee_sign) if role == "inviter" else (p.invitee_sign, p.inviter_sign)
        out.update({"percent": p.percent, "you": sign_info(mine, me.lang), "partner": sign_info(theirs, me.lang)})
        if with_text:
            a, b = _sorted_pair(p)
            out["reading"] = await _short_text(session, a, b, p.percent, me.lang)
    return out


# ───────────────────────── notifications ─────────────────────────
PUSH = {
    "inviter": {"ka": "{name}-მ აანთო მეორე სანთელი: {p}% ✦", "en": "{name} lit the second candle: {p}% ✦",
                "ru": "{name}: вторая свеча зажжена, {p}% ✦"},
    "invitee": {"ka": "შენ და {name}: ორივე სანთელი ანთია, {p}% ✦", "en": "You and {name}: both candles are lit, {p}% ✦",
                "ru": "Ты и {name}: обе свечи горят, {p}% ✦"},
}
PUSH_BTN = {"ka": "შედეგის ნახვა", "en": "See the result", "ru": "Посмотреть результат"}
SOMEONE = {"ka": "მეგობარი", "en": "Your friend", "ru": "Друг"}


async def notify_pair(bot, pair_id: int) -> None:
    """After the second candle is lit: one message to each of the two (capped per day, never to a blocked chat).
    Runs after the request's commit, on its own session; a failure here never touches the pair."""
    if bot is None:
        return
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

    from app.bot.delivery import send_safely, set_push_blocked
    try:
        async with SessionLocal() as session:
            p = await session.get(CandlePair, pair_id)
            if p is None or p.status != "joined":
                return
            blocked = []
            for role, uid, other in (("inviter", p.inviter_id, p.invitee_id), ("invitee", p.invitee_id, p.inviter_id)):
                u = await session.get(User, uid)
                if u is None or u.push_blocked or u.is_blocked:
                    continue
                if not await economy.bump_counter(session, uid, "candle:push", PUSHES_PER_DAY):
                    continue
                await session.commit()
                lang = u.lang if u.lang in PUSH[role] else "en"
                name = await _first_name(session, other) or SOMEONE[lang]
                kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=PUSH_BTN[lang], url=link_for(p.token))]])
                res = await send_safely(bot, uid, PUSH[role][lang].format(name=name, p=p.percent), reply_markup=kb)
                if res == "blocked":
                    blocked.append(uid)
            await set_push_blocked(blocked, True)
    except Exception:
        log.exception("candles: notify failed")


# ───────────────────────── routes ─────────────────────────
@router.post("")
async def create(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    _need_birth(user)
    me, now = user.telegram_id, now_utc()
    # Take the person's row lock first (a no-op UPDATE): two creates at once are serialised here, so the open count below
    # cannot be read by both before either inserts (Postgres: row lock; SQLite: the write lock).
    await session.execute(update(User).where(User.telegram_id == me).values(last_seen_at=User.last_seen_at))
    open_now = await session.scalar(select(func.count()).select_from(CandlePair).where(
        CandlePair.inviter_id == me, CandlePair.status == "open", CandlePair.expires_at > now))
    if open_now >= MAX_OPEN:
        await session.rollback()
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, {"code": "candles_open_limit", "max": MAX_OPEN})
    if not await economy.bump_counter(session, me, "candle:new", NEW_PER_DAY):
        await session.rollback()
        raise quota_exceeded("candles")
    p = CandlePair(token=secrets.token_urlsafe(16), inviter_id=me, status="open", lang=user.lang,
                   created_at=now, expires_at=now + TTL)
    session.add(p)
    await session.commit()
    return {"token": p.token, "link": link_for(p.token), "expires_at": p.expires_at.isoformat() + "Z"}


@router.get("")
async def mine(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    me, now = user.telegram_id, now_utc()
    rows = (await session.scalars(select(CandlePair).where(
        or_(CandlePair.inviter_id == me, CandlePair.invitee_id == me), CandlePair.status != "cancelled")
        .order_by(CandlePair.id.desc()).limit(20))).all()
    return {"pairs": [await view(session, p, user, now, with_text=False) for p in rows],
            "max_open": MAX_OPEN, "deep_price": economy.PRICES["compat_pair"]}


@router.get("/{token}")
async def peek(token: str, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    """Before joining: who lit it, and whether it can still be lit. One of the two gets the whole pair."""
    p, now = await _pair(session, token), now_utc()
    if p is None:
        raise _not_found()
    if user.telegram_id in (p.inviter_id, p.invitee_id):
        return {**await view(session, p, user, now), "mine": True}
    if _state(p, now) != "open":
        raise _not_found()
    return {"status": "open", "mine": False, "inviter": {"first_name": await _first_name(session, p.inviter_id)},
            "expires_at": p.expires_at.isoformat() + "Z"}


@router.post("/{token}/join", dependencies=[Depends(ai_rate_limit)])
async def join(token: str, request: Request, background: BackgroundTasks, user: User = Depends(current_user),
               session: AsyncSession = Depends(get_session)):
    me, now = user.telegram_id, now_utc()
    p = await _pair(session, token)
    if p is None:
        raise _not_found()
    if p.inviter_id == me:
        raise HTTPException(status.HTTP_409_CONFLICT, {"code": "candle_own"})
    if p.invitee_id == me and p.status == "joined":   # a second tap after success: the same result
        return {**await view(session, p, user, now), "joined_now": False}
    if _state(p, now) != "open":
        raise _gone()
    _need_birth(user)
    inviter = await session.get(User, p.inviter_id)
    if inviter is None or not inviter.birth_date:
        raise _gone()
    if not await economy.bump_counter(session, me, "candle:join", JOINS_PER_DAY):
        await session.rollback()
        raise quota_exceeded("candles")
    await session.commit()
    s_inv, s_me = astro.zodiac_sign(inviter.birth_date), astro.zodiac_sign(user.birth_date)
    a, b = sorted([s_inv, s_me], key=astro.SIGNS.index)
    from app.api.practices2 import compat_percent
    percent = compat_percent(a, b)
    try:
        # the free reading: no price, but it is a finished reading (a new friend's first one pays the invite)
        async with economy.bill(session, me, "candle_free") as bill:
            await _short_text(session, a, b, percent, user.lang)   # warm the cache before the candle is taken
            res = await session.execute(
                update(CandlePair)
                .where(CandlePair.id == p.id, CandlePair.status == "open", CandlePair.invitee_id.is_(None),
                       CandlePair.expires_at > now, CandlePair.inviter_id != me)
                .values(status="joined", invitee_id=me, joined_at=now, inviter_sign=s_inv, invitee_sign=s_me,
                        percent=percent))
            if res.rowcount != 1:
                await session.rollback()
                raise _gone()
            await session.commit()
            bill.ok()
        await session.commit()
    except BaseException:
        await economy.release_counter(session, me, "candle:join")
        await session.commit()
        raise
    await session.refresh(p)
    background.add_task(notify_pair, getattr(request.app.state, "bot", None), p.id)
    return {**await view(session, p, user, now), "joined_now": True, "charge": bill.receipt}


@router.post("/{token}/deep", dependencies=[Depends(ai_rate_limit)])
async def deep(token: str, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    """The deep reading. The first of the two to ask pays (40 coins); it is stored on the pair and the other opens it
    free. Two people (or two taps) at once: only one claim on the pair succeeds; the other gets 409 in_progress."""
    me, now = user.telegram_id, now_utc()
    p = await _pair(session, token)
    if p is None or me not in (p.inviter_id, p.invitee_id):
        raise _not_found()
    if p.status != "joined":
        raise HTTPException(status.HTTP_409_CONFLICT, {"code": "candle_not_lit"})
    a, b = _sorted_pair(p)
    pid = p.id
    lp = {p.inviter_id: None, p.invitee_id: None}
    for uid in lp:
        bd = await session.scalar(select(User.birth_date).where(User.telegram_id == uid))
        if bd is None:
            raise _gone()
        lp[uid] = astro.life_path_number(bd)
    # person A is the one with sign a (same sign: the inviter)
    a_id = p.inviter_id if p.inviter_sign == a else p.invitee_id
    b_id = p.invitee_id if a_id == p.inviter_id else p.inviter_id
    lp_a, lp_b = lp[a_id], lp[b_id]

    async def gen():
        if not await economy.consume_ai_quota(session, me, "compat_pair"):
            raise quota_exceeded("compat_pair")
        system, prompt = P.pair_prompt(user.lang, a, b, lp_a, lp_b, p.percent)
        return (await get_ai().complete_json(system, prompt, P.PairAI, max_tokens=1200)).model_dump()

    async def text() -> dict:
        reading, _ = await cached_ai(session, "compat_pair", f"{a}:{b}:{lp_a}:{lp_b}:{p.percent}:{user.lang}", gen)
        return reading

    def answer(reading: dict, charge: dict | None) -> dict:
        mine_is_a = me == a_id
        return {"token": p.token, "percent": p.percent, "reading": {
            **{k: reading[k] for k in ("title", "essence", "areas", "ritual")},
            "for_you": reading["for_a"] if mine_is_a else reading["for_b"],
            "for_partner": reading["for_b"] if mine_is_a else reading["for_a"]},
            "paid_by_me": p.deep_by == me, "charge": charge}

    if p.deep_state == "done":   # already paid by one of the two: free, in my language
        reading = p.deep if p.deep_lang == user.lang and p.deep else await text()
        return answer(reading, None)

    claim = await session.execute(
        update(CandlePair)
        .where(CandlePair.id == p.id, or_(CandlePair.deep_state.is_(None),
                                          (CandlePair.deep_state == "paying") & (CandlePair.deep_started_at < now - DEEP_CLAIM_STALE)))
        .values(deep_state="paying", deep_by=me, deep_started_at=now))
    if claim.rowcount != 1:
        await session.rollback()
        await session.refresh(p)
        if p.deep_state == "done":
            reading = p.deep if p.deep_lang == user.lang and p.deep else await text()
            return answer(reading, None)
        raise economy.InProgress()
    await session.commit()
    try:
        async with economy.bill(session, me, "compat_pair") as bill:
            reading = await text()
            await session.execute(update(CandlePair).where(CandlePair.id == p.id, CandlePair.deep_by == me)
                                  .values(deep_state="done", deep=reading, deep_lang=user.lang))
            bill.ok()
        await session.commit()
    except BaseException:
        try:
            await session.rollback()   # expires `p`: only the plain id from here on
            await session.execute(update(CandlePair).where(CandlePair.id == pid, CandlePair.deep_state == "paying",
                                                           CandlePair.deep_by == me)
                                  .values(deep_state=None, deep_by=None, deep_started_at=None))
            await session.commit()
        except Exception:
            log.exception("candles: could not give the deep claim back")
        raise
    await session.refresh(p)
    return answer(reading, bill.receipt)


@router.delete("/{token}")
async def cancel(token: str, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    p = await _pair(session, token)
    if p is None or p.inviter_id != user.telegram_id:
        raise _not_found()
    res = await session.execute(update(CandlePair).where(CandlePair.id == p.id, CandlePair.status == "open")
                                .values(status="cancelled"))
    await session.commit()
    if res.rowcount != 1:
        raise _gone()
    return {"ok": True}
