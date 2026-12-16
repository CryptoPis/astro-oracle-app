"""Two candles (app/api/candles.py, docs/TWO_CANDLES_PLAN.md): every rule of the pair link, the free result, the deep
reading paid once for both, the push to both, privacy and deletion."""
import asyncio
import json

import pytest

from tests.test_access_control import NoGuard, burst, gather, slow_ai  # noqa: F401  (fixture)
from tests.test_api import auth, client, fund, offline_geocoding  # noqa: F401  (fixtures + helpers)
from tests.test_economy import _keep_client, balance, ledger, person, sql  # noqa: F401


def born(uid: int, day: str) -> None:
    from tests.test_economy import client_ref
    assert client_ref[0].patch("/api/user/profile", headers=auth(uid), json={"birth_date": day}).status_code == 200


def light(client, uid: int) -> dict:
    r = client.post("/api/candles", headers=auth(uid))
    assert r.status_code == 200, r.text
    return r.json()


def pair(client, coins_a: int = 0, coins_b: int = 0) -> tuple[int, int, str]:
    a, b = person(coins_a), person(coins_b)
    born(b, "1992-03-25")   # Aries (a is Leo, 1990-08-15)
    tok = light(client, a)["token"]
    r = client.post(f"/api/candles/{tok}/join", headers=auth(b))
    assert r.status_code == 200, r.text
    return a, b, tok


def expire(token: str) -> None:
    sql("UPDATE candle_pairs SET expires_at = '2000-01-01 00:00:00' WHERE token = :t", t=token)


# ───────────────────────── the link ─────────────────────────

def test_link_format_and_no_clash_with_ref():
    from app.api.candles import parse_candle
    from app.services.users import parse_ref
    tok = "A" * 21 + "_"
    assert parse_candle(f"c_{tok}") == tok
    assert parse_candle("ref_123") is None and parse_candle("c_short") is None and parse_candle(f"c_{tok}x") is None
    assert parse_candle("c_" + "Ä" * 22) is None and parse_candle(None) is None
    assert parse_ref(f"c_{tok}") is None and parse_ref("ref_77") == 77


def test_create_needs_a_birth_date_and_gives_a_startapp_link(client):
    nobody = person(0, birth=False)
    assert client.post("/api/candles", headers=auth(nobody)).json()["detail"]["code"] == "needs_birth_date"
    uid = person(0)
    r = light(client, uid)
    assert len(r["token"]) == 22 and r["link"] == f"https://t.me/astrogm2026bot/app?startapp=c_{r['token']}"
    mine = client.get("/api/candles", headers=auth(uid)).json()["pairs"]
    assert mine[0]["status"] == "open" and mine[0]["role"] == "inviter" and mine[0]["link"] == r["link"]


def test_at_most_three_open_candles(client):
    uid = person(0)
    toks = [light(client, uid)["token"] for _ in range(3)]
    r = client.post("/api/candles", headers=auth(uid))
    assert r.status_code == 429 and r.json()["detail"]["code"] == "candles_open_limit"
    assert client.delete(f"/api/candles/{toks[0]}", headers=auth(uid)).status_code == 200   # a cancelled one frees a slot
    light(client, uid)
    expire(toks[1])                                                                         # so does an expired one
    light(client, uid)


def test_parallel_creates_never_pass_three_open(client):
    uid = person(0)
    out = burst(12, "POST", "/api/candles", auth(uid))
    assert sorted(r.status_code for r in out).count(200) == 3, [r.status_code for r in out]
    assert sql("SELECT count(*) FROM candle_pairs WHERE inviter_id=:u AND status='open'", u=uid)[0][0] == 3


def test_daily_cap_on_new_candles(client):
    uid = person(0)
    for _ in range(10):
        assert client.delete(f"/api/candles/{light(client, uid)['token']}", headers=auth(uid)).status_code == 200
    r = client.post("/api/candles", headers=auth(uid))
    assert r.status_code == 429 and r.json()["detail"]["code"] == "daily_quota"


