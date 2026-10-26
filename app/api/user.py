from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.common import ProfileUpdate
from app.config import get_settings
from app.core import astro
from app.db import get_session
from app.models import User
from app.security import InitData, apply_timezone, current_user, require_init_data
from app.api.wallet import wallet
from app.services import economy
from app.services.users import profile_payload, upsert_user

auth_router = APIRouter(prefix="/api/auth", tags=["auth"])
user_router = APIRouter(prefix="/api/user", tags=["user"])


@auth_router.post("/verify")
async def verify(request: Request, init: InitData = Depends(require_init_data),
                 session: AsyncSession = Depends(get_session)):
    """Call once on app start. Validates initData, creates or updates the user,
    and applies a referral from `startapp=ref_<id>` on first launch."""
    user, flags = await upsert_user(session, init, with_referral=True)
    await apply_timezone(request, user, session)
    await session.commit()
    if user.is_blocked:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "account blocked")
    cfg = get_settings()
    links = {k: u for k, u in (("privacy", cfg.privacy_url), ("terms", cfg.terms_url)) if u.startswith("https://")}
    return {"ok": True, **flags, "links": links, "user": await profile_payload(session, user),
            "moon": astro.moon_phase(user.lang),
            "economy": {**await wallet(session, user), "streak_rewards": economy.STREAK_REWARDS}}


@user_router.get("/profile")
async def get_profile(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    return {"user": await profile_payload(session, user)}


@user_router.patch("/profile")
async def update_profile(body: ProfileUpdate, user: User = Depends(current_user),
                         session: AsyncSession = Depends(get_session)):
    changes = body.model_dump(exclude_unset=True)
    if "birth_city" in changes and changes["birth_city"] != user.birth_city:
        user.birth_lat = user.birth_lon = user.birth_tz = None  # re-geocoded on the next chart request
    for field_name, value in changes.items():
        setattr(user, field_name, value)
    if changes.get("lang"):
        user.lang_chosen = True   # a language sent by the app is always the person's own choice
    await session.commit()
    await session.refresh(user)
    return {"user": await profile_payload(session, user)}


@user_router.post("/daily-reward")
async def daily_reward(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    result = await economy.claim_daily(session, user.telegram_id)
    if result is None:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            {"code": "already_claimed", "message": "Daily reward already claimed today."})
    await session.commit()
    return {"ok": True, "reward": result}
