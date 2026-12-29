"""The admin /stats report: counts only, no names, ids or texts. Used by the bot command and tests."""
import html
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai import stats as ai_stats
from app.config import get_settings
from app.models import CoinTransaction, User


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)   # created_at columns are naive UTC


async def build(session: AsyncSession) -> dict:
    now = _utc_now()
    day_ago, week_ago = now - timedelta(days=1), now - timedelta(days=7)
    total = await session.scalar(select(func.count()).select_from(User)) or 0
    coins = await session.scalar(select(func.coalesce(func.sum(User.astro_coins), 0))) or 0
    new_24h = await session.scalar(select(func.count()).select_from(User).where(User.created_at >= day_ago)) or 0
    new_7d = await session.scalar(select(func.count()).select_from(User).where(User.created_at >= week_ago)) or 0
    langs = {(l or "?"): c for l, c in (await session.execute(select(User.lang, func.count()).group_by(User.lang))).all()}
    spent = {}
    for label, since in (("24h", day_ago), ("7d", week_ago)):
        rows = (await session.execute(
            select(CoinTransaction.reason, func.sum(-CoinTransaction.amount))
            .where(CoinTransaction.reason.like("spend_%"), CoinTransaction.created_at >= since)
            .group_by(CoinTransaction.reason))).all()
        spent[label] = {r[len("spend_"):]: int(n) for r, n in rows}
    active_24h = await session.scalar(select(func.count()).select_from(User).where(User.last_seen_at >= day_ago)) or 0
    active_7d = await session.scalar(select(func.count()).select_from(User).where(User.last_seen_at >= week_ago)) or 0
    sources = {(src or "direct"): c for src, c in (await session.execute(
        select(User.source, func.count()).where(User.created_at >= week_ago).group_by(User.source))).all()}
    retention = await _retention(session, now)
    ai = await ai_stats.today()
    from app.services import stars as stars_service
    revenue = await stars_service.revenue(session)
    cerr = {k[5:]: v for k, v in ai.items() if k.startswith("cerr:")}
    return {"stars": revenue, "client_errors": {"total": ai.get("cerr_total", 0), "top": sorted(cerr.items(), key=lambda x: -x[1])[:5]},
            "users": total, "coins_in_circulation": int(coins), "new_24h": new_24h, "new_7d": new_7d, "langs": langs,
            "spent": spent, "ai": ai, "active_24h": active_24h, "active_7d": active_7d, "sources_7d": sources,
            "retention": retention}


async def _retention(session: AsyncSession, now: datetime) -> dict:
    """Of the people who joined in the last 30 days and are old enough to be counted, the share seen again at least one
    (D1) or seven (D7) days after joining. last_seen_at keeps only the latest visit, so this reads "came back on day N
    or later": a rough guide for a small app, not a cohort table."""
    rows = (await session.execute(select(User.created_at, User.last_seen_at)
                                  .where(User.created_at >= now - timedelta(days=30)))).all()
    out = {}
    for label, days in (("d1", 1), ("d7", 7)):
        cohort = [(c, s) for c, s in rows if c is not None and c <= now - timedelta(days=days)]
        back = sum(1 for c, s in cohort if s is not None and s >= c + timedelta(days=days))
        out[label] = {"cohort": len(cohort), "back": back, "pct": round(100 * back / len(cohort)) if cohort else None}
    return out


def format_text(r: dict) -> str:
    ai = r["ai"]
    calls = sum(v for k, v in ai.items() if k.startswith("call:"))
    rate = ai_stats.cache_hit_rate(ai)
    langs = ", ".join(f"{l.upper()} {c}" for l, c in sorted(r["langs"].items(), key=lambda x: -x[1]))
    spent = r["spent"]["24h"]
    lines = [
        "📊 <b>Stats</b>",
        f"👥 Users: <b>{r['users']}</b> (new: {r['new_24h']} in 24h, {r['new_7d']} in 7d)",
        f"🔥 Active: {r.get('active_24h', 0)} in 24h, {r.get('active_7d', 0)} in 7d"
        + "".join(f" · {k.upper()} {v['pct']}% of {v['cohort']}" for k, v in (r.get("retention") or {}).items()
                  if v.get("cohort")),
        f"🧭 New by source (7d): " + (", ".join(f"{html.escape(k)} {v}" for k, v in
                                       sorted((r.get("sources_7d") or {}).items(), key=lambda x: -x[1])) or "-"),
        f"🌍 Languages: {html.escape(langs) or '-'}",
        f"🪐 $AST in circulation: <b>{r['coins_in_circulation']:,}</b>",
        f"🪙 Spent 24h: <b>{sum(spent.values())}</b> · 7d: <b>{sum(r['spent']['7d'].values())}</b>"
        + (" · " + ", ".join(f"{k} {v}" for k, v in sorted(spent.items(), key=lambda x: -x[1])) if spent else ""),
        f"🤖 AI today (UTC): <b>{calls}</b> answers, {ai.get('requests', 0)} model requests",
        f"   429s: {ai.get('rate_limited', 0)} · fallbacks: {ai.get('fallback', 0)} · busy answers: {ai.get('busy', 0)}"
        f" · timeouts: {ai.get('timeouts', 0)} · cache hit rate: {'-' if rate is None else str(rate) + '%'}",
    ]
    sv = r.get("stars") or {}
    if sv.get("days30") or sv.get("refunded30") or sv.get("review") or get_settings().stars_enabled:
        packs = ", ".join(f"{k} x{n}" for k, n in sorted((sv.get("packs30") or {}).items()))
        lines.append(f"⭐ Stars: today <b>{sv.get('today', 0)}</b> · 30 days <b>{sv.get('days30', 0)}</b> · payers {sv.get('payers30', 0)}"
                     f" · packs {html.escape(packs) or '-'} · refunded {sv.get('refunded30', 0)}" + (f" · <b>{sv['review']} to review</b>" if sv.get("review") else ""))
    if ai.get("liveness_unavailable") or ai.get("liveness_ok"):   # the aura selfie's on-device head-turn check
        lines.append(f"🪞 Aura liveness today: ok {ai.get('liveness_ok', 0)} · unavailable (library did not load) {ai.get('liveness_unavailable', 0)}")
    ce = r.get("client_errors") or {}
    lines.append(f"🐞 App errors today: <b>{ce.get('total', 0)}</b>" + "".join(f"\n   {html.escape(k)}: {v}" for k, v in ce.get("top", [])))
    return "\n".join(lines)
