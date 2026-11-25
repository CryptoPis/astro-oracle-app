"""Phase 7: deleting a person's data (/delete_me), what stays (anonymised ledger), the policy and terms links, and the
promises the privacy draft makes about photos."""
import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import select, text

from tests.test_api import _png, auth, client, offline_geocoding  # noqa: F401  (fixtures)
from tests.test_economy import balance, ledger, person, sql, _keep_client  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent


def run(coro):
    return asyncio.run(coro)


def rows(q, **kw):
    return sql(q, **kw)


def erase(uid):
    from app.db import SessionLocal
    from app.services import erasure

    async def go():
        async with SessionLocal() as s:
            res = await erasure.delete_personal_data(s, uid)
            await s.commit()
            return res
    return run(go())


def test_everything_personal_goes_and_the_books_stay(client):
    inviter = person(0)
    uid = person(500, start_param=f"ref_{inviter}")
    client.patch("/api/user/profile", headers=auth(uid), json={"lang": "en", "birth_date": "1990-08-15", "birth_city": "Tbilisi"})
    assert client.post("/api/dreams/analyze", headers=auth(uid), json={"text": "I walked through a silver forest at night"}).status_code == 200
    assert client.post("/api/tarot/draw", headers=auth(uid), json={"spread": "single", "question": "Where is my life going?"}).status_code == 200
    assert client.get("/api/moon/ritual", headers=auth(uid)).status_code == 200            # the invite pays both
    other = person(300)
    before = rows("SELECT amount, reason FROM coin_transactions WHERE user_id=:u ORDER BY id", u=uid)
    assert len(before) >= 4 and rows("SELECT count(*) FROM readings WHERE user_id=:u", u=uid)[0][0] >= 1

    res = erase(uid)
    assert res["removed"]["readings"] >= 1 and res["removed"]["dream_journal"] == 1 and res["kept_anonymised"]["coin_transactions"] == len(before)

    # the person is gone from every personal table
    assert rows("SELECT count(*) FROM users WHERE telegram_id=:u", u=uid)[0][0] == 0
    for table in ("readings", "dream_journal", "action_counters", "coin_transactions", "referrals"):
        col = "invitee_id" if table == "referrals" else "user_id"
        assert rows(f"SELECT count(*) FROM {table} WHERE {col}=:u", u=uid)[0][0] == 0, table
    assert not rows("SELECT 1 FROM readings WHERE question LIKE '%life going%'")        # the typed question went with the reading
    # the ledger survives under a one-off pseudonym that is not the person
    pseudo = rows("SELECT DISTINCT user_id FROM coin_transactions WHERE user_id<0")
    assert len(pseudo) == 1 and pseudo[0][0] != -uid
    kept = rows("SELECT amount, reason FROM coin_transactions WHERE user_id=:p ORDER BY id", p=pseudo[0][0])
    assert kept == before
    ghost = rows("SELECT username, first_name, photo_url, birth_date, birth_city, lang FROM users WHERE telegram_id=:p", p=pseudo[0][0])[0]
    assert ghost[:5] == (None, None, None, None, None)
    # the invite row is kept without the person; the inviter and a stranger are untouched
    assert rows("SELECT count(*) FROM referrals WHERE inviter_id=:i", i=inviter)[0][0] == 1
    assert balance(inviter) == 50 and balance(other) == 300
    assert client.get("/api/user/profile", headers=auth(other)).status_code == 200


def test_deleting_twice_or_a_stranger_is_harmless(client):
    uid = person(10)
    assert erase(uid) is not None and erase(uid) is None and erase(999_999_001) is None


def test_coming_back_after_deleting_is_a_new_guest_without_a_second_welcome_gift(client):
    uid = person(40)
    assert ledger(uid, "welcome") == [(100, "welcome")]
    erase(uid)
    r = client.post("/api/auth/verify", headers=auth(uid)).json()
    assert r["is_new"] and r["user"]["coins"] == 0 and r["user"]["birth_date"] is None and r["user"]["needs_onboarding"]
    assert ledger(uid, "welcome") == []
    assert rows("SELECT count(*) FROM deleted_accounts")[0][0] >= 1
        # no Telegram id in the tombstone table
    assert str(uid) not in "".join(str(r) for r in rows("SELECT id_hash FROM deleted_accounts"))
    assert client.post("/api/user/daily-reward", headers=auth(uid)).status_code == 200      # the chest still works


