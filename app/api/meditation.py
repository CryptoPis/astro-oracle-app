"""The rug (knowledge/claude/ROOM_OBJECTS.md): a one-minute breathing practice with Medea (later with her voice).

The app leads the breath (in 4 s, hold 2 s, out 6 s: five slow breaths a minute) for 1 or 3 minutes; when a practice is
finished the app says so here and the day's count goes up (action_counters "calm", erased with the person). Nothing is
sold or rewarded: calm is its own reward, so no coins, no streak to lose. GET returns today's count, the days practised
and the total, for one quiet line ("3 breaths of calm this week" style). For relaxation and self-reflection; not a
medical or therapeutic practice.
"""
from datetime import timedelta

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import ActionCounter, User
from app.security import current_user
from app.services import economy

router = APIRouter(prefix="/api/meditation", tags=["meditation"])

ACTION = "calm"
DAILY_CAP = 20          # counted practices a day (more can be done; they are not counted)
MINUTES = (1, 3)


class Done(BaseModel):
    minutes: int = Field(ge=1, le=3)


async def stats(session: AsyncSession, uid: int) -> dict:
    today = economy.today_utc()
    where = (ActionCounter.user_id == uid, ActionCounter.action == ACTION, ActionCounter.count > 0)
    total, days = (await session.execute(select(func.coalesce(func.sum(ActionCounter.count), 0), func.count())
                                         .where(*where))).one()
    week = await session.scalar(select(func.count()).where(*where, ActionCounter.day > today - timedelta(days=7)))
    return {"today": await economy.counter_value(session, uid, ACTION), "week_days": week or 0, "days": days or 0,
            "total": int(total or 0), "minutes": list(MINUTES)}


@router.get("")
async def state(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    return await stats(session, user.telegram_id)


@router.post("")
async def done(body: Done, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    counted = await economy.bump_counter(session, user.telegram_id, ACTION, DAILY_CAP)
    await session.commit()
    return {"counted": counted, **await stats(session, user.telegram_id)}