def test_only_the_inviter_cancels_and_only_an_open_one(client):
    a, b = person(0), person(0)
    tok = light(client, a)["token"]
    assert client.delete(f"/api/candles/{tok}", headers=auth(b)).status_code == 404
    assert client.delete(f"/api/candles/{tok}", headers=auth(a)).status_code == 200
    assert client.delete(f"/api/candles/{tok}", headers=auth(a)).status_code == 410
    assert client.post(f"/api/candles/{tok}/join", headers=auth(b)).status_code == 410


# ───────────────────────── joining ─────────────────────────

def test_peek_shows_only_the_first_name(client):
    a, b = person(0), person(0)
    tok = light(client, a)["token"]
    r = client.get(f"/api/candles/{tok}", headers=auth(b))
    assert r.status_code == 200 and r.json() == {"status": "open", "mine": False, "inviter": {"first_name": f"U{a}"},
                                                 "expires_at": r.json()["expires_at"]}
    assert client.get("/api/candles/" + "x" * 22, headers=auth(b)).status_code == 404
    assert client.get("/api/candles/../user", headers=auth(b)).status_code == 404
    expire(tok)
    assert client.get(f"/api/candles/{tok}", headers=auth(b)).status_code == 404   # expired: same as unknown
    assert client.get(f"/api/candles/{tok}", headers=auth(a)).json()["status"] == "expired"


def test_join_gives_both_the_free_result(client):
    a, b, tok = pair(client)
    rb = client.get(f"/api/candles/{tok}", headers=auth(b)).json()
    ra = client.get(f"/api/candles/{tok}", headers=auth(a)).json()
    assert ra["status"] == rb["status"] == "joined" and ra["percent"] == rb["percent"] and 35 <= ra["percent"] <= 97
    assert ra["you"]["id"] == "Leo" and ra["partner"]["id"] == "Aries" and rb["you"]["id"] == "Aries" and rb["partner"]["id"] == "Leo"
    assert ra["reading"]["title"] and ra["reading"]["summary"] and ra["other"] == {"first_name": f"U{b}"}
    assert rb["role"] == "invitee" and rb["link"] is None and ra["link"] is None


def test_the_same_friend_tapping_again_gets_the_same_result(client):
    a, b, tok = pair(client)
    r = client.post(f"/api/candles/{tok}/join", headers=auth(b))
    assert r.status_code == 200 and r.json()["joined_now"] is False


def test_no_pair_with_oneself(client):
    a = person(0)
    tok = light(client, a)["token"]
    r = client.post(f"/api/candles/{tok}/join", headers=auth(a))
    assert r.status_code == 409 and r.json()["detail"]["code"] == "candle_own"


def test_join_needs_a_birth_date(client):
    a, b = person(0), person(0, birth=False)
    tok = light(client, a)["token"]
    r = client.post(f"/api/candles/{tok}/join", headers=auth(b))
    assert r.status_code == 409 and r.json()["detail"]["code"] == "needs_birth_date"
    born(b, "1995-01-10")
    assert client.post(f"/api/candles/{tok}/join", headers=auth(b)).status_code == 200


def test_a_second_friend_cannot_join(client):
    a, b, tok = pair(client)
    c = person(0)
    r = client.post(f"/api/candles/{tok}/join", headers=auth(c))
    assert r.status_code == 410 and r.json()["detail"]["code"] == "candle_gone"
    assert client.get(f"/api/candles/{tok}", headers=auth(c)).status_code == 404   # a stranger learns nothing


def test_an_expired_candle_cannot_be_lit(client):
    a, b = person(0), person(0)
    tok = light(client, a)["token"]
    expire(tok)
    assert client.post(f"/api/candles/{tok}/join", headers=auth(b)).status_code == 410


def test_parallel_joins_one_friend_only(client, slow_ai):
    a = person(0)
    tok = light(client, a)["token"]
    friends = [person(0) for _ in range(15)]
    out = gather([("POST", f"/api/candles/{tok}/join", {"headers": auth(f)}) for f in friends])
    codes = [r.status_code for r in out]
    assert codes.count(200) == 1 and set(codes) <= {200, 410}, codes
    winner = friends[codes.index(200)]
    assert sql("SELECT invitee_id, status FROM candle_pairs WHERE token=:t", t=tok) == [(winner, "joined")]
    # the losers got their daily join slot back
    loser = friends[codes.index(410)]
    assert sql("SELECT count FROM action_counters WHERE user_id=:u AND action='candle:join'", u=loser) in ([], [(0,)])


