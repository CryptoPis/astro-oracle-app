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
_burst: dict[int, deque] = {}    # person -> the times of their last home-screen text calls


def _sweep(now: float) -> None:
    for book in (_recent, _burst):
        if len(book) > 5000:
            for uid in [u for u, q in book.items() if not q or now - q[-1] > 60]:
                del book[uid]


def _check_minute(uid: int, now: float, book: dict = None, factor: int = 1) -> deque:
    s = get_settings()
    q = (_recent if book is None else book).setdefault(uid, deque())
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= s.ai_rate_per_minute * factor:
        log.info("AI rate limit: per minute")
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, {
            "code": "slow_down", "retry_after": max(1, int(60 - (now - q[0])) + 1) if q else 60,
            "message": "Not so fast. Let the candles settle for a moment."})
    return q


async def ai_burst_limit(user: User = Depends(current_user)) -> None:
    """Per-minute cap only, for the home-screen texts (personal horoscope, energy): most opens are cache hits and
    must not eat the daily total, but a script hammering them still gets a 429."""
    now = time.monotonic()
    _check_minute(user.telegram_id, now, _burst, 3).append(now)   # three times the reading rate
    _sweep(now)


async def ai_rate_limit(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)) -> None:
    s, uid, now = get_settings(), user.telegram_id, time.monotonic()
    q = _check_minute(uid, now)
    if not await economy.bump_counter(session, uid, "ai:all", s.ai_daily_total):
        log.info("AI rate limit: daily total")
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, {
            "code": "daily_quota", "message": "Enough readings for today. Come back tomorrow."})
    q.append(now)
    _sweep(now)
