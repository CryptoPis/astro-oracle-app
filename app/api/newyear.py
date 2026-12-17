"""Medea's New Year chest (the season: 20 December .. 14 January; app/core/newyear.py decides the dates and the sky).

GET  /api/newyear             the season and everything the chest shows, no AI: the year, my sign, my personal year
                              number, the coming Chinese year and my outlook in it, the gift, the invite bonus, my sealed
                              wish, whether my twelve cards are drawn
GET  /api/newyear/horoscope   ?sign= (default: mine) the year's horoscope month by month: the sky of each month (computed)
                              and the AI's text (shared cache: 12 signs x languages, once a year). Free
GET  /api/newyear/number      my personal year number for the year and its meaning (shared cache with numerology). Free
GET  /api/newyear/tarot       my twelve cards for the year, if drawn
POST /api/newyear/tarot       draws them: one card per month, read by the AI; free inside the season (the New Year's free
                              reading), PRICES["tarot_year"] after it; reopening is free, the same cards all year
PUT  /api/newyear/wish        {wish}: the New Year wish, sealed until 1 January; rewritable through 31 December
POST /api/newyear/gift        the New Year gift: NEWYEAR_GIFT coins, once a year, inside the season
For entertainment and self-reflection only.
"""
import hashlib

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai import prompts as P
from app.ai.provider import AIError, get_ai
from app.api.common import quota_exceeded, resolve_sign
from app.api.limits import ai_rate_limit
from app.astro_kb import load
from app.config import get_settings
from app.core import astro, chinese as C, newyear as NY, tarot
from app.db import get_session
from app.models import NewYearWish, Reading, User
from app.security import current_user
from app.services import economy
from app.services.content import cached_ai

router = APIRouter(prefix="/api/newyear", tags=["newyear"])


def _season() -> dict:
    return NY.season(economy.today_utc())


def _gift_key(year: int) -> str:
    return f"newyear_gift:{year}"


def _named(f: dict, lang: str) -> dict:
    kb = load("chinese")
    an, el, yy = kb["animals"][f["animal"]], kb["elements"][f["element"]], kb["yin_yang"][f["yin_yang"]]
    return {**f, "animal_name": an.get(lang) or an["en"], "emoji": an["emoji"], "element_name": el.get(lang) or el["en"],
            "yin_yang_name": yy.get(lang) or yy["en"]}


def blessing(uid: int, year: int, lang: str) -> str:
    """Medea's words when she opens the wish: one of the hand-written lines, the same for this person all year."""
    lines = load("newyear")["blessings"]
    pool = lines.get(lang) or lines["en"]
    return pool[int(hashlib.sha256(f"{uid}:{year}".encode()).hexdigest(), 16) % len(pool)]


async def _wish_view(session: AsyncSession, user: User, s: dict) -> dict:
    uid, year = user.telegram_id, s["year"]
    w = await session.scalar(select(NewYearWish).where(NewYearWish.user_id == uid, NewYearWish.year == year))
    out = {"opens": s["opens"], "can_write": s["on"] and s["before"], "text": None, "sealed": False, "opened": False}
    if w is None:
        return out
    out["text"] = w.wish
    if s["before"]:
        out["sealed"] = True
        return out
    # 1 January or later: Medea opens it (the first look after midnight is kept)
    if w.opened_at is None:
        await session.execute(update(NewYearWish).where(NewYearWish.id == w.id, NewYearWish.opened_at.is_(None))
                              .values(opened_at=economy.utcnow()))
        await session.commit()
    out.update(opened=True, blessing=blessing(uid, year, user.lang))
    return out


async def _state(session: AsyncSession, user: User) -> dict:
    s, uid = _season(), user.telegram_id
    year = s["year"]
    nxt = C.year_facts(year)   # the Chinese year that begins in this calendar year (2027: the Fire Goat, from 6 Feb)
    me = None
    if user.birth_date:
        mine = C.of_date(user.birth_date)
        me = {"sign": astro.zodiac_sign(user.birth_date), "personal_year": astro.personal_year_number(user.birth_date, year),
              "animal": _named(mine, user.lang), "outlook": C.year_outlook(mine["animal"], nxt["animal"])}
    claimed = await economy.claimed_once(session, uid, _gift_key(year))
    rr = economy.referral_rewards()
    cfg = get_settings()
    tarot_done = await economy.owns(session, uid, "tarot_year", str(year))
    return {"season": s, "year": year, "me": me, "chinese_year": _named(nxt, user.lang),
            "gift": {"amount": economy.NEWYEAR_GIFT, "claimed": claimed, "available": s["on"] and not claimed},
            "invite": {**rr, "link": f"https://t.me/{cfg.bot_username}/{cfg.mini_app_short_name}?startapp=ref_{uid}"},
            "wish": await _wish_view(session, user, s),
            "tarot": {"done": tarot_done, "price": economy.PRICES["tarot_year"], "free": s["on"]}}