# ───────── the bot commands ─────────
class Msg:
    def __init__(self, uid, chat="private", lang="en"):
        self.from_user = SimpleNamespace(id=uid, language_code=lang)
        self.chat = SimpleNamespace(type=chat)
        self.sent = []

    async def answer(self, text, reply_markup=None, **kw):
        self.sent.append((text, reply_markup))

    async def edit_text(self, text, **kw):
        self.sent.append((text, None))


class Query:
    def __init__(self, uid, data, lang="en"):
        self.from_user = SimpleNamespace(id=uid, language_code=lang)
        self.data, self.message, self.answered = data, Msg(uid), False

    async def answer(self, *a, **k):
        self.answered = True


def test_delete_me_asks_first_and_cancel_deletes_nothing(client):
    from app.bot import handlers
    uid = person(25)
    client.patch("/api/user/profile", headers=auth(uid), json={"lang": "en"})
    m = Msg(uid)
    run(handlers.cmd_delete_me(m))
    text_, kb = m.sent[0]
    assert "permanently deletes" in text_ and [b.callback_data for b in kb.inline_keyboard[0]] == ["del:yes", "del:no"]
    assert rows("SELECT count(*) FROM users WHERE telegram_id=:u", u=uid)[0][0] == 1       # asking deletes nothing
    q = Query(uid, "del:no")
    run(handlers.on_delete_choice(q))
    assert "Nothing was deleted" in q.message.sent[0][0] and rows("SELECT count(*) FROM users WHERE telegram_id=:u", u=uid)[0][0] == 1
    g = Msg(uid, chat="group")
    run(handlers.cmd_delete_me(g))
    assert g.sent == []                                                                    # never in a group


def test_delete_me_confirmed_deletes_and_speaks_the_persons_language(client):
    from app.bot import handlers
    uid = person(25)
    client.patch("/api/user/profile", headers=auth(uid), json={"lang": "ru"})
    m = Msg(uid, lang="en")
    run(handlers.cmd_delete_me(m))
    assert "навсегда удалит" in m.sent[0][0]                                               # the account's language, not Telegram's
    q = Query(uid, "del:yes")
    run(handlers.on_delete_choice(q))
    assert "Готово" in q.message.sent[0][0] and q.answered
    assert rows("SELECT count(*) FROM users WHERE telegram_id=:u", u=uid)[0][0] == 0
    q2 = Query(uid, "del:yes", lang="ru")      # gone from the database: Telegram's language is all that is left
    run(handlers.on_delete_choice(q2))
    assert q2.message.sent[0][0] == "Удалять нечего."


def test_privacy_and_terms_commands_and_app_links(client, monkeypatch):
    from app.bot import handlers
    from app.config import get_settings
    uid = person(5)
    client.patch("/api/user/profile", headers=auth(uid), json={"lang": "en"})
    for cmd, which in ((handlers.cmd_privacy, "privacy"), (handlers.cmd_terms, "terms")):
        m = Msg(uid)
        run(cmd(m))
        assert m.sent[0][1].inline_keyboard[0][0].url == f"https://astro.test/{which}"    # unset: our own pages (app/api/legal.py)
    assert client.post("/api/auth/verify", headers=auth(uid)).json()["links"] == {
        "privacy": "https://astro.test/privacy", "terms": "https://astro.test/terms"}
    s = get_settings()
    monkeypatch.setattr(s, "privacy_url", "")
    m = Msg(uid)
    run(handlers.cmd_privacy(m))
    assert "being prepared" in m.sent[0][0] and m.sent[0][1] is None                      # no link at all: an honest placeholder
    monkeypatch.setattr(s, "privacy_url", "https://example.org/privacy")
    monkeypatch.setattr(s, "terms_url", "http://insecure.example/terms")
    m = Msg(uid)
    run(handlers.cmd_privacy(m))
    assert m.sent[0][1].inline_keyboard[0][0].url == "https://example.org/privacy"
    m = Msg(uid)
    run(handlers.cmd_terms(m))
    assert "being prepared" in m.sent[0][0]                                                # an http:// link is never offered
    assert client.post("/api/auth/verify", headers=auth(uid)).json()["links"] == {"privacy": "https://example.org/privacy"}


