"""The cat on the moonlit sill: a yes/no oracle (knowledge/claude/ROOM_OBJECTS.md, the owner's choice).

Ask a question (typed, or kept in the heart), touch the cat: the moonstone glows for yes, the obsidian for no, with one
of a few playful lines (the lines live in the app's texts, ka/en/ru; the server only says which). Free, CAT_DAILY a day
(the person's own day, an action_counters row "cat"). No AI, no coins.

The same typed question on the same day gets the same answer and costs no question (a "catq:<hash>" row remembers it):
the cat does not change its mind because it was asked twice. A question kept in the heart is a fresh toss every time.
For entertainment and self-reflection only.
"""
import hashlib
import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import User
from app.security import current_user
from app.services import economy

router = APIRouter(prefix="/api/cat", tags=["cat"])

CAT_DAILY = 3      # questions a day
LINES = 4          # playful lines per answer in the app's texts (cat_yes0..3, cat_no0..3)


class Ask(BaseModel):
    question: str | None = Field(default=None, max_length=200)


def norm(q: str | None) -> str:
    return " ".join((q or "").lower().split()).strip(" ?!.,…")


def toss(uid: int, day, q: str) -> tuple[str, int]:
    """(answer, line): fixed for a typed question on a day, random for one kept in the heart."""
    if not q:
        r = secrets.randbelow(2 * LINES)
    else:
        r = int.from_bytes(hashlib.sha256(f"cat:{uid}:{day.isoformat()}:{q}".encode()).digest()[:4], "big") % (2 * LINES)
    return ("yes" if r < LINES else "no"), r % LINES


async def left_today(session: AsyncSession, uid: int) -> int:
    return max(0, CAT_DAILY - await economy.counter_value(session, uid, "cat"))


@router.get("")
async def state(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    return {"left": await left_today(session, user.telegram_id), "max": CAT_DAILY}


@router.post("")
async def ask(body: Ask, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    uid, day, q = user.telegram_id, economy.today_utc(), norm(body.question)
    key = "catq:" + hashlib.sha256(q.encode()).hexdigest()[:16] if q else None
    repeat = bool(key) and await economy.counter_value(session, uid, key) > 0
    if not repeat:
        if not await economy.bump_counter(session, uid, "cat", CAT_DAILY):
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, {
                "code": "cat_sleeps", "message": "The cat has answered enough for today. Come back tomorrow."})
        if key:
            await economy.bump_counter(session, uid, key, 1)
        await session.commit()
    answer, line = toss(uid, day, q)
    return {"answer": answer, "line": line, "repeat": repeat, "left": await left_today(session, uid), "max": CAT_DAILY}
