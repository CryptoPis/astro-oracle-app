"""The wish candle (knowledge/claude/ROOM_OBJECTS.md): a reason to come back tomorrow.

Write a wish (or keep it unspoken), light the black candle: it burns WISH_HOURS. Once it has burned down, Medea asks
"did it come true?" (yes / not yet / no) and the answer is kept: a small personal history. One unanswered candle at a
time; a burning one may be put out. Free, no AI, no coins. The wish text is private: only its owner ever reads it.
For entertainment and self-reflection only.
"""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import User, WishCandle
from app.security import current_user
from app.services import economy

router = APIRouter(prefix="/api/wish", tags=["wish"])

WISH_HOURS = 24
HISTORY = 10
OUTCOMES = ("yes", "not_yet", "no")


class Light(BaseModel):
    wish: str | None = Field(default=None, max_length=200)


class Answer(BaseModel):
    outcome: str = Field(pattern="^(yes|not_yet|no)$")


def iso(d) -> str | None:
    return d.replace(microsecond=0).isoformat() + "Z" if d else None


def view(c: WishCandle, now) -> dict:
    return {"id": c.id, "wish": c.wish, "lit_at": iso(c.lit_at), "burns_until": iso(c.burns_until),
            "burning": c.burns_until > now, "ask": c.outcome is None and c.burns_until <= now, "outcome": c.outcome}


async def open_candle(session: AsyncSession, uid: int) -> WishCandle | None:
    return await session.scalar(select(WishCandle).where(WishCandle.user_id == uid, WishCandle.outcome.is_(None))
                                .order_by(WishCandle.lit_at.desc()).limit(1))


async def state_of(session: AsyncSession, uid: int) -> dict:
    now = economy.utcnow()
    cur = await open_candle(session, uid)
    past = (await session.scalars(select(WishCandle).where(WishCandle.user_id == uid, WishCandle.outcome.is_not(None))
                                  .order_by(WishCandle.lit_at.desc()).limit(HISTORY))).all()
    counts = dict((await session.execute(select(WishCandle.outcome, func.count()).where(
        WishCandle.user_id == uid, WishCandle.outcome.is_not(None)).group_by(WishCandle.outcome))).all())
    return {"current": view(cur, now) if cur else None, "can_light": cur is None, "hours": WISH_HOURS,
            "history": [view(c, now) for c in past], "counts": {k: counts.get(k, 0) for k in OUTCOMES}}


@router.get("")
async def get_state(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    return await state_of(session, user.telegram_id)


@router.post("")
async def light(body: Light, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    uid, now = user.telegram_id, economy.utcnow()
    cur = await open_candle(session, uid)
    if cur is not None:
        code = "wish_burning" if cur.burns_until > now else "wish_ask_first"
        raise HTTPException(status.HTTP_409_CONFLICT, {"code": code, "message": "A wish candle is already lit."})
    wish = " ".join((body.wish or "").split()) or None
    session.add(WishCandle(user_id=uid, wish=wish, lit_at=now, burns_until=now + timedelta(hours=WISH_HOURS)))
    await session.commit()
    return await state_of(session, uid)


@router.post("/{cid}/answer")
async def answer(cid: int, body: Answer, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    uid, now = user.telegram_id, economy.utcnow()
    res = await session.execute(update(WishCandle).where(
        WishCandle.id == cid, WishCandle.user_id == uid, WishCandle.outcome.is_(None), WishCandle.burns_until <= now)
        .values(outcome=body.outcome, answered_at=now))
    if res.rowcount != 1:
        c = await session.scalar(select(WishCandle).where(WishCandle.id == cid, WishCandle.user_id == uid))
        if c is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, {"code": "wish_unknown"})
        code = "wish_still_burning" if c.outcome is None else "wish_answered"
        raise HTTPException(status.HTTP_409_CONFLICT, {"code": code})
    await session.commit()
    return await state_of(session, uid)


@router.delete("/{cid}")
async def put_out(cid: int, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    """Puts out a candle that is still burning (the wish goes with it)."""
    uid, now = user.telegram_id, economy.utcnow()
    res = await session.execute(delete(WishCandle).where(
        WishCandle.id == cid, WishCandle.user_id == uid, WishCandle.outcome.is_(None), WishCandle.burns_until > now))
    if res.rowcount != 1:
        raise HTTPException(status.HTTP_404_NOT_FOUND, {"code": "wish_unknown"})
    await session.commit()
    return await state_of(session, uid)