# ───────── what the privacy draft promises ─────────
def test_photos_are_not_stored(client):
    uid = person(200)
    r = client.post("/api/vision/coffee", headers=auth(uid), files={"file": ("cup.png", _png(), "image/png")})
    assert r.status_code == 200
    payload = rows("SELECT payload FROM readings WHERE user_id=:u AND kind='coffee'", u=uid)[0][0]
    assert "base64" not in str(payload) and "image" not in str(payload).lower().replace("image_ok", "")
    src = (ROOT / "app" / "api" / "practices2.py").read_text(encoding="utf-8")
    assert "the photo itself is not stored" in src and "write_bytes" not in src and "open(" not in src.replace("Image.open(", "")


def test_the_drafts_exist_say_draft_and_cover_the_required_points():
    privacy = (ROOT / "docs" / "legal" / "PRIVACY_POLICY.md").read_text(encoding="utf-8")
    terms = (ROOT / "docs" / "legal" / "TERMS.md").read_text(encoding="utf-8")
    for doc in (privacy, terms):
        assert doc.lstrip().lower().startswith(("# draft", "> **draft", "**draft")) or "DRAFT" in doc[:300]
    for word in ("Telegram", "Groq", "Neon", "Render", "Open-Meteo", "birth", "photo", "Stars", "/delete_me", "retention", "[contact"):
        assert word.lower() in privacy.lower(), word
    for word in ("entertainment", "no cash value", "withdraw", "transfer", "refund", "medical", "[contact"):
        assert word.lower() in terms.lower(), word


def test_config_defaults_the_legal_links_to_our_own_pages():
    from app.config import Settings
    c = Settings(public_base_url="https://x.example/", privacy_url="", terms_url="", _env_file=None)
    assert (c.privacy_url, c.terms_url) == ("https://x.example/privacy", "https://x.example/terms")
    c = Settings(public_base_url="https://x.example", privacy_url="https://law.example/p", terms_url=" ", _env_file=None)
    assert (c.privacy_url, c.terms_url) == ("https://law.example/p", "https://x.example/terms")


def test_legal_pages_in_three_languages_say_what_the_code_does(client, monkeypatch):
    from app.config import get_settings
    for which in ("privacy", "terms"):
        for lang in ("ka", "en", "ru"):
            r = client.get(f"/{which}?lang={lang}")
            assert r.status_code == 200 and r.headers["content-type"].startswith("text/html"), (which, lang)
            body = r.text
            assert f'<html lang="{lang}">' in body and "v1" in body and "/delete_me" in body and "16" in body
            assert "[" not in body.split("</style>")[1]                          # no draft placeholders on a public page
            if which == "privacy":
                assert "Groq" in body and ("USA" in body or "აშშ" in body or "США" in body)
            else:
                assert "Stars" in body and "/paysupport" in body
    assert 'lang="ru"' in client.get("/privacy", headers={"Accept-Language": "ru-RU,ru;q=0.9"}).text
    assert 'lang="en"' in client.get("/terms?lang=xx", headers={"Accept-Language": "de"}).text
    monkeypatch.setattr(get_settings(), "support_contact", "<b>@help</b>")
    body = client.get("/privacy?lang=en").text
    assert "&lt;b&gt;@help&lt;/b&gt;" in body and "<b>@help</b>" not in body           # the contact is escaped


def test_the_photo_consent_line_names_groq_in_every_language():
    app_html = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    for key in ("photoPrivacy:", "photoPrivacyLive:"):
        lines = [x for x in app_html.split(key)[1:]]
        assert len(lines) == 3 and all("Groq" in x.split('"')[1] for x in lines), key
    assert 'T("privacyLink")' in (ROOT / "static" / "chamber" / "station2.js").read_text(encoding="utf-8")
