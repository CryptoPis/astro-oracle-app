"""Deleting a person's data on request (/delete_me), keeping only what the books need.

Removed: the profile (name, username, photo link, birth date/time/place and its geocoding, language, timezone, streak),
every reading (with the questions typed into them), the dream journal, the daily counters.
Kept, anonymised: the coin ledger and payment rows (amounts, reasons, dates), which move to a one-off pseudonymous account
(a random negative id that is stored nowhere else), and the referral rows. Coins left on the balance are lost.
A keyed hash of the Telegram id stays in `deleted_accounts` so the welcome bonus cannot be collected again.
The shared AI caches hold no personal data. Photos for readings are never stored (see practices2.vision).
"""
import hashlib
import hmac
import secrets

from sqlalchemy import String, cast, delete, literal, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import ActionCounter, CoinTransaction, DeletedAccount, DreamEntry, Reading, Referral, User


def id_hash(user_id: int) -> str:
    key = hashlib.sha256(("deleted-accounts:" + get_settings().bot_token).encode()).digest()
    return hmac.new(key, str(int(user_id)).encode(), hashlib.sha256).hexdigest()


async def was_deleted(session: AsyncSession, user_id: int) -> bool:
    return await session.scalar(select(DeletedAccount.id_hash).where(DeletedAccount.id_hash == id_hash(user_id))) is not None


def _ledger_tables() -> list:
    """Tables with a user_id column that are kept (anonymised) instead of deleted."""
    tables = [CoinTransaction]
    try:
        from app.models import Payment   # added with the Stars payments
        tables.append(Payment)
    except ImportError:
        pass
    return tables


async def delete_personal_data(session: AsyncSession, user_id: int) -> dict | None:
    """Returns what was removed/kept (counts only), or None if there is no such person. The caller commits."""
    user = await session.get(User, user_id)
    if user is None:
        return None
    pseudo = -(secrets.randbelow(2**47) + 1)
    while await session.get(User, pseudo) is not None:
        pseudo = -(secrets.randbelow(2**47) + 1)
    session.add(User(telegram_id=pseudo, lang="en", astro_coins=0, streak=0, is_blocked=True, is_premium=False))
    session.add(DeletedAccount(id_hash=id_hash(user_id)))
    await session.flush()

    kept = {}
    for table in _ledger_tables():
        res = await session.execute(update(table).where(table.user_id == user_id).values(user_id=pseudo))
        kept[table.__tablename__] = res.rowcount
    if "payments" in kept:   # the invoice payload carries the Telegram id: blank it, the row stays for the books
        from app.models import Payment
        await session.execute(update(Payment).where(Payment.user_id == pseudo).values(payload=literal("deleted:") + cast(Payment.id, String)))
    await session.execute(update(Referral).where(Referral.invitee_id == user_id).values(invitee_id=pseudo))
    await session.execute(update(Referral).where(Referral.inviter_id == user_id).values(inviter_id=pseudo))
    await session.execute(update(User).where(User.referred_by == user_id).values(referred_by=None))
    removed = {}
    for table in (Reading, DreamEntry, ActionCounter):
        res = await session.execute(delete(table).where(table.user_id == user_id))
        removed[table.__tablename__] = res.rowcount
    await session.execute(delete(User).where(User.telegram_id == user_id))
    return {"removed": removed, "kept_anonymised": kept}
