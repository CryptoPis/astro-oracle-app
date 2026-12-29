"""Telegram Mini App authentication.

The frontend sends the raw `Telegram.WebApp.initData` string on every request:

    Authorization: tma <initData>

Validation follows https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app

    secret_key       = HMAC_SHA256(key="WebAppData", msg=BOT_TOKEN)
    data_check_string = "\\n".join(sorted(f"{k}={v}" for every field except "hash"))
    valid            = HMAC_SHA256(key=secret_key, msg=data_check_string).hex() == hash

The check is stateless and runs on every request (it costs microseconds), so
there are no session tokens to store, leak or expire. Never trust
`initDataUnsafe` on the client.
"""
import hashlib
import hmac
import json
import logging
import time
from collections import deque
from dataclasses import dataclass, field
from urllib.parse import parse_qsl, urlencode

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_session
from app.models import User

log = logging.getLogger("astro.auth")
_LOG_PER_MINUTE = 30          # failed-login lines a minute at most (the per-IP limit in guard.py stops the flood itself)
_logged: deque = deque()
_FUTURE_SKEW = 60  # seconds of clock skew tolerated for auth_date in the future
DEFAULT_MAX_AGE = 86400   # used when INIT_DATA_MAX_AGE is 0 or negative: a missing setting never turns expiry off


@dataclass
class InitData:
    user: dict
    auth_date: int
    start_param: str | None = None
    query_id: str | None = None
    raw: dict = field(default_factory=dict)

    @property
    def user_id(self) -> int:
        return int(self.user["id"])


class InitDataError(ValueError):
    pass


def _secret_key(bot_token: str) -> bytes:
    return hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()


def _check_string(pairs: dict[str, str]) -> str:
    return "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()) if k != "hash")


def validate_init_data(init_data: str, bot_token: str, max_age: int) -> InitData:
    if not init_data:
        raise InitDataError("empty initData")
    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True, strict_parsing=True))
    except ValueError as e:
        raise InitDataError("malformed initData") from e

    received = pairs.get("hash")
    if not received:
        raise InitDataError("hash missing")

    expected = hmac.new(_secret_key(bot_token), _check_string(pairs).encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected.encode(), received.encode()):
        raise InitDataError("bad signature")

    try:
        auth_date = int(pairs["auth_date"])
    except (KeyError, ValueError) as e:
        raise InitDataError("auth_date missing") from e
    now = int(time.time())
    if auth_date > now + _FUTURE_SKEW:
        raise InitDataError("auth_date in the future")
    if now - auth_date > (max_age if max_age > 0 else DEFAULT_MAX_AGE):
        raise InitDataError("initData expired")

    try:
        user = json.loads(pairs["user"])
        int(user["id"])
    except (KeyError, ValueError, TypeError) as e:
        raise InitDataError("user missing") from e

    return InitData(user=user, auth_date=auth_date, start_param=pairs.get("start_param"),
                    query_id=pairs.get("query_id"), raw=pairs)


def sign_init_data(fields: dict, bot_token: str) -> str:
    """Builds a valid initData string. For tests and local tooling only."""
    pairs = {k: (json.dumps(v, separators=(",", ":")) if isinstance(v, dict) else str(v))
             for k, v in fields.items()}
    pairs["hash"] = hmac.new(_secret_key(bot_token), _check_string(pairs).encode(),
                             hashlib.sha256).hexdigest()
    return urlencode(pairs)


def log_auth_failure(request: Request, reason: str, user_id: int | None = None) -> None:
    """One line per failed login: the reason, the client IP, the path and (when the signature was good) the user id.
    Never the initData, its hash or any header."""
    now = time.monotonic()
    while _logged and now - _logged[0] > 60:
        _logged.popleft()
    if len(_logged) >= _LOG_PER_MINUTE:
        return
    _logged.append(now)
    from app.guard import client_ip  # avoid import cycle
    log.warning("auth failed: %s ip=%s path=%s%s", reason, client_ip(request.scope), request.url.path,
                f" user={user_id}" if user_id is not None else "")


# ───────────────────────── FastAPI dependencies ─────────────────────────

async def require_init_data(request: Request) -> InitData:
    s = get_settings()
    header = request.headers.get("Authorization", "")
    scheme, _, raw = header.partition(" ")

    if s.is_dev and s.dev_auth_bypass and not raw:
        return InitData(user={"id": s.dev_user_id, "first_name": "Dev", "language_code": "en"},
                        auth_date=int(time.time()))

    if scheme.lower() != "tma" or not raw:
        log_auth_failure(request, "missing initData")
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing Telegram initData",
                            headers={"WWW-Authenticate": "tma"})
    try:
        return validate_init_data(raw, s.bot_token, s.init_data_max_age)
    except InitDataError as e:
        log_auth_failure(request, str(e))
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, f"invalid initData: {e}") from e


async def current_user(request: Request, init: InitData = Depends(require_init_data),
                       session: AsyncSession = Depends(get_session)) -> User:
    from app.services.users import upsert_user  # avoid import cycle
    user = await session.get(User, init.user_id)
    if user is None:  # first call wasn't /auth/verify; create the user without a referral
        user, _ = await upsert_user(session, init, with_referral=False)
        await session.commit()
    if user.is_blocked:
        log_auth_failure(request, "account blocked", user.telegram_id)
        raise HTTPException(status.HTTP_403_FORBIDDEN, "account blocked")
    request.state.lang = user.lang   # lets error handlers answer in the person's language
    await apply_timezone(request, user, session)
    return user


async def apply_timezone(request: Request, user: User, session: AsyncSession) -> None:
    """The app sends its IANA timezone in X-Timezone; the server validates and stores it (changes limited, see
    economy.propose_timezone) and makes the rest of the request use the person's day."""
    from app.services import economy  # avoid import cycle
    if economy.propose_timezone(user, request.headers.get("X-Timezone")):
        await session.commit()
    economy.use_timezone(user.tz)
