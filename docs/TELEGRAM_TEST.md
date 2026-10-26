# Testing inside real Telegram (with a SEPARATE test bot)

Why a test bot: the production bot's token must never run on your PC (a local run would take the live webhook away).
A second bot costs nothing and has its own token, its own users and its own database file.

## 1. Make the test bot (5 minutes, once)
1. In Telegram open **@BotFather** -> `/newbot` -> a name ("Astro Room Test") and a username ending in `bot` (for example `astro_room_test_bot`). BotFather replies with a token.
2. Keep the token **only in your PowerShell window** (never in a file, never in chat):
   `$env:BOT_TOKEN = "<the test bot token>"`
3. BotFather -> `/newapp` -> pick the test bot -> title, description, a 640x360 picture, then it asks for the **Web App URL**: give it the tunnel address from step 2 below (you can change it later with `/myapps`). **Short name: `app`.**

## 2. Start the tunnel, then the server (same PowerShell window)
```powershell
cd D:\AST\astro-oracle-app
.\.venv\Scripts\python.exe -m scripts.build_frontend
cloudflared tunnel --url http://127.0.0.1:8000        # leave it running; copy the https://....trycloudflare.com address
```
In a **second** window (the token variable must be set there too: `$env:BOT_TOKEN = "<test token>"`):
```powershell
cd D:\AST\astro-oracle-app
$env:BOT_USERNAME        = "astro_room_test_bot"        # the test bot's username, without @
$env:MINI_APP_SHORT_NAME = "app"
$env:PUBLIC_BASE_URL     = "https://<your-tunnel>.trycloudflare.com"
$env:WEBHOOK_SECRET      = "any-long-random-text"
$env:ADMIN_IDS           = "<your Telegram user id>"   # from @userinfobot
$env:DATABASE_URL        = "sqlite+aiosqlite:///./data/test_bot.db"
$env:BOT_ENABLED         = "true"                       # safe ONLY because BOT_TOKEN above is the test bot
$env:MORNING_PUSH_MODE   = "off"
$env:AI_PROVIDER         = "mock"                       # instant sample answers, no Groq calls ("groq" to test the real AI)
Invoke-RestMethod "https://api.telegram.org/bot$env:BOT_TOKEN/getMe" | % { $_.result.username }   # must print the TEST bot's username
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```
If `getMe` does not print the test bot's name, **stop**: you are about to use the wrong token. The tunnel address changes each time you restart cloudflared; then update `PUBLIC_BASE_URL` and the web app URL (`/myapps` in BotFather). Never use `http://` on your LAN: Telegram needs https.

Optional: `python -m scripts.set_bot_texts` shows (dry run) the description and command texts; add `--apply` to send them to the test bot.

## 3. What to check (on a real phone, Android and iPhone if you can)
Open the test bot -> `/start` -> the **Open Astro Room** button; also the menu button (next to the message box).

| # | Do this | Expected |
|---|---|---|
| 1 | First open on a fresh account | Language picker over the blurred room; Telegram's Back does nothing; closing asks "Close this window?" |
| 2 | Pick a language | Room appears, the raven's tour starts; the language stays on the next open |
| 3 | Touch each object | Telegram's back arrow appears in the header; it returns to the room; in the room there is no arrow |
| 4 | **BackButton inside a station** with a parchment open (the "not enough coins" sheet) | Back closes the sheet first, then the ritual, then the room |
| 5 | **Paid reading in progress**: the astrologer's second question of the day, or a dream (hold the seal), and immediately swipe down / tap X | Telegram asks before closing; after the answer arrives closing is silent again |
| 6 | **Camera**: Aura -> take a photo | Camera opens in the WebView; if you deny the permission the message offers the phone camera / gallery and both work |
| 7 | **Keyboard**: type a tarot question / a dream | The field is never hidden by the keyboard; the parchment lifts and drops back |
| 8 | **Share**: after a reading, share to story | Story editor opens with the card (Telegram 7.8+); on older versions the image downloads |
| 9 | **Referral deep link**: Profile -> invite -> copy the link (`https://t.me/<bot>/app?startapp=ref_<id>`); open it from a second account | The second account lands in the app (not on `/start`); after its first reading both accounts get +50 coins |
| 10 | Second account blocks the bot, then you send `/send test` from your admin account | Reply says 1 blocked; later pushes skip it; unblocking and pressing Start makes it reachable again |
| 11 | `/stats`, `/diag` from the admin account | Counts only; every check green |
| 12 | Open in Telegram Desktop and Telegram Web | The LITE room (still pictures) loads; no errors |

Stop the server with Ctrl+C when done; the test database is `data\test_bot.db` (safe to delete).
