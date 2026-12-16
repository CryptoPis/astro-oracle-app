"""The cat's yes/no oracle (app/api/cat.py): three free questions a day, the same typed question keeps its answer."""
from tests.test_api import auth, client, offline_geocoding  # noqa: F401  (fixtures + helpers)
from tests.test_economy import _keep_client, balance, person  # noqa: F401


def ask(client, uid: int, q: str | None = None):
    return client.post("/api/cat", headers=auth(uid), json={"question": q} if q is not None else {})


def test_three_questions_a_day_then_the_cat_sleeps(client):
    uid = person(0, birth=False)   # no birth date needed, no coins needed
    assert client.get("/api/cat", headers=auth(uid)).json() == {"left": 3, "max": 3}
    for left in (2, 1, 0):
        r = ask(client, uid, f"question {left}")
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["answer"] in ("yes", "no") and 0 <= j["line"] < 4 and j["left"] == left and j["repeat"] is False
    r = ask(client, uid, "one more")
    assert r.status_code == 429 and r.json()["detail"]["code"] == "cat_sleeps"
    assert client.get("/api/cat", headers=auth(uid)).json()["left"] == 0
    assert balance(uid) == 0   # free: no coins move


def test_the_same_question_keeps_its_answer_and_costs_nothing(client):
    uid = person(0, birth=False)
    a = ask(client, uid, "Will it rain tomorrow?").json()
    b = ask(client, uid, "  will it   RAIN tomorrow ").json()   # case, spaces and the question mark do not matter
    assert b["repeat"] is True and (b["answer"], b["line"]) == (a["answer"], a["line"]) and b["left"] == a["left"] == 2
    for _ in range(2):
        ask(client, uid, f"other {_}")
    assert ask(client, uid, "will it rain tomorrow").status_code == 200   # still answered after the day's three


def test_a_question_kept_in_the_heart_counts_each_time(client):
    uid = person(0, birth=False)
    seen = {ask(client, uid).json()["left"] for _ in range(3)}
    assert seen == {2, 1, 0} and ask(client, uid, "").status_code == 429


def test_answers_cover_both_sides():
    from datetime import date
    from app.api.cat import toss
    got = {toss(7, date(2026, 12, 15), f"q{i}")[0] for i in range(40)}
    assert got == {"yes", "no"}
    assert toss(7, date(2026, 12, 15), "q1") == toss(7, date(2026, 12, 15), "q1")


def test_too_long_a_question_is_refused(client):
    uid = person(0, birth=False)
    assert ask(client, uid, "x" * 201).status_code == 422


def test_next_station_is_wired():
    """/next: the room's cat is a station, its scene module and json, every ct_ key it uses in ka/en/ru, its clip in media.js."""
    import json
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    ch = root / "static" / "next" / "chamber"
    room = json.loads((ch / "room2" / "room3.json").read_text(encoding="utf-8"))
    assert {h["id"]: h for h in room["hotspots"]}["cat"]["station"] == "cat"
    assert 'cat: "cat2"' in (ch / "main.js").read_text(encoding="utf-8")
    assert '"candles", "cat"' in (ch / "room2.js").read_text(encoding="utf-8")
    assert '{ id: "cat", view: "cat", art: "cat" }' in (ch / "stations.js").read_text(encoding="utf-8")
    j = json.loads((ch / "room2" / "cat.json").read_text(encoding="utf-8"))
    assert j["size"] == [720, 1280] and set(j["stones"]) >= {"yes", "no", "eyes"}
    mod = (ch / "cat2.js").read_text(encoding="utf-8")
    keys = set(re.findall(r'"(ct_[A-Za-z]+)"', mod)) | {f"ct_{a}{i}" for a in ("yes", "no") for i in range(4)} \
        | {"st_cat", "sub_cat", "motto_cat", "tour_cat", "ct_s_ask", "ct_s_answer"}
    st = (ch / "stations.js").read_text(encoding="utf-8")
    block = st[st.index("const TX4"):]
    for lang in ("ka", "en", "ru"):
        part = block[block.index(f"  {lang}: {{"):]
        part = part[:part.index("\n  },")]
        missing = [k for k in keys if f"{k}:" not in part]
        assert not missing, (lang, missing)
    media = (ch / "media.js").read_text(encoding="utf-8")
    m = re.search(r'"cat":\{[^}]*"clips":\["(/static/next/media/cat-loop(?:-a)?\.[0-9a-f]{10}\.mp4)"\]', media)
    assert m and (root / m.group(1).lstrip("/")).is_file()
