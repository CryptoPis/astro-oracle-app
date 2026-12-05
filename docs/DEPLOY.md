# Release guide: room-v2 to production (English)

> The Georgian setup guide for a first-time Neon + Render + cron-job.org installation follows below this section.
> **Nothing here has been run.** Merging to `main` redeploys production **at once** (`autoDeploy: true` in `render.yaml`): do it only when you say "approved".

## 0. Facts about the free plans (check them in each console; limits change)
- **Render free web service:** 750 instance hours a month (a 24/7 service uses about 730), the service **sleeps after 15 minutes** without traffic and takes about 50 seconds to wake. Your note says only **one free service per workspace**: the app and the bot already share one service, so keep it that way.
- **Neon free:** about **1 GB** of storage per project (your note; the Neon console shows the current figure), a monthly allowance of compute hours (it suspends when idle and wakes in about a second), and a **6-hour restore window** (point-in-time restore). That is why you take a dump or a branch before every deploy (docs/BACKUP.md).
- **Groq free:** about 30 requests a minute and about 12k tokens a minute for the big model, plus daily caps. The app limits itself (3 requests in flight, retries, fallback to the small model, shared caches); when Groq says no the reader sees "Medea is with other guests".
- **cron-job.org free:** enough for the two jobs below.

## 1. Environment variables (names only; values live in the Render dashboard)
Required (already in `render.yaml`): `BOT_TOKEN`, `GROQ_API_KEY`, `DATABASE_URL`, `ADMIN_IDS` (`sync: false`: you type them once), `WEBHOOK_SECRET`, `CRON_SECRET` (generated), `ENV=production`, `BOT_USERNAME`, `MINI_APP_SHORT_NAME`, `MORNING_PUSH_MODE=external`, `ECONOMY_CHARGING=true`, `STARS_ENABLED=false`.
Optional, with safe defaults (add in Render -> Environment only if you want to change them):
- `PRIVACY_URL`, `TERMS_URL`: the policy and terms links in the app and the bot's /privacy and /terms. Leave empty to use our own pages, PUBLIC_BASE_URL + /privacy and /terms (app/api/legal.py, v1, ka/en/ru).
- `AI_MAX_CONCURRENCY` (3), `AI_TIMEOUT_SECONDS` (25), `AI_TOTAL_TIMEOUT_SECONDS` (50), `AI_RATE_PER_MINUTE` (8), `AI_DAILY_TOTAL` (80), `IP_RATE_PER_MINUTE` (600), `IP_FAIL_PER_MINUTE` (60), `QUEST_CHANNEL`, `GROQ_*` model names, `LOG_LEVEL`, `CORS_ORIGINS`.
`python -m scripts.release_check` checks that `.env.example` and `render.yaml` stay in step with the code.

## 2. Database changes in this release (all additive, applied automatically at start; existing rows are kept)
- `users.lang_chosen` (BOOLEAN, default false), `users.tz`, `users.tz_changed_at`, `users.last_daily_claim_at`, `users.push_blocked` (BOOLEAN, default false).
- `referrals.rewarded` (BOOLEAN; old rows get TRUE so no invite is ever paid twice).
- New index `ix_readings_user_kind_variant`.
- New table `payments` (Stars: used only when `STARS_ENABLED=true`; empty otherwise).
- Nothing is dropped or rewritten. `tests/test_migrations.py` proves it on a populated pre-change database (SQLite and PostgreSQL).

## 3. render.yaml review
Free plan, Frankfurt, `healthCheckPath: /healthz`, one worker, `--proxy-headers`. Fine as it is. Notes: (a) `--forwarded-allow-ips "*"` lets a client choose its own X-Forwarded-For, so the per-IP limit is only a speed bump (the per-user limits are the real ones); (b) there is no secret value in the file; (c) merging to `main` redeploys immediately.

