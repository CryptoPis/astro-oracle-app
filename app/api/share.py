"""Share-to-story images. Telegram's shareToStory needs a public HTTPS URL, so the Mini App uploads the card it
rendered on a canvas and gets a short-lived link back. Images live in memory only (one process on Render):
at most MAX_ITEMS and MAX_TOTAL_BYTES in all (oldest go first), each deleted after TTL seconds. Uploads need a logged-in user and are capped per day.
"""
import io
import os
import secrets
import time
from collections import OrderedDict

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_session
from app.models import User
from app.security import current_user
from app.services import economy

router = APIRouter(tags=["share"])

MAX_BYTES = 3 * 1024 * 1024
MAX_ITEMS = 200
MAX_TOTAL_BYTES = int(os.environ.get("SHARE_MAX_TOTAL_BYTES", 64 * 1024 * 1024))   # RAM for all images together
TTL = 3600
DAILY_UPLOADS = 20
_images: "OrderedDict[str, tuple[bytes, str, float]]" = OrderedDict()
_MAGIC = {b"\x89PNG\r\n\x1a\n": ("png", "image/png"), b"\xff\xd8\xff": ("jpg", "image/jpeg")}


_total = 0   # bytes held in _images
MAX_PIXELS = 4096 * 4096   # a story card is 1080x1920; checked before any decoding


def reencode(raw: bytes, kind: str) -> bytes | None:
    """Decodes the upload and writes it again in the same format: only real pixels go out, no metadata or extra bytes
    hidden after the image. None = not a readable image of that kind (or too large)."""
    from PIL import Image, UnidentifiedImageError
    fmt = "PNG" if kind == "png" else "JPEG"
    try:
        im = Image.open(io.BytesIO(raw))
        if im.format != fmt or im.width * im.height > MAX_PIXELS:
            return None
        im.load()
        if fmt == "JPEG" and im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        out = io.BytesIO()
        im.save(out, fmt, **({"quality": 92} if fmt == "JPEG" else {}))
        return out.getvalue()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return None


def _drop_oldest() -> None:
    global _total
    _, (raw, _, _) = _images.popitem(last=False)
    _total -= len(raw)


def _sweep(now: float, incoming: int = 0) -> None:
    """Drops expired images, then the oldest until `incoming` more bytes fit under both caps."""
    global _total
    for key in [k for k, (_, _, exp) in _images.items() if exp < now]:
        _total -= len(_images.pop(key)[0])
    while _images and (len(_images) + (1 if incoming else 0) > MAX_ITEMS or _total + incoming > MAX_TOTAL_BYTES):
        _drop_oldest()


def _store(name: str, raw: bytes, mime: str, now: float) -> None:
    global _total
    _sweep(now, len(raw))
    _images[name] = (raw, mime, now + TTL)
    _total += len(raw)


@router.post("/api/share/image")
async def upload(file: UploadFile = File(...), purpose: str | None = None, user: User = Depends(current_user),
                 session: AsyncSession = Depends(get_session)):
    """purpose=story: the image goes to a Telegram story; the first one a day earns SHARE_REWARD."""
    raw = await file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, {"code": "too_large"})
    kind = next((v for magic, v in _MAGIC.items() if raw.startswith(magic)), None)
    if kind is None or (raw := reencode(raw, kind[0])) is None:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, {"code": "bad_image"})
    if not await economy.bump_counter(session, user.telegram_id, "share", DAILY_UPLOADS):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, {"code": "daily_quota"})
    earned = await economy.share_reward(session, user.telegram_id) if purpose == "story" else 0
    await session.commit()
    name = f"{secrets.token_urlsafe(12)}.{kind[0]}"
    _store(name, raw, kind[1], time.time())
    reward = {"coins_earned": earned, "balance": await economy.balance_of(session, user.telegram_id)} if earned else None
    return {"url": f"{get_settings().public_base_url}/share/{name}", "expires_in": TTL, "reward": reward}


@router.get("/share/{name}", include_in_schema=False)
async def serve(name: str):
    item = _images.get(name)
    if item is None or item[2] < time.time():
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    return Response(item[0], media_type=item[1], headers={"Cache-Control": f"public, max-age={TTL}"})
