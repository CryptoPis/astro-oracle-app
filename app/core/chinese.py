"""The Chinese zodiac (v1: the birth date only, no birth hour). Pure, no AI: the code decides the facts, the AI only phrases.

The popular zodiac year starts on the Chinese (lunar) New Year, not on January 1: someone born in January or early
February often belongs to the previous animal. BaZi's year starts at Li Chun (about February 4) instead: not used in v1.
NEW_YEAR is the lunar New Year of 1900..2099 as MMDD, generated once with the `lunardate` package
(`LunarDate(y, 1, 1).to_solar_date()`), never typed from memory (tests/test_chinese.py checks known dates).
Rules: knowledge/claude/CHINESE_STATION.md (the owner's spec).
"""
from datetime import date

FIRST = 1900
NEW_YEAR = "0131 0219 0208 0129 0216 0204 0125 0213 0202 0122 0210 0130 0218 0206 0126 0214 0203 0123 0211 0201 0220 0208 0128 0216 0205 0124 0213 0202 0123 0210 0130 0217 0206 0126 0214 0204 0124 0211 0131 0219 0208 0127 0215 0205 0125 0213 0202 0122 0210 0129 0217 0206 0127 0214 0203 0124 0212 0131 0218 0208 0128 0215 0205 0125 0213 0202 0121 0209 0130 0217 0206 0127 0215 0203 0123 0211 0131 0218 0207 0128 0216 0205 0125 0213 0202 0220 0209 0129 0217 0206 0127 0215 0204 0123 0210 0131 0219 0207 0128 0216 0205 0124 0212 0201 0122 0209 0129 0218 0207 0126 0214 0203 0123 0210 0131 0219 0208 0128 0216 0205 0125 0212 0201 0122 0210 0129 0217 0206 0126 0213 0203 0123 0211 0131 0219 0208 0128 0215 0204 0124 0212 0201 0122 0210 0130 0217 0206 0126 0214 0202 0123 0211 0201 0219 0208 0128 0215 0204 0124 0212 0202 0121 0209 0129 0217 0205 0126 0214 0203 0123 0211 0131 0219 0207 0127 0215 0205 0124 0212 0202 0122 0209 0129 0217 0206 0126 0214 0203 0124 0210 0130 0218 0207 0127 0215 0205 0125 0212 0201 0121".split()

ANIMALS = ["rat", "ox", "tiger", "rabbit", "dragon", "snake", "horse", "goat", "monkey", "rooster", "dog", "pig"]
FIXED_ELEMENT = {"rat": "water", "ox": "earth", "tiger": "wood", "rabbit": "wood", "dragon": "earth", "snake": "fire",
                 "horse": "fire", "goat": "earth", "monkey": "metal", "rooster": "metal", "dog": "earth", "pig": "water"}
STEM = ["metal", "metal", "water", "water", "wood", "wood", "fire", "fire", "earth", "earth"]   # by the year's last digit
GENERATES = {"wood": "fire", "fire": "earth", "earth": "metal", "metal": "water", "water": "wood"}
CONTROLS = {"wood": "earth", "earth": "water", "water": "fire", "fire": "metal", "metal": "wood"}
TRINES = [{"rat", "dragon", "monkey"}, {"ox", "snake", "rooster"}, {"tiger", "horse", "dog"}, {"rabbit", "goat", "pig"}]
HARMONY = [{"rat", "ox"}, {"tiger", "pig"}, {"rabbit", "dog"}, {"dragon", "rooster"}, {"snake", "monkey"}, {"horse", "goat"}]
CLASH = [{"rat", "horse"}, {"ox", "goat"}, {"tiger", "monkey"}, {"rabbit", "rooster"}, {"dragon", "dog"}, {"snake", "pig"}]
BASE = {"trine": 85, "harmony": 80, "neutral": 60, "clash": 35}


def new_year(y: int) -> date:
    if not FIRST <= y < FIRST + len(NEW_YEAR):
        raise ValueError("year out of range")
    s = NEW_YEAR[y - FIRST]
    return date(y, int(s[:2]), int(s[2:]))


def chinese_year(d: date) -> int:
    """The zodiac year a date belongs to (before that year's lunar New Year: the previous one)."""
    return d.year if d >= new_year(d.year) else d.year - 1


def animal(y: int) -> str:
    return ANIMALS[(y - 4) % 12]


def year_facts(y: int) -> dict:
    a = animal(y)
    return {"year": y, "animal": a, "element": STEM[y % 10], "yin_yang": "yang" if y % 2 == 0 else "yin",
            "fixed_element": FIXED_ELEMENT[a], "starts": new_year(y).isoformat()}


def of_date(d: date) -> dict:
    return year_facts(chinese_year(d))


def relation(a: str, b: str) -> str:
    """trine, harmony, clash or neutral (the same animal is neutral)."""
    if a == b:
        return "neutral"
    p = {a, b}
    if any(p <= t for t in TRINES):
        return "trine"
    if p in HARMONY:
        return "harmony"
    if p in CLASH:
        return "clash"
    return "neutral"


def element_flow(e1: str, e2: str) -> str:
    if e1 == e2:
        return "same"
    if GENERATES[e1] == e2 or GENERATES[e2] == e1:
        return "generating"
    return "controlling"


def compat(a: dict, b: dict) -> dict:
    """Two people's year facts -> relation, element flow and percent (code decides; the AI only explains)."""
    rel, flow = relation(a["animal"], b["animal"]), element_flow(a["element"], b["element"])
    pct = BASE[rel] + {"generating": 5, "controlling": -5, "same": 0}[flow]
    return {"relation": rel, "flow": flow, "percent": max(20, min(95, pct))}


def year_outlook(mine: str, year_animal: str) -> str:
    """own (ben ming nian: a year of change and care, not bad luck), clash, support (trine or harmony) or neutral."""
    if mine == year_animal:
        return "own"
    r = relation(mine, year_animal)
    return "clash" if r == "clash" else "support" if r in ("trine", "harmony") else "neutral"


UPCOMING_DAYS = 75   # the coming Chinese year is shown from about 20 November (2027's starts on 6 February)


def upcoming(d: date) -> dict | None:
    """The next Chinese year's facts while its New Year is at most UPCOMING_DAYS away, else None."""
    y = chinese_year(d) + 1
    if not FIRST <= y < FIRST + len(NEW_YEAR):
        return None
    return year_facts(y) if (new_year(y) - d).days <= UPCOMING_DAYS else None