## 4. cron-job.org (two jobs)
1. **Keep-alive:** `GET https://<your-render-url>/healthz` **every 10 minutes, 24/7**, **without** `?deep` (a deep check wakes the database and burns Neon compute).
2. **Morning push:** `POST https://<your-render-url>/cron/morning` (no `?key=`) daily at 09:00 (Asia/Tbilisi), with the secret in a **request header** `X-Cron-Key: <CRON_SECRET>` (cron-job.org -> job -> Advanced -> Request method POST, Headers). The old GET works only while `CRON_ALLOW_GET=true` (it logs a warning); set `CRON_ALLOW_GET=false` once the job uses POST.

## 5. The merge sequence (only after you say "approved")
1. Backup tag: `git tag backup-before-release-2026-xx-xx main` (the commit production runs now).
2. Database backup: a Neon branch **and** a dump (`docs/BACKUP.md`, steps 3-7).
3. On `night-run`/`room-v2` (whichever you approved): `.\.venv\Scripts\python.exe -m scripts.release_check` must end with ALL CHECKS PASSED.
4. `git switch main`, `git merge --no-ff room-v2 -m "Release: Astro Room v2"` (no force, no rebase). Review `git log --oneline -3`.
5. `git push origin main`. Render builds (3-5 minutes) and starts; the old version keeps serving until the new one is healthy.
6. Live check: open `https://<your-render-url>/healthz` (`{"ok":true}`); in Telegram send the bot `/diag` (every line green: token, Groq, database, webhook) and open the app on your phone; claim the chest, do one free reading.
7. Read `/stats` after an hour: AI answers, 429 count, fallbacks, busy answers, cache hit rate, new users, coins spent.
8. Keep the dump and the Neon branch for a week.

## 6. ROLLBACK (copy and paste what you need)
**Fastest, no Git (Render dashboard):** your service -> **Events/Deploys** -> the last good deploy -> **Rollback** (redeploys that commit; the database stays as it is, and the new columns are harmless to the old code).

**Git:** revert the merge commit and push (a new commit; history stays):
```powershell
git switch main
git log --oneline -5                       # find the merge commit (it has two parents)
git revert -m 1 <merge-commit-hash>        # undoes the release as one new commit
git push origin main                       # Render redeploys the old behaviour
```
**Kill switches (Render -> Environment -> change -> save; the service restarts, no build):**
- `ECONOMY_CHARGING=false`: every reading is free, nothing is charged, no 402.
- `STARS_ENABLED=false`: no invoice can be created, packs show "coming soon". (Payments already made stay credited; refunds are an admin command.)
- `MORNING_PUSH_MODE=off`: no morning push.

**Database:** do not restore over production unless data is damaged. If it is: restore the dump or branch into a **new** Neon project/branch (`docs/BACKUP.md`), check it, then change `DATABASE_URL` on Render. Neon's own restore works within 6 hours on the free plan.

---

# სერვერზე გაშვება: Neon + Render + cron-job.org

სულ დაახლოებით 30 წუთი. სამივე სერვისი უფასოა.

| სერვისი | რისთვის | გეგმა |
|---|---|---|
| **Neon** | მონაცემთა ბაზა (მომხმარებლები, ქოინები, სიზმრები) | Free |
| **Render** | სერვერი, სადაც აპლიკაცია და ბოტი მუშაობს | Free |
| **cron-job.org** | ა) სერვერს არ აძინებს; ბ) დილის ჰოროსკოპს 09:00-ზე აგზავნის | Free |

> ⚠️ **გასაღებები** (BOT_TOKEN, GROQ_API_KEY, DATABASE_URL) **მხოლოდ Render-ის ფორმაში ჩაწერე.**
> ჩატში, GitHub-ზე ან სხვაგან ნუ გააზიარებ. ეს Telegram-ის ჩათებსაც ეხება.

---

