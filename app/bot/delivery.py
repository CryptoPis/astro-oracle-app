"""Sending a message to a person without breaking on the usual ways it fails.

A person who blocked the bot (or deleted the chat) cannot be messaged: Telegram answers Forbidden / "chat not found".
That is not an error of ours: the person is marked `push_blocked` and left out of pushes and broadcasts until they talk to
the bot again (/start, or Telegram's my_chat_member update when they unblock). Flood control (retry_after) waits once.
Nothing here logs a name, an id's text or a message.
"""
import asyncio
import logging

from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter
from sqlalchemy import update

from app.db import SessionLocal
from app.models import User

log = logging.getLogger(__name__)
_GONE = ("chat not found", "user is deactivated", "bot was blocked", "bot can't initiate", "peer_id_invalid")


async def send_safely(bot, user_id: int, text: str, **kw) -> str:
    """'sent' | 'blocked' (the person can no longer be reached) | 'failed' (anything else, logged without details)."""
    for attempt in range(2):
        try:
            await bot.send_message(user_id, text, **kw)
            return "sent"
        except TelegramRetryAfter as e:
            if attempt == 0:
                await asyncio.sleep(min(float(e.retry_after), 30))
                continue
            return "failed"
        except TelegramForbiddenError:
            return "blocked"
        except TelegramBadRequest as e:
            return "blocked" if any(g in str(e).lower() for g in _GONE) else "failed"
        except TelegramAPIError as e:
            log.warning("push failed: %s", type(e).__name__)
            return "failed"
        except Exception as e:   # a network error must not stop a whole broadcast
            log.warning("push failed: %s", type(e).__name__)
            return "failed"
    return "failed"


async def set_push_blocked(user_ids: list[int], blocked: bool) -> None:
    if not user_ids:
        return
    async with SessionLocal() as session:
        await session.execute(update(User).where(User.telegram_id.in_(user_ids)).values(push_blocked=blocked))
        await session.commit()
