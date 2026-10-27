> **DRAFT: not legal advice.** Written from what the code does on 2026-10-26. A lawyer must review it before it is published. Items in [square brackets] are decisions or facts only the owner can fill in.

# Astro Room: Privacy Policy

**Who we are.** Astro Room (the Telegram bot @astrogm2026bot and its Mini App) is run by [legal name or business name, country]. Contact for anything about your data: [contact email].

## 1. What we collect

| Data | Why | Notes |
|---|---|---|
| Telegram account data: user id, first name, username, profile-photo link, language, whether you have Telegram Premium | To know who you are, greet you, and speak your language | Sent to us by Telegram when you open the app |
| Birth date (required for a horoscope); birth time and birth city (optional) | To compute your sign, chart and readings | The city name is sent to a geocoding service to get coordinates and a time zone (see section 3). We store the coordinates and time zone |
| Your device's time zone | To start your "day" at your midnight | Sent by the app with each request |
| Your readings: type, date, the result, and what you typed into them (a tarot question, a partner's birth date and optional name, a saved dream) | To show your history and let you reopen a paid reading for free | Dreams are saved to your journal unless you turn saving off. Messages to the AI astrologer are sent for the answer; we do not store them |
| Coins, streak, daily counters, invites and quests; coin ledger | To run the game and prevent abuse | Coins are virtual (see the Terms) |
| Payments (when enabled): Telegram payment id, pack, amount in Telegram Stars, date | To credit coins and handle refunds | We never see card details: Telegram handles payment |
| Technical data: IP address and request details | Security, rate limits, debugging | Held in the hosting provider's logs. We do not write tokens, Telegram login data, birth data, photos or the text of your questions to our logs |

**Photos.** For the coffee reading you choose a photo of the cup or take one. For the aura reading only your phone's live front camera is used (no photo from the gallery): the camera's frames are checked on your phone, in the app, to see that a live face turns slowly left and then right (a small face-detection library that runs on the phone; no frame leaves the phone for this check), and only the one frontal frame the reading needs is sent. A photo is re-encoded in memory (location and camera data removed) and sent to the AI provider to produce the reading. **We do not store the photo**, only the text of the result. The AI provider handles the image under its own terms (section 3). A story card you choose to share is uploaded to our server and reachable by a random link for up to one hour, then deleted (it is held in memory only).

We do not sell your data and do not use it for advertising.

## 2. Why we may use it (legal bases)
[Lawyer to confirm for your country; for the EU/UK:] to provide the service you asked for (contract); to keep it secure and prevent abuse and farming of free coins (legitimate interest); to keep accounting records (legal obligation); photos and typed questions are used only because you submit them (your action).

## 3. Who else handles your data
- **Telegram** (the messenger and payments).
- **Groq** (AI that writes the readings; receives the text of your request, birth-chart facts, and photos for photo readings; based in the United States).
- **Neon** (the PostgreSQL database; region [Frankfurt, confirm]).
- **Render** (the server and its logs; region [Frankfurt, confirm]).
- **Open-Meteo** (geocoding: receives only the name of your birth city).
- **Google Fonts** (your device loads the page's fonts from Google, which sees your IP address).
- **cron-job.org** (pings a health address and triggers the morning message; receives no personal data).
Some of these are outside your country [and outside the EEA]; [transfer mechanism to be confirmed by the lawyer].

## 4. How long we keep it (retention)
- Account, readings and journal: until you delete them or ask us to delete your data. Individual dream entries can be deleted in the app.
- Server logs: [as the hosting provider rotates them, e.g. 7 to 30 days; confirm].
- Database backups: we keep the latest few (about a month); deleted data disappears from them as they are replaced. [Confirm the period.]
- Coin and payment records are kept without your identity for accounting [period, to be confirmed by the accountant].
- If you stop using the app and never ask for deletion, we keep your data [period, e.g. 24 months of inactivity, then delete: owner to decide].

## 5. Your rights and how to use them
- **Delete your data:** send **/delete_me** to the bot and confirm. This removes your profile, birth details, readings and dream journal at once. Your coins are lost. What remains is anonymous: coin and payment records with no name or Telegram id (a random number replaces your id), and a one-way code that stops the welcome gift from being collected twice.
- **See or correct your data:** your profile page shows and edits your details. For a copy of everything we hold, write to [contact email]; we answer within [30 days].
- **Object or limit use, complain:** write to [contact email]. You may also complain to your data protection authority [name].

## 6. Age
Astro Room is for people aged [16] or older, or the age of digital consent where you live. We do not knowingly collect data from younger children; if you think we have, write to [contact email] and we will delete it.

## 7. Security
Requests are checked against Telegram's signature, traffic uses HTTPS, accounts are rate-limited, and secrets are kept out of the code and logs. No system is perfectly secure; tell us at [contact email] if you find a problem.

## 8. Changes
We will update this page when the service changes and show the date of the latest version: [date].