## 0. მოამზადე 3 რამ
1. **BOT_TOKEN:** Telegram → @BotFather → `/mybots` → @astrogm2026bot → **API Token**. ძველი ტოკენი უკვე შეცვლილია და ახალი გამოიყენე.
2. **GROQ_API_KEY:** https://console.groq.com/keys → **Create API Key**.
3. **შენი Telegram ID:** მისწერე @userinfobot-ს და ის ციფრებს გამოგიგზავნის, მაგ. `123456789`. ეს ADMIN_IDS-ში ჩაიწერება.

**AstroAPI გასაღები აღარ გვჭირდება.** კუნდლი და პლანეტების მდებარეობა ახლა თავად სერვერზე ითვლება, ზუსტად და უფასოდ.
ერთადერთი გარე AI სერვისი Groq-ია.

---

## 1. Neon: მონაცემთა ბაზა
1. გახსენი https://neon.tech → **Sign up** (უმარტივესია GitHub-ით).
2. **Create project**:
   - Name: `astro-oracle`
   - Postgres version: ნაგულისხმევი (default)
   - **Region: AWS Europe Central (Frankfurt)**, რადგან Render-იც ფრანკფურტშია და ასე ყველაზე სწრაფია.
3. პროექტის გვერდზე → **Connect** → ჩართე **Connection pooling** → დააკოპირე სტრიქონი. დაახლოებით ასეთია:
   `postgresql://neondb_owner:••••@ep-xxxx-pooler.eu-central-1.aws.neon.tech/neondb?sslmode=require`
4. შეინახე, ეს არის **DATABASE_URL**. სტრიქონს არაფერი შეუცვალო, აპლიკაცია მას თავად გარდაქმნის.

---

## 2. Render: სერვერი
1. გახსენი https://render.com → **Get Started** → **GitHub-ით შესვლა**.
2. GitHub-ის ნებართვის ფანჯარაში მიეცი წვდომა რეპოზიტორიაზე **CryptoPis/astro-oracle-app**.
3. Dashboard → **New +** → **Blueprint** → აირჩიე `astro-oracle-app`.
   Render თავად წაიკითხავს ფაილს `render.yaml` და ყველა პარამეტრს თავად დააყენებს.
4. გამოჩნდება 4 ცარიელი ველი. ჩაწერე:
   | ველი | რა ჩაწერო |
   |---|---|
   | `BOT_TOKEN` | ნაბიჯი 0.1 |
   | `GROQ_API_KEY` | ნაბიჯი 0.2 |
   | `DATABASE_URL` | Neon-ის სტრიქონი (ნაბიჯი 1.3) |
   | `ADMIN_IDS` | შენი Telegram ID (ნაბიჯი 0.3) |
5. **Apply**. პირველი აწყობა დაახლოებით 3-5 წუთს გრძელდება. ბოლოს ლოგში გამოჩნდება `Webhook set to https://...` და `Your service is live 🎉`.
6. დააკოპირე სერვისის მისამართი (ზემოთ წერია), მაგ.: `<YOUR-RENDER-URL>`.
   > ⚠️ ამ ფაილში `<YOUR-RENDER-URL>` ნიშნავს **შენი** სერვისის მისამართს (`https://….onrender.com`, Render-ის გვერდზე ზემოთ წერია).
   > ადრე აქ მაგალითად ეწერა `astro-oracle.onrender.com`, მაგრამ ეს მისამართი სხვის საიტს ეკუთვნის: არ გამოიყენო.

ამის შემდეგ GitHub-ზე ყოველი ახალი ცვლილება Render-ზე ავტომატურად აიტვირთება.

---

## 3. BotFather: მინი აპლიკაციის რეგისტრაცია
1. @BotFather → `/mybots` → @astrogm2026bot → **Bot Settings** → **Configure Mini App** → **Enable Mini App** → ჩასვი Render-ის მისამართი, ბოლოში `/`-ით:
   `<YOUR-RENDER-URL>/`
2. @BotFather → `/newapp` → აირჩიე @astrogm2026bot → სახელი: `Astro Room` → აღწერა → ფოტო (640×360, ლოგო) → GIF-ზე `/empty` →
   URL: იგივე მისამართი → **short name: `app`**.
   ამის შემდეგ იმუშავებს მეგობრის მოწვევის ბმულები: `t.me/astrogm2026bot/app?startapp=ref_...`