def test_daily_cap_on_joins(client):
    b = person(0)
    for _ in range(10):
        tok = light(client, person(0))["token"]
        assert client.post(f"/api/candles/{tok}/join", headers=auth(b)).status_code == 200
    tok = light(client, person(0))["token"]
    r = client.post(f"/api/candles/{tok}/join", headers=auth(b))
    assert r.status_code == 429 and r.json()["detail"]["code"] == "daily_quota"


# ───────────────────────── the deep reading: one pays, both see ─────────────────────────

def test_one_pays_and_both_see_the_deep_reading(client):
    a, b, tok = pair(client, coins_a=100, coins_b=100)
    ra = client.post(f"/api/candles/{tok}/deep", headers=auth(a))
    assert ra.status_code == 200 and ra.json()["charge"]["charged"] == 40 and ra.json()["paid_by_me"]
    assert ra.json()["reading"]["for_you"] and ra.json()["reading"]["for_partner"] and len(ra.json()["reading"]["areas"]) == 4
    rb = client.post(f"/api/candles/{tok}/deep", headers=auth(b))
    assert rb.status_code == 200 and rb.json()["charge"] is None and not rb.json()["paid_by_me"]
    assert rb.json()["reading"]["title"] == ra.json()["reading"]["title"]
    assert balance(a) == 60 and balance(b) == 100
    assert ledger(a, "spend_%") == [(-40, "spend_compat_pair")] and ledger(b, "spend_%") == []
    again = client.post(f"/api/candles/{tok}/deep", headers=auth(a))
    assert again.json()["charge"] is None and balance(a) == 60
    listing = client.get("/api/candles", headers=auth(b)).json()["pairs"][0]
    assert listing["deep_owned"] and not listing["deep_by_me"]


def test_deep_reading_without_coins_is_402_and_frees_the_claim(client):
    a, b, tok = pair(client, coins_a=10, coins_b=100)
    r = client.post(f"/api/candles/{tok}/deep", headers=auth(a))
    assert r.status_code == 402 and r.json()["detail"]["item"] == "compat_pair" and r.json()["detail"]["price"] == 40
    assert balance(a) == 10
    assert client.post(f"/api/candles/{tok}/deep", headers=auth(b)).json()["charge"]["charged"] == 40   # b may pay now


def test_parallel_deep_from_both_is_paid_once(client, slow_ai, monkeypatch):
    from app.services import economy
    monkeypatch.setattr(economy, "_inflight", NoGuard())
    a, b, tok = pair(client, coins_a=200, coins_b=200)
    out = gather([("POST", f"/api/candles/{tok}/deep", {"headers": auth(u)}) for u in (a, b) * 8])
    codes = [r.status_code for r in out]
    assert set(codes) <= {200, 409} and 200 in codes, codes
    spent = ledger(a, "spend_%") + ledger(b, "spend_%")
    assert spent == [(-40, "spend_compat_pair")], spent
    assert balance(a) + balance(b) == 360
    paid = [r for r in out if r.status_code == 200 and r.json()["charge"]]
    assert len(paid) == 1
    for u in (a, b):   # afterwards both open it free
        r = client.post(f"/api/candles/{tok}/deep", headers=auth(u))
        assert r.status_code == 200 and r.json()["charge"] is None


def test_a_failed_deep_reading_gives_coins_and_claim_back(client, monkeypatch):
    from app.ai import provider
    a, b, tok = pair(client, coins_a=100)
    sql("DELETE FROM ai_cache WHERE kind = 'compat_pair'")   # not answered from the cache: the AI is asked

    class Boom:
        async def complete_json(self, *a, **k):
            raise provider.AIError("down")
    real = provider.get_ai()
    monkeypatch.setattr(provider, "_provider", Boom())
    assert client.post(f"/api/candles/{tok}/deep", headers=auth(a)).status_code == 503
    assert balance(a) == 100 and sql("SELECT deep_state FROM candle_pairs WHERE token=:t", t=tok) == [(None,)]
    monkeypatch.setattr(provider, "_provider", real)
    assert client.post(f"/api/candles/{tok}/deep", headers=auth(a)).json()["charge"]["charged"] == 40


