"""The New Year season (Medea's New Year chest): the dates, the coming year's sky, month by month. Pure, no AI: the code
decides every fact, the AI only phrases them (app/api/newyear.py).

- season(day): the festive window is 20 December .. 14 January (the person's own calendar day). In December the year
  being welcomed is next year; in January it is the year that has just begun.
- year_sky(year): what the sky does in each month of that year, computed with astronomy-engine (tropical zodiac, the
  same as the horoscopes): the slow planets (Mars .. Saturn) entering a sign, every planet from Mercury to Saturn turning
  retrograde or direct, and the eclipses. Computed once per year and kept (about a second the first time).
"""
from datetime import date, datetime, timezone
from functools import lru_cache

import astronomy as A

from app.core import astro, sky_events
from app.core.chart import _tropical

START = (12, 20)    # the season opens on 20 December
END = (1, 14)       # and closes after 14 January (the old-style New Year included)
INGRESS_PLANETS = {"mars", "jupiter", "saturn"}   # the Sun moves every month, Mercury and Venus too often to be news
STATION_PLANETS = {"mercury", "venus", "mars", "jupiter", "saturn"}


def season(day: date) -> dict:
    """on: inside the festive window; year: the year being welcomed; before: it has not begun yet (December)."""
    before = day.month == 12
    on = (day.month, day.day) >= START or (day.month, day.day) <= END
    year = day.year + 1 if before else day.year
    return {"on": on, "year": year, "before": before, "opens": date(year, 1, 1).isoformat(),
            "starts": date(year - 1, *START).isoformat(), "ends": date(year, *END).isoformat()}


def _t(d: date) -> A.Time:
    return A.Time.Make(d.year, d.month, d.day, 0, 0, 0)


def _sign_at(body, t: A.Time) -> str:
    return astro.SIGNS[int(_tropical(body, t) // 30)]


def eclipses(year: int) -> list[dict]:
    """The year's solar and lunar eclipses: date, kind (solar | lunar), type (total | annular | partial | penumbral |
    hybrid) and the sign of the Sun (solar) or the Moon (lunar) at the peak."""
    t0, end = _t(date(year, 1, 1)), _t(date(year + 1, 1, 1)).ut
    out = []
    s = A.SearchGlobalSolarEclipse(t0)
    while s.peak.ut < end:
        out.append({"date": s.peak.Utc().date().isoformat(), "kind": "solar", "type": s.kind.name.lower(),
                    "sign": _sign_at(A.Body.Sun, s.peak)})
        s = A.NextGlobalSolarEclipse(s.peak)
    m = A.SearchLunarEclipse(t0)
    while m.peak.ut < end:
        out.append({"date": m.peak.Utc().date().isoformat(), "kind": "lunar", "type": m.kind.name.lower(),
                    "sign": _sign_at(A.Body.Moon, m.peak)})
        m = A.NextLunarEclipse(m.peak)
    return sorted(out, key=lambda e: e["date"])


@lru_cache(maxsize=4)
def year_sky(year: int) -> tuple[tuple[dict, ...], ...]:
    """12 tuples (January .. December), each the month's events by date:
    {"date", "kind": ingress | retro | direct | eclipse, "planet", "sign", "type" (eclipses)}.
    A tuple of tuples so the cached value cannot be changed by a caller."""
    days = (date(year + 1, 1, 1) - date(year, 1, 1)).days
    evs = [e for e in sky_events.events(date(year, 1, 1), days)
           if (e["kind"] == "ingress" and e["planet"] in INGRESS_PLANETS)
           or (e["kind"] in ("retro", "direct") and e["planet"] in STATION_PLANETS)]
    evs += [{"date": e["date"], "kind": "eclipse", "planet": "sun" if e["kind"] == "solar" else "moon", "sign": e["sign"],
             "type": e["type"]} for e in eclipses(year)]
    months: list[list[dict]] = [[] for _ in range(12)]
    for e in sorted(evs, key=lambda e: e["date"]):
        d = date.fromisoformat(e["date"])
        if d.year == year:
            months[d.month - 1].append(e)
    return tuple(tuple(m) for m in months)


def where_at_start(year: int) -> dict[str, str]:
    """The signs of Jupiter and Saturn (the year's long weather) and Uranus, Neptune, Pluto on 1 January."""
    t = _t(date(year, 1, 1))
    bodies = {"jupiter": A.Body.Jupiter, "saturn": A.Body.Saturn, "uranus": A.Body.Uranus, "neptune": A.Body.Neptune,
              "pluto": A.Body.Pluto}
    return {k: _sign_at(b, t) for k, b in bodies.items()}


def describe(e: dict) -> str:
    """One event as an English line for the AI (the facts it must keep)."""
    p = e["planet"].capitalize()
    if e["kind"] == "ingress":
        return f"{e['date']}: {p} enters {e['sign']}"
    if e["kind"] == "retro":
        return f"{e['date']}: {p} turns retrograde"
    if e["kind"] == "direct":
        return f"{e['date']}: {p} turns direct"
    return f"{e['date']}: {e['type']} {'solar' if e['planet'] == 'sun' else 'lunar'} eclipse in {e['sign']}"


def sky_lines(year: int) -> list[str]:
    """The year's sky for the AI: where the slow planets stand, then every month's events (or 'quiet')."""
    start = where_at_start(year)
    lines = ["On 1 January: " + ", ".join(f"{k.capitalize()} in {v}" for k, v in start.items())]
    for i, m in enumerate(year_sky(year)):
        name = date(year, i + 1, 1).strftime("%B")
        lines.append(f"{name}: " + ("; ".join(describe(e) for e in m) if m else "no major planetary event"))
    return lines


def now() -> datetime:
    return datetime.now(timezone.utc)
