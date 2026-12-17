"""The sky's events of one week (Medea's letters): the moon's four phases, the planets entering a sign, and a planet
turning retrograde or direct. Computed with astronomy-engine (tropical zodiac, as the horoscopes); no paid API.

events(start, days=7) -> [{"date", "kind": moon|ingress|retro|direct, "code" (moon), "planet", "sign"}], by time.
Ingresses and stations are found by sampling every 6 hours then narrowed to about a minute.
"""
from datetime import date, datetime, timedelta, timezone

import astronomy as A

from app.core import astro
from app.core.chart import _tropical

BODIES = [("sun", A.Body.Sun), ("mercury", A.Body.Mercury), ("venus", A.Body.Venus), ("mars", A.Body.Mars),
          ("jupiter", A.Body.Jupiter), ("saturn", A.Body.Saturn)]
QUARTERS = ["new_moon", "first_quarter", "full_moon", "last_quarter"]
STEP_H = 6


def _t(d: datetime) -> A.Time:
    return A.Time.Make(d.year, d.month, d.day, d.hour, d.minute, d.second)


def _day(t: A.Time) -> str:
    return t.Utc().date().isoformat()


def _motion(body, t: A.Time) -> float:
    return ((_tropical(body, t.AddDays(.5)) - _tropical(body, t.AddDays(-.5))) + 540) % 360 - 180


def _bisect(a: A.Time, b: A.Time, same) -> A.Time:
    """The moment between a and b where same(t) (true at a) turns false, to about a minute."""
    for _ in range(9):
        m = a.AddDays((b.ut - a.ut) / 2)
        a, b = (m, b) if same(m) else (a, m)
    return b


def events(start: date, days: int = 7) -> list[dict]:
    t0 = _t(datetime(start.year, start.month, start.day, tzinfo=timezone.utc))
    t1 = t0.AddDays(days)
    out: list[tuple[float, dict]] = []
    mq = A.SearchMoonQuarter(t0)
    while mq.time.ut < t1.ut:
        out.append((mq.time.ut, {"date": _day(mq.time), "kind": "moon", "code": QUARTERS[mq.quarter]}))
        mq = A.NextMoonQuarter(mq)
    steps = days * 24 // STEP_H
    for pid, body in BODIES:
        prev_t, prev_lon = t0, _tropical(body, t0)
        prev_mv = None if pid == "sun" else _motion(body, t0)
        for i in range(1, steps + 1):
            t = t0.AddDays(i * STEP_H / 24)
            lon = _tropical(body, t)
            if int(lon // 30) != int(prev_lon // 30):
                s0 = int(prev_lon // 30)
                at = _bisect(prev_t, t, lambda x: int(_tropical(body, x) // 30) == s0)
                out.append((at.ut, {"date": _day(at), "kind": "ingress", "planet": pid, "sign": astro.SIGNS[int(lon // 30)]}))
            if prev_mv is not None:
                mv = _motion(body, t)
                if (mv < 0) != (prev_mv < 0):
                    neg = prev_mv < 0
                    at = _bisect(prev_t, t, lambda x: (_motion(body, x) < 0) == neg)
                    out.append((at.ut, {"date": _day(at), "kind": "retro" if mv < 0 else "direct", "planet": pid}))
                prev_mv = mv
            prev_t, prev_lon = t, lon
    return [e for _, e in sorted(out, key=lambda x: x[0])]


def week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())