def test_deep_reading_only_for_the_two_and_only_when_lit(client):
    a, b = person(100), person(0)
    tok = light(client, a)["token"]
    r = client.post(f"/api/candles/{tok}/deep", headers=auth(a))
    assert r.status_code == 409 and r.json()["detail"]["code"] == "candle_not_lit"
    a, b, tok = pair(client, coins_a=100)
    assert client.post(f"/api/candles/{tok}/deep", headers=auth(person(100))).status_code == 404


# ───────────────────────── privacy ─────────────────────────

def test_the_other_side_never_gets_a_birth_date_or_an_id(client):
    a, b, tok = pair(client, coins_a=100)
    sql("UPDATE users SET username='secret_handle_a', first_name='Nino' WHERE telegram_id=:u", u=a)
    sql("UPDATE users SET first_name='Giorgi' WHERE telegram_id=:u", u=b)   # test names are "U<id>"
    seen = [client.get(f"/api/candles/{tok}", headers=auth(b)).json(), client.get("/api/candles", headers=auth(b)).json(),
            client.post(f"/api/candles/{tok}/deep", headers=auth(a)).json(),
            client.post(f"/api/candles/{tok}/deep", headers=auth(b)).json()]
    blob = json.dumps(seen)
    for leak in ("1990", "08-15", "secret_handle_a", str(a), "life_path", "birth", "username", "photo"):
        assert leak not in blob, leak
    seen_a = json.dumps(client.get(f"/api/candles/{tok}", headers=auth(a)).json())
    for leak in ("1992", "03-25", str(b), "birth"):
        assert leak not in seen_a, leak


# ───────────────────────── the invite and the push ─────────────────────────

def test_a_new_friend_by_candle_link_is_an_invite_paid_by_the_free_result(client):
    a = person(0)
    tok = light(client, a)["token"]
    from tests.test_economy import _next
    _next[0] += 1
    f = _next[0]
    r = client.post("/api/auth/verify", headers=auth(f, start_param=f"c_{tok}")).json()
    assert r["is_new"] and r["referral_applied"]
    born(f, "1992-03-25")
    assert client.post(f"/api/candles/{tok}/join", headers=auth(f)).status_code == 200
    assert ledger(a, "referral%") == [(50, "referral_inviter")] and ledger(f, "referral%") == [(50, "referral_new")]


def test_both_get_a_push_with_a_link_back(client, monkeypatch):
    from app.main import app
    sent = []

    class Bot:
        async def send_message(self, chat_id, text, **kw):
            sent.append((chat_id, text, kw["reply_markup"].inline_keyboard[0][0].url))
    monkeypatch.setattr(app.state, "bot", Bot(), raising=False)
    a, b, tok = pair(client)
    assert sorted(c for c, _, _ in sent) == sorted([a, b])
    assert all(url.endswith(f"startapp=c_{tok}") for _, _, url in sent)
    text_a = next(t for c, t, _ in sent if c == a)
    assert f"U{b}" in text_a and "%" in text_a and "1992" not in text_a


def test_a_blocked_chat_is_skipped_and_marked(client, monkeypatch):
    from aiogram.exceptions import TelegramForbiddenError
    from aiogram.methods import SendMessage

    from app.main import app
    sent = []

    class Bot:
        async def send_message(self, chat_id, text, **kw):
            if chat_id == blocked[0]:
                raise TelegramForbiddenError(method=SendMessage(chat_id=chat_id, text=text), message="bot was blocked")
            sent.append(chat_id)
    blocked = [None]
    monkeypatch.setattr(app.state, "bot", Bot(), raising=False)
    a, b = person(0), person(0)
    blocked[0] = a
    tok = light(client, a)["token"]
    assert client.post(f"/api/candles/{tok}/join", headers=auth(b)).status_code == 200
    assert sent == [b] and sql("SELECT push_blocked FROM users WHERE telegram_id=:u", u=a)[0][0] in (1, True)


