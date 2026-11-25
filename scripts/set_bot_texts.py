"""The bot's own texts in every language: description, short description and the command menu (BotFather-level settings).

    python -m scripts.set_bot_texts              # DRY RUN: prints what would be sent, calls nothing
    python -m scripts.set_bot_texts --apply      # sends them; needs the bot token in the environment variable BOT_TOKEN

Use it with the SEPARATE TEST BOT first (docs/TELEGRAM_TEST.md): set BOT_TOKEN in your shell for that one command only,
never in a file. The token is read from the environment and never printed. English is the default (language_code "");
the other languages are shown to people whose Telegram is set to them.
"""
import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# language code ("" = the default shown to everyone else) -> texts. Limits: description 512, short 120, command text 256.
TEXTS = {
    "": {
        "description": "Astro Room: Medea's candle-lit room of readings. Tarot, a horoscope from your real birth chart, dreams, "
                       "numerology, aura and coffee readings. For entertainment and self-reflection.",
        "short": "Medea's room of tarot, horoscopes and dreams.",
        "commands": {"start": "Open Astro Room", "privacy": "Privacy policy", "terms": "Terms of use", "paysupport": "Help with a purchase", "delete_me": "Delete my data"},
    },
    "ka": {
        "description": "Astro Room: მედეას ოთახი სანთლების შუქზე. ტარო, ჰოროსკოპი შენი ნამდვილი დაბადების რუკით, სიზმრები, "
                       "ნუმეროლოგია, აურისა და ყავის მკითხაობა. გასართობად და თვითრეფლექსიისთვის.",
        "short": "მედეას ოთახი: ტარო, ჰოროსკოპი და სიზმრები.",
        "commands": {"start": "Astro Room-ის გახსნა", "privacy": "კონფიდენციალურობა", "terms": "გამოყენების პირობები", "paysupport": "დახმარება შეძენასთან დაკავშირებით",
                     "delete_me": "ჩემი მონაცემების წაშლა"},
    },
    "ru": {
        "description": "Astro Room: комната Медеи при свечах. Таро, гороскоп по твоей настоящей карте рождения, сны, нумерология, "
                       "аура и гадание на кофе. Для развлечения и самопознания.",
        "short": "Комната Медеи: таро, гороскопы и сны.",
        "commands": {"start": "Открыть Astro Room", "privacy": "Конфиденциальность", "terms": "Условия использования", "paysupport": "Помощь с покупкой",
                     "delete_me": "Удалить мои данные"},
    },
}

from app.locales import section  # noqa: E402  (the later languages: app/locales/<code>.json, "bot_texts")

for _code, _texts in section("bot_texts").items():
    TEXTS.setdefault(_code, _texts)


def plan() -> list[tuple[str, str, object]]:
    """[(call, language_code, payload)] in the order they are sent."""
    out = []
    for code, t in TEXTS.items():
        out += [("setMyDescription", code, t["description"]), ("setMyShortDescription", code, t["short"]),
                ("setMyCommands", code, t["commands"])]
    return out


def problems() -> list[str]:
    from app.i18n import LANGUAGES
    bad = [f"no texts for registered language {c}" for c in LANGUAGES if c != "en" and c not in TEXTS]
    for code, t in TEXTS.items():
        if len(t["description"]) > 512 or len(t["short"]) > 120:
            bad.append(f"{code or 'default'}: description or short description too long")
        for cmd, text in t["commands"].items():
            if not (1 <= len(cmd) <= 32 and cmd == cmd.lower()) or not (3 <= len(text) <= 256):
                bad.append(f"{code or 'default'}: bad command /{cmd}")
    return bad


async def apply(token: str) -> None:
    from aiogram import Bot
    from aiogram.types import BotCommand
    async with Bot(token=token) as bot:
        for call, code, payload in plan():
            lang = code or None
            if call == "setMyDescription":
                await bot.set_my_description(payload, language_code=lang)
            elif call == "setMyShortDescription":
                await bot.set_my_short_description(payload, language_code=lang)
            else:
                await bot.set_my_commands([BotCommand(command=k, description=v) for k, v in payload.items()], language_code=lang)
            print(f"sent {call} [{code or 'default'}]")


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if bad := problems():
        print("\n".join(bad))
        return 1
    if "--apply" not in argv:
        print("DRY RUN (nothing is sent). Add --apply with BOT_TOKEN in the environment to send.")
        for call, code, payload in plan():
            print(f"{call} [{code or 'default'}]: {payload if not isinstance(payload, dict) else ', '.join('/' + k for k in payload)}")
        return 0
    token = os.environ.get("BOT_TOKEN", "")
    if not token:
        print("BOT_TOKEN is not set in the environment.")
        return 1
    asyncio.run(apply(token))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
