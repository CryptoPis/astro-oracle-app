"""Medea's Academy (app/api/academy.py): lessons from the knowledge base, the quiz, levels, coins with a daily cap."""
from tests.test_api import auth, client, offline_geocoding  # noqa: F401  (fixtures + helpers)
from tests.test_economy import _keep_client, balance, person  # noqa: F401


def right(client, uid: int, lid: str) -> int:
    """The right answer, as the server itself computes it (the app never knows it before answering)."""
    from app.api import academy
    c, k = lid.split(".", 1)
    return academy.quiz(uid, c, k, "en")[1]


def test_the_catalogue_is_whole_in_every_language():
    from app.api import academy
    assert academy.TOTAL == 22 + 12 + 10 + 8 + 15 + 7 == academy.LEVELS[-1]
    for c in academy.COURSES:
        for k in academy.keys_of(c):
            for lang in ("ka", "en", "ru"):
                body = academy.lesson_body(c, k, lang)
                assert body["parts"] and all(p["t"] for p in body["parts"]) and academy.title(c, k, lang)
                opts, r = academy.quiz(7, c, k, lang)
                assert len(set(opts)) == 3 and opts[r] == academy.quiz_key(c, k, lang)
    assert academy.quiz(7, "tarot", "fool", "en") == academy.quiz(7, "tarot", "fool", "en")   # fixed, so a retry is reading, not guessing


def test_overview_course_and_lesson(client):
    uid = person(0, birth=False)
    o = client.get("/api/academy", headers=auth(uid)).json()
    assert [c["id"] for c in o["courses"]] == ["tarot", "zodiac", "planets", "moon", "aura", "stones"]
    assert o["level"] == {"n": 0, "done": 0, "next_at": 5, "max": 5} and o["next"] == "tarot.fool"
    assert o["today"] == {"paid": 0, "cap": 3}
    c = client.get("/api/academy/course/tarot", headers=auth(uid)).json()
    assert len(c["lessons"]) == 22 and c["lessons"][0]["drawn"] == 0 and "Waite" in c["source"]
    les = client.get("/api/academy/lesson/zodiac.Leo", headers=auth(uid)).json()
    assert les["title"] == "ლომი" and {f["k"] for f in les["facts"]} == {"element", "mode", "ruler"}
    assert len(les["quiz"]["options"]) == 3 and "answer" not in les["quiz"]
    assert client.get("/api/academy/lesson/tarot.nope", headers=auth(uid)).status_code == 404
    assert client.get("/api/academy/course/runes", headers=auth(uid)).status_code == 404


def test_a_wrong_answer_costs_nothing_and_a_right_one_passes_once(client):
    uid = person(0, birth=False)
    r = right(client, uid, "moon.full_moon")
    w = client.post("/api/academy/lesson/moon.full_moon", headers=auth(uid), json={"choice": (r + 1) % 3}).json()
    assert w == {"correct": False} and balance(uid) == 0
    ok = client.post("/api/academy/lesson/moon.full_moon", headers=auth(uid), json={"choice": r}).json()
    assert ok["correct"] and ok["first"] and ok["coins"] == 2 and ok["reward"]["coins_earned"] == 2 and balance(uid) == 2
    again = client.post("/api/academy/lesson/moon.full_moon", headers=auth(uid), json={"choice": r}).json()
    assert again["correct"] and not again["first"] and again["coins"] == 0 and "reward" not in again and balance(uid) == 2
    assert client.post("/api/academy/lesson/moon.full_moon", headers=auth(uid), json={"choice": 3}).status_code == 422
    assert client.get("/api/academy/lesson/moon.full_moon", headers=auth(uid)).json()["done"] is True


