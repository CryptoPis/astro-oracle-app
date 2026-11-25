"""Creating a Stars invoice for a coin pack. Behind STARS_ENABLED: while it is false this route answers 404, as if it did not exist."""
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import User
from app.security import current_user
from app.services import economy, stars

log = logging.getLogger(__name__)
router = APIRouter(tags=["stars"])


class InvoiceRequest(BaseModel):
    pack: str = Field(max_length=16)       # a pack id from economy.PACKS; the amount is never taken from the client


@router.post("/api/stars/invoice")
async def invoice(body: InvoiceRequest, request: Request, user: User = Depends(current_user),
                  session: AsyncSession = Depends(get_session)):
    if not stars.enabled():
        raise HTTPException(status.HTTP_404_NOT_FOUND, {"code": "not_available"})
    pack = economy.PACKS.get(body.pack)
    if pack is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, {"code": "unknown_pack"})
    bot = getattr(request.app.state, "bot", None)
    if bot is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, {"code": "unavailable"})
    try:
        link = await stars.create_invoice_link(session, bot, user, body.pack)
    except stars.StarsError as e:
        code = {"daily_quota": status.HTTP_429_TOO_MANY_REQUESTS, "unknown_pack": status.HTTP_400_BAD_REQUEST,
                "not_available": status.HTTP_404_NOT_FOUND}.get(e.code, status.HTTP_503_SERVICE_UNAVAILABLE)
        raise HTTPException(code, {"code": e.code}) from e
    return {"link": link, "pack": body.pack, "stars": pack["stars"], "coins": pack["coins"]}