3. ბოტის მენიუს ღილაკს („🔮 Astro Room“) სერვერი თავად აყენებს.
4. **სახელის შესწორება:** Telegram აპლიკაციის თავზე ამჟამად შეიძლება სხვა სახელი ეწეროს, აპლიკაციის ბრენდი კი არის „Astro Room“ (2026-10-22-მდე „Astro Oracle“).
   @BotFather → `/myapps` → აირჩიე აპლიკაცია → **Edit Title** → ჩაწერე `Astro Room`.
   (სურვილისამებრ: `/mybots` → @astrogm2026bot → **Edit Bot** → **Edit Name** → `Astro Room`; ბოტის username @astrogm2026bot არ იცვლება.)

---

## 4. შემოწმება
1. ტელეგრამში გახსენი @astrogm2026bot → `/start` → **🔮 აპლიკაციის გახსნა**.
2. მისწერე ბოტს **`/diag`**. ეს ბრძანება მხოლოდ ადმინს უმუშავებს. ბოტი თითოეულ სისტემას შეამოწმებს და გიპასუხებს:
   ```
   ✅ BOT_TOKEN: set
   ✅ GROQ_API_KEY: set
   ✅ Database: connected in 12 ms, 1 users
   ✅ Telegram bot: @astrogm2026bot
   ✅ Webhook: 0 pending
   ✅ Groq text model: openai/gpt-oss-120b
   ✅ Groq test answer: 1.2 s: “Patience”
   🟢 All systems go
   ```
   თუ რომელიმე ხაზს ❌ უწერია, ეს ტექსტი გამომიგზავნე და მე გეტყვი, რა უნდა შეიცვალოს.
3. **`/purge_cache`** (მხოლოდ ადმინისთვის, ისევე როგორც `/diag`): ამოწმებს AI-ის საერთო, შენახულ ტექსტებს
   (ჰოროსკოპები, დღის ენერგია, ნუმეროლოგია, მთვარე, თავსებადობა, კუნდლი) ხარისხის ფილტრით და გიჩვენებს,
   რამდენი ცუდი ჩანაწერია, ტიპისა და ენის მიხედვით. **არაფერს შლის.**
   **`/purge_cache apply`** შლის ზუსტად ამ ცუდ ჩანაწერებს და გეტყვის რაოდენობას. შემდეგ მოთხოვნაზე AI მათ
   თავიდან, უკვე ფილტრით დაწერს. მომხმარებლების ისტორიას (ტაროს გაშლები და სხვა) ეს ბრძანება არასდროს ეხება.
   Render-ის უფასო გეგმაზე Shell არ არის, ამიტომ ეს ბრძანება ცვლის `scripts/purge_bad_ai_cache.py`-ს.
   **`/purge_cache old`** გიჩვენებს, რამდენი ძველი ტექსტია დარჩენილი, ტიპების მიხედვით. ესენი ქეშის მიმდინარე ვერსიამდე
   (`v2`, ცოდნის ბაზამდე) არის დაწერილი და აღარ გამოიყენება. **`/purge_cache old apply`** მათ შლის. გეოკოდირებასა
   და AI-ის მთვლელებს არ ეხება, მომხმარებლების ისტორიას არასდროს. ვერსია: `CACHE_VERSION` ფაილში `app/services/content.py`.

---

## 5. cron-job.org: სერვერის ფხიზლად ყოფნა და დილის ჰოროსკოპი
Render-ის უფასო სერვერს 15 წუთის უმოქმედობის შემდეგ ეძინება, ხოლო გაღვიძებას დაახლოებით 50 წამი სჭირდება. ამიტომ:

