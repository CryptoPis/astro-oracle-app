from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai import prompts as P
from app.ai.provider import AIError, get_ai
from app.api.common import TarotDrawRequest, quota_exceeded
from app.config import get_settings
from app.core import astro, tarot
from app.api.limits import ai_rate_limit
from app.db import get_session
from app.models import Reading, User
from app.security import current_user
from app.services import economy
from app.services.content import cached_ai

router = APIRouter(prefix="/api/tarot", tags=["tarot"])


def _reading_out(r: Reading, repeated: bool, charge: dict | None) -> dict:
    return {"reading_id": r.id, "spread": r.variant, "date": r.day.isoformat(), "question": r.question,
            "repeated": repeated, "charge": charge, **r.payload}


async def _todays_daily(session: AsyncSession, user_id: int) -> Reading | None:
    return await session.scalar(select(Reading).where(
        Reading.user_id == user_id, Reading.kind == "tarot", Reading.variant == "daily",
        Reading.day == economy.today_utc()).order_by(Reading.id.desc()).limit(1))


@router.post("/draw", dependencies=[Depends(ai_rate_limit)])
async def draw(body: TarotDrawRequest, user: User = Depends(current_user),
               session: AsyncSession = Depends(get_session)):
    uid = user.telegram_id
    positions = tarot.SPREADS[body.spread]

    # "daily" = card of the day. Reopening returns the same card instead of a new draw.
    if body.spread == "daily":
        if existing := await _todays_daily(session, uid):
            return _reading_out(existing, repeated=True, charge=None)
        if not await economy.bump_counter(session, uid, "tarot_daily", 1):
            raise HTTPException(status.HTTP_409_CONFLICT, {"code": "in_progress"})
    item = "tarot_daily" if body.spread == "daily" else f"tarot_{body.spread}"   # the day's card is free
    async with economy.bill(session, uid, item) as b:
        if body.spread != "daily" and not await economy.consume_ai_quota(session, uid, "tarot"):
            raise quota_exceeded("tarot")
        await session.commit()  # release the write lock before the slow AI call

        drawn = [{**c.to_dict(get_settings().public_base_url.rstrip("/"), rev), "local_name": tarot.card_name(c.slug, user.lang)}
                 for c, rev in tarot.draw(len(positions))]
        sign = astro.zodiac_sign(user.birth_date) if user.birth_date else None
        shared = body.spread == "daily" and not body.question   # one card, no question: the same text for everyone
        system, prompt = P.tarot_prompt(user.lang, body.spread, drawn, positions, None if shared else sign, body.question)
        try:
            if shared:   # 78 cards x 2 orientations x 3 languages in all, whatever the number of people
                async def gen():
                    return (await get_ai().complete_json(system, prompt, P.TarotAI, max_tokens=1000)).model_dump()
                key = f"{drawn[0]['id']}:{int(bool(drawn[0]['reversed']))}:{user.lang}"
                ai = P.TarotAI.model_validate((await cached_ai(session, "tarot_daily", key, gen))[0])
            else:
                ai = await get_ai().complete_json(system, prompt, P.TarotAI, max_tokens=700 + 300 * len(positions))
        except AIError:
            await economy.release_counter(session, uid, "tarot_daily" if body.spread == "daily" else "ai:tarot")
            await session.commit()
            raise
        b.ok()

    cards = []
    for i, (pos, card) in enumerate(zip(positions, drawn)):
        a = ai.cards[i] if i < len(ai.cards) else ai.cards[-1]
        card = {k: v for k, v in card.items() if k != "local_name"}
        cards.append({**card, "position": pos, "title": tarot.card_name(card["id"], user.lang), "keywords": a.keywords,
                      "interpretation": a.interpretation})

    reading = Reading(user_id=uid, kind="tarot", variant=body.spread, day=economy.today_utc(),
                      question=body.question,
                      payload={"cards": cards, "synthesis": ai.synthesis, "advice": ai.advice})
    session.add(reading)
    await session.flush()
    await session.commit()
    return _reading_out(reading, repeated=False, charge=b.receipt)


@router.get("/collection")
async def collection(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    """Which cards the user has drawn so far, with counts (for the collection grid)."""
    rows = (await session.scalars(select(Reading.payload).where(Reading.user_id == user.telegram_id, Reading.kind == "tarot"))).all()
    owned: dict[str, int] = {}
    for payload in rows:
        for card in payload.get("cards", []):
            owned[card["id"]] = owned.get(card["id"], 0) + 1
    return {"owned": owned, "total": len(tarot.DECK)}


@router.get("/history")
async def history(limit: int = Query(20, le=100), offset: int = 0, user: User = Depends(current_user),
                  session: AsyncSession = Depends(get_session)):
    rows = (await session.scalars(select(Reading).where(Reading.user_id == user.telegram_id, Reading.kind == "tarot")
                                  .order_by(Reading.id.desc()).limit(limit).offset(offset))).all()
    return {"items": [_reading_out(r, repeated=False, charge=None) for r in rows]}