# ───────────────────────── deletion ─────────────────────────

def test_deleting_either_person_deletes_their_pairs(client):
    from app.db import SessionLocal
    from app.services import erasure
    a, b, tok = pair(client)
    open_tok = light(client, a)["token"]

    async def delete(uid):
        async with SessionLocal() as s:
            res = await erasure.delete_personal_data(s, uid)
            await s.commit()
            return res
    res = asyncio.run(delete(b))
    assert res["removed"]["candle_pairs"] == 1
    assert sql("SELECT token FROM candle_pairs WHERE inviter_id=:a", a=a) == [(open_tok,)]
    asyncio.run(delete(a))
    assert sql("SELECT count(*) FROM candle_pairs WHERE token IN (:t1, :t2)", t1=tok, t2=open_tok) == [(0,)]


# ───────────────────────── the /next station is wired ─────────────────────────

def test_next_station_is_wired():
    """/next: the shelf's hotspot (no overlap), the scene module, the texts every c2_ key the module uses in ka/en/ru, the
    still poster in media.js (no clip yet; next_media.json keeps the four clips as TODO), the demo's price."""
    import re
    import subprocess
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    ch = root / "static" / "next" / "chamber"
    room = json.loads((ch / "room2" / "room3.json").read_text(encoding="utf-8"))
    hot = {h["id"]: h for h in room["hotspots"]}
    c = hot["candles"]
    assert c["station"] == "candles" and c["w"] * 390 >= 40   # a finger's width on a 390 px phone
    for h in hot.values():
        if h["id"] != "candles":
            apart = c["x"] + c["w"] <= h["x"] or h["x"] + h["w"] <= c["x"] or c["y"] + c["h"] <= h["y"] or h["y"] + h["h"] <= c["y"]
            assert apart, h["id"]
    main = (ch / "main.js").read_text(encoding="utf-8")
    assert 'candles: "candles2"' in main and 'document.addEventListener("astro:candle"' in main
    assert '"chart", "candles"' in (ch / "room2.js").read_text(encoding="utf-8")
    mod = (ch / "candles2.js").read_text(encoding="utf-8")
    keys = set(re.findall(r'"(c2_[A-Za-z]+)"', mod)) | {k + "Line" for k in ("c2_gone", "c2_own")} \
        | {f"c2_area_{a}" for a in ("love", "talk", "conflict", "growth")} | {f"c2_s_{s}" for s in ("light", "send", "both")}
    out = subprocess.run(["node", "-e", "import('file:///' + process.argv[1]).then(m => console.log(JSON.stringify(m.TEXTS)))",
                          str(ch / "stations.js").replace("\\", "/")], capture_output=True, encoding="utf-8", check=True).stdout
    tx = json.loads(out)
    for lang in ("ka", "en", "ru"):
        missing = {k for k in keys | {"st_candles", "sub_candles", "tour_candles"} if k not in tx[lang]}
        assert not missing, (lang, missing)
    media = (ch / "media.js").read_text(encoding="utf-8")
    m = json.loads(media[media.index("{"):media.rindex("}") + 1])["stations"]["candles"]
    assert m["clips"] and all((root / c.lstrip("/")).is_file() for c in m["clips"]) and (root / m["poster"].lstrip("/")).is_file()   # the filmed loop (2026-12-16)
    todo = json.loads((root / "scripts" / "next_media.json").read_text(encoding="utf-8"))["stations_add"]["candles"]["todo"]
    assert {"plate", "light1", "lit1", "light2", "both"} <= set(todo)
    page = (root / "frontend" / "app-next.html").read_text(encoding="utf-8")
    assert "compat_pair: 40" in page and "function candleFromLink()" in page and "afterProfileChange(); sendCandle(); }" in page
    assert (root / "static" / "next" / "index.html").read_text(encoding="utf-8").count("function candleFromLink()") == 1   # built