def test_coins_for_three_lessons_a_day_and_the_course_bonus_and_levels(client):
    from app.api import academy
    uid = person(0, birth=False)
    out = None
    for k in academy.keys_of("stones"):     # 7 lessons: the first 3 earn coins, the course bonus comes with the 7th
        lid = f"stones.{k}"
        out = client.post(f"/api/academy/lesson/{lid}", headers=auth(uid), json={"choice": right(client, uid, lid)}).json()
        assert out["correct"] and out["first"]
    assert out["bonus"] == 10 and out["coins"] == 0 and out["course"] == {"id": "stones", "total": 7, "done": 7}
    assert balance(uid) == 3 * 2 + 10 and out["today"] == {"paid": 3, "cap": 3}
    assert out["level"]["n"] == 1 and out["level"]["next_at"] == 15
    o = client.get("/api/academy", headers=auth(uid)).json()
    assert o["level"]["done"] == 7 and o["next"] == "tarot.fool"


def test_someone_elses_progress_is_their_own_and_erased_with_them(client):
    a, b = person(0, birth=False), person(0, birth=False)
    client.post("/api/academy/lesson/aura.red", headers=auth(a), json={"choice": right(client, a, "aura.red")})
    assert client.get("/api/academy", headers=auth(b)).json()["level"]["done"] == 0
    assert client.get("/api/academy", headers=auth(a)).json()["level"]["done"] == 1
    import asyncio

    from sqlalchemy import func, select

    from app.db import SessionLocal
    from app.models import AcademyLesson
    from app.services.erasure import delete_personal_data

    async def erase_and_count():
        async with SessionLocal() as s:
            await delete_personal_data(s, a)
            await s.commit()
            return await s.scalar(select(func.count()).select_from(AcademyLesson).where(AcademyLesson.user_id == a))
    assert asyncio.run(erase_and_count()) == 0


def test_next_station_is_wired():
    """/next: the shelf books' room spot (no overlap), its module and json, every ac_ key in ka/en/ru, its clip."""
    import json
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    ch = root / "static" / "next" / "chamber"
    hot = {h["id"]: h for h in json.loads((ch / "room2" / "room3.json").read_text(encoding="utf-8"))["hotspots"]}
    c = hot["academy"]
    assert c["station"] == "academy" and c["w"] * 390 >= 34
    for h in hot.values():
        if h["id"] != "academy":
            apart = c["x"] + c["w"] <= h["x"] or h["x"] + h["w"] <= c["x"] or c["y"] + c["h"] <= h["y"] or h["y"] + h["h"] <= c["y"]
            assert apart, h["id"]
    assert 'academy: "academy2"' in (ch / "main.js").read_text(encoding="utf-8")
    mod = (ch / "academy2.js").read_text(encoding="utf-8")
    from app.api import academy
    keys = {k for k in re.findall(r'"(ac_[A-Za-z_0-9]+)"', mod) if not k.endswith("_")} \
        | {f"ac_c_{x}" for x in academy.COURSES} | {f"ac_q_{x}" for x in academy.COURSES} | {f"ac_lv_{n}" for n in range(6)} \
        | {f"ac_p_{k}" for k in ("meaning", "supportive", "challenging", "advice", "reversed", "themes", "lore", "tip")} \
        | {f"ac_f_{k}" for k in ("element", "mode", "ruler", "day", "color", "metal", "stones", "plants", "animal", "keyword")} \
        | {"st_academy", "sub_academy", "motto_academy", "tour_academy", "ac_s_shelf", "ac_s_lesson", "ac_s_passed"}
    st = (ch / "stations.js").read_text(encoding="utf-8")
    block = st[st.index("const TX7"):]
    for lang in ("ka", "en", "ru"):
        part = block[block.index(f"  {lang}: {{"):]
        part = part[:part.index("\n  },")]
        missing = [k for k in keys if f"{k}:" not in part]
        assert not missing, (lang, missing)
    media = (ch / "media.js").read_text(encoding="utf-8")
    m = re.search(r'"academy":\{[^}]*"clips":\["(/static/next/media/academy-loop(?:-a)?\.[0-9a-f]{10}\.mp4)"\]', media)
    assert m and (root / m.group(1).lstrip("/")).is_file()