@router.get("")
async def state(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    return await _state(session, user)


# ── the year's horoscope, month by month ──
@router.get("/horoscope", dependencies=[Depends(ai_rate_limit)])
async def horoscope(sign: str | None = Query(None, description="e.g. Leo; defaults to the user's sign"),
                    user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    sign = resolve_sign(user, sign)
    year = _season()["year"]
    lang = user.lang

    async def gen():
        system, prompt = P.year_horoscope_prompt(lang, sign, year, NY.sky_lines(year))
        return (await get_ai().complete_json(system, prompt, P.YearHoroscopeAI, max_tokens=2600)).model_dump()

    reading, _ = await cached_ai(session, "ny_horo", f"{sign}:{year}:{lang}", gen)
    by_month = {m["month"]: m for m in reading.get("months", [])}
    sky = NY.year_sky(year)
    months = [{"month": i + 1, "text": (by_month.get(i + 1) or {}).get("text", ""),
               "score": (by_month.get(i + 1) or {}).get("score", 3), "events": list(sky[i])} for i in range(12)]
    return {"sign": sign, "year": year, "own": bool(user.birth_date) and astro.zodiac_sign(user.birth_date) == sign,
            "title": reading.get("title", ""), "overview": reading.get("overview", ""), "love": reading.get("love", ""),
            "career": reading.get("career", ""), "advice": reading.get("advice", ""), "months": months,
            "start": NY.where_at_start(year)}


# ── my personal year number ──
@router.get("/number", dependencies=[Depends(ai_rate_limit)])
async def number(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    if not user.birth_date:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, {"code": "needs_birth_date"})
    year, lang = _season()["year"], user.lang
    py = astro.personal_year_number(user.birth_date, year)

    async def gen():
        system, prompt = P.personal_year_prompt(lang, py, year)
        return (await get_ai().complete_json(system, prompt, P.PersonalYearAI, fast=True, max_tokens=400)).model_dump()

    reading, _ = await cached_ai(session, "pyear", f"py:{py}:{year}:{lang}", gen)   # the numerology station's own key
    return {"year": year, "personal_year": py, "reading": reading}


# ── twelve cards, one per month ──
async def _my_spread(session: AsyncSession, uid: int, year: int) -> Reading | None:
    return await session.scalar(select(Reading).where(Reading.user_id == uid, Reading.kind == "tarot_year",
                                                      Reading.variant == str(year)).order_by(Reading.id).limit(1))


def _spread_out(r: Reading, charge: dict | None) -> dict:
    return {"reading_id": r.id, "year": int(r.variant), "date": r.day.isoformat(), "charge": charge, **r.payload}


@router.get("/tarot")
async def my_tarot(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    s = _season()
    r = await _my_spread(session, user.telegram_id, s["year"])
    return {"reading": _spread_out(r, None) if r else None, "price": economy.PRICES["tarot_year"], "free": s["on"]}


@router.post("/tarot", dependencies=[Depends(ai_rate_limit)])
async def draw_year(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    uid, s = user.telegram_id, _season()
    year = s["year"]
    if existing := await _my_spread(session, uid, year):   # the year's cards are drawn once
        return _spread_out(existing, None)
    # inside the season the spread is the New Year's free reading (no coins); after it, the usual price
    async with economy.bill(session, uid, "tarot_year", owned=s["on"]) as b:
        if not await economy.consume_ai_quota(session, uid, "tarot"):
            raise quota_exceeded("tarot")
        await session.commit()   # release the write lock before the slow AI call
        base = get_settings().public_base_url.rstrip("/")
        drawn = [{**c.to_dict(base, rev), "local_name": tarot.card_name(c.slug, user.lang)} for c, rev in tarot.draw(12)]
        sign = astro.zodiac_sign(user.birth_date) if user.birth_date else None
        system, prompt = P.year_tarot_prompt(user.lang, year, drawn, sign)
        try:
            ai = await get_ai().complete_json(system, prompt, P.TarotAI, max_tokens=3600)
        except AIError:
            await economy.release_counter(session, uid, "ai:tarot")
            await session.commit()
            raise
        b.ok()
    cards = []
    for i, card in enumerate(drawn):
        a = ai.cards[i] if i < len(ai.cards) else ai.cards[-1]
        card = {k: v for k, v in card.items() if k != "local_name"}
        cards.append({**card, "month": i + 1, "position": P.YEAR_MONTHS[i], "title": tarot.card_name(card["id"], user.lang),
                      "keywords": a.keywords, "interpretation": a.interpretation})
    r = Reading(user_id=uid, kind="tarot_year", variant=str(year), day=economy.today_utc(),
                payload={"cards": cards, "synthesis": ai.synthesis, "advice": ai.advice})
    session.add(r)
    await session.flush()
    await session.commit()
    return _spread_out(r, b.receipt)


# ── the New Year wish ──
class WishBody(BaseModel):
    wish: str = Field(min_length=1, max_length=200)


@router.put("/wish")
async def write_wish(body: WishBody, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    s = _season()
    if not (s["on"] and s["before"]):
        raise HTTPException(status.HTTP_409_CONFLICT, {"code": "ny_wish_closed", "message": "Wishes are written in December."})
    text = " ".join(body.wish.split())
    if not text:
        raise HTTPException(422, {"code": "ny_wish_empty"})
    uid, year, now = user.telegram_id, s["year"], economy.utcnow()
    res = await session.execute(update(NewYearWish).where(NewYearWish.user_id == uid, NewYearWish.year == year)
                                .values(wish=text, written_at=now))
    if res.rowcount == 0:
        insert = economy._insert(session)
        await session.execute(insert(NewYearWish).values(user_id=uid, year=year, wish=text, written_at=now)
                              .on_conflict_do_update(index_elements=["user_id", "year"], set_={"wish": text, "written_at": now}))
    await session.commit()
    return await _wish_view(session, user, s)


# ── the New Year gift ──
@router.post("/gift")
async def gift(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    s = _season()
    if not s["on"]:
        raise HTTPException(status.HTTP_409_CONFLICT, {"code": "ny_season_over"})
    uid = user.telegram_id
    if not await economy.claim_once(session, uid, _gift_key(s["year"]), economy.NEWYEAR_GIFT, "newyear_gift"):
        raise HTTPException(status.HTTP_409_CONFLICT, {"code": "already_claimed"})
    await session.commit()
    return {"coins_earned": economy.NEWYEAR_GIFT, "balance": await economy.balance_of(session, uid)}
