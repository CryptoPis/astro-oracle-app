"""Anti-abuse and cost control for the AI readings: at most N calls a minute and a hard daily total per person, on top
of each reading's own daily cap (economy.AI_DAILY_CAPS). A friendly 429 when hit; the log names the limit only."""
import logging
import time
from collections import deque

from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_session
from app.models import User
from app.security import current_user
from app.services import economy

log = logging.getLogger(__name__)

_recent: dict[int, deque] = {}   # person -> the times of their last AI calls (one process; Render runs one)


def _sweep(now: float) -> None:
    if len(_recent) > 5000:
        for uid in [u for u, q in _recent.items() if not q or now - q[-1] > 60]:
            del _recent[uid]


async def ai_rate_limit(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)) -> None:
    s, uid, now = get_settings(), user.telegram_id, time.monotonic()
    q = _recent.setdefault(uid, deque())
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= s.ai_rate_per_minute:
        log.info("AI rate limit: per minute")
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, {
            "code": "slow_down", "retry_after": max(1, int(60 - (now - q[0])) + 1) if q else 60,
            "message": "Not so fast. Let the candles settle for a moment."})
    if not await economy.bump_counter(session, uid, "ai:all", s.ai_daily_total):
        log.info("AI rate limit: daily total")
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, {
            "code": "daily_quota", "message": "Enough readings for today. Come back tomorrow."})
    q.append(now)
    _sweep(now)