1. https://cron-job.org → **Sign up** → **Create cronjob**.
2. **Job 1: სერვერის ფხიზლად შენახვა**
   - Title: `astro keep-alive`
   - URL: `<YOUR-RENDER-URL>/healthz`
   - Schedule: **Every 10 minutes**
3. **Job 2: დილის ჰოროსკოპი**
   - Title: `astro morning`
   - URL: `<YOUR-RENDER-URL>/cron/morning` (`?key=`-ის გარეშე)
   - **Advanced** → Request method: **POST**; Headers: `X-Cron-Key` = **CRON_SECRET**
     **CRON_SECRET** აიღე Render → სერვისი → **Environment** → `CRON_SECRET` → 👁 (Render-მა ის თავად შექმნა).
   - როცა Job POST-ით მუშაობს, Render-ში დააყენე `CRON_ALLOW_GET=false` (ძველი GET მაშინ 405-ს დააბრუნებს).
   - Schedule: **Every day at 09:00**, Time zone: **Asia/Tbilisi**
   - ეს Job ყველა მომხმარებელს დილის ჰოროსკოპს უგზავნის და დღის ყველა ნიშნის ჰოროსკოპს წინასწარ ამზადებს, რომ აპლიკაციაში მყისიერად გაიხსნას.

---

## 6. ⚠️ ძველი ბოტის გათიშვა
თუ ძველი `main.py` სადმე ჯერ კიდევ მუშაობს (კომპიუტერზე, PythonAnywhere-ზე, VPS-ზე), **გათიშე**.
ერთ ტოკენზე ორი პროგრამა ერთმანეთს ხელს უშლის. ტოკენი ისედაც შეცვლილია, ამიტომ ძველი ასლი მაინც აღარ იმუშავებს.

## 7. (სურვილისამებრ) ძველი მომხმარებლების გადმოტანა
თუ ძველი `astro_bot.db` ფაილი შემოგრჩა, გამომიგზავნე. ბალანსებსა და დაბადების თარიღებს Neon-ში მე გადავიტან.

---

## ხარჯები და ლიმიტები
- **Render Free:** თვეში 750 საათი, რაც ერთი სერვისის 24/7 მუშაობისთვის საკმარისია. ბაზა სერვერზე არ ინახება, ამიტომ გვჭირდება Neon.
- **Neon Free:** 0.5 GB ბაზა, რაც ათიათასობით მომხმარებელს ყოფნის.
- **Groq Free:** დღიური და წუთობრივი ლიმიტები აქვს. თუ მომხმარებლები ბევრი გახდა და პასუხები ხანდახან აღარ მოვა, Groq-ის **Developer** გეგმაზე გადასვლაა საჭირო (გადახდა მოხმარების მიხედვით).
  აპლიკაცია ხარჯს ზოგავს: ჰოროსკოპი, ნუმეროლოგია, მთვარე და თავსებადობა ერთხელ იქმნება და ყველა იმავე ნიშნის მომხმარებელს ერთი პასუხი უჩანს.
- **როდის გადავიდეთ ფასიან გეგმაზე:** Render Starter ($7/თვე) საჭიროა, როცა ბევრი მომხმარებელი იქნება ან სრულიად „არაძინებადი“ სერვერი გინდა.

## AI მოდელები (განახლდა 2026-10-14)
Groq-მა 2026 წელს უფასო გეგმაზე ძველი Llama მოდელები გათიშა. ახლა ასე გვაქვს:
| დანიშნულება | მოდელი |
|---|---|
| მთავარი ტექსტები | `openai/gpt-oss-120b` |
| სწრაფი პასუხები | `openai/gpt-oss-20b` |
| ფოტოები (აურა, ყავა) | `qwen/qwen3.8-27b` |

თუ Groq რომელიმე მოდელს კიდევ გათიშავს, აპლიკაცია **ავტომატურად გადადის შემდეგზე** (`GROQ_FALLBACK_MODELS`) და მუშაობას არ წყვეტს. `/diag` გაჩვენებს, რომელი მოდელი არ არის ხელმისაწვდომი.
