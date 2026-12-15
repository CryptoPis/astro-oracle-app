"""The book of fate (knowledge/claude/ROOM_OBJECTS.md, the skull): the person's past readings, and "did it come true?".

Medea remembers: the book lists the readings that foretell something (tarot draws, coffee cups, the week's and the month's
horoscope, compatibility) with their date and a line of what was said; each one can be marked "came true", "partly" or
"no" once it is at least a day old. She asks about one herself: the oldest unmarked reading from ASK_MIN_DAYS to
ASK_MAX_DAYS ago. The answers are the person's own history ("came true: N of M"). Free, no AI, no coins; it reads the
readings table and writes only its `fate` columns. For entertainment and self-reflection only.
"""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import tarot
from app.db import get_session
from app.models import Reading, User
from app.security import current_user
from app.services import economy

router = APIRouter(prefix="/api/fate", tags=["fate"])

VERDICTS = ("yes", "partly", "no")
ASK_MIN_DAYS, ASK_MAX_DAYS = 3, 60
PAGE = 30
# the readings that foretell something (the day's horoscope is left out: one a day, it would bury the rest)
FORETELLING = or_(Reading.kind.in_(("tarot", "coffee", "compat")),
                  and_(Reading.kind == "horoscope", Reading.variant.in_(("week", "month"))))


class Verdict(BaseModel):
    verdict: str = Field(pattern="^(yes|partly|no)$")


def _clip(s, n: int = 160) -> str:
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def page(r: Reading, lang: str, today) -> dict:
    p = r.payload or {}
    cards = [tarot.card_name(c["id"], lang) for c in p.get("cards", []) if isinstance(c, dict) and c.get("id")] if r.kind == "tarot" else []
    title = p.get("title") or ""
    line = p.get("synthesis") or p.get("summary") or p.get("future") or p.get("advice") or ""
    return {"id": r.id, "kind": r.kind, "variant": r.variant, "day": r.day.isoformat(), "question": _clip(r.question, 200) or None,
            "cards": cards, "title": _clip(title, 80), "line": _clip(line), "fate": r.fate,
            "can_mark": r.fate is None and r.day < today}


@router.get("")
async def book(offset: int = Query(0, ge=0), user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    uid, today, lang = user.telegram_id, economy.today_utc(), user.lang
    mine = and_(Reading.user_id == uid, FORETELLING)
    rows = (await session.scalars(select(Reading).where(mine).order_by(Reading.day.desc(), Reading.id.desc())
                                  .limit(PAGE + 1).offset(offset))).all()
    ask = await session.scalar(select(Reading).where(
        mine, Reading.fate.is_(None), Reading.day <= today - timedelta(days=ASK_MIN_DAYS),
        Reading.day >= today - timedelta(days=ASK_MAX_DAYS)).order_by(Reading.day, Reading.id).limit(1))
    counts = dict((await session.execute(select(Reading.fate, func.count()).where(mine, Reading.fate.is_not(None))
                                         .group_by(Reading.fate))).all())
    total = await session.scalar(select(func.count()).select_from(Reading).where(mine))
    return {"items": [page(r, lang, today) for r in rows[:PAGE]], "more": len(rows) > PAGE, "total": total or 0,
            "ask": page(ask, lang, today) if ask else None, "counts": {k: counts.get(k, 0) for k in VERDICTS}}


@router.post("/{rid}")
async def mark(rid: int, body: Verdict, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    uid, today = user.telegram_id, economy.today_utc()
    res = await session.execute(update(Reading).where(
        Reading.id == rid, Reading.user_id == uid, FORETELLING, Reading.fate.is_(None), Reading.day < today)
        .values(fate=body.verdict, fate_at=economy.utcnow()))
    if res.rowcount != 1:
        r = await session.scalar(select(Reading).where(Reading.id == rid, Reading.user_id == uid, FORETELLING))
        if r is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, {"code": "fate_unknown"})
        raise HTTPException(status.HTTP_409_CONFLICT, {"code": "fate_marked" if r.fate else "fate_too_soon"})
    await session.commit()
    return {"id": rid, "fate": body.verdict}
