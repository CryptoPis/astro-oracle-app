# გაშვების ჩამონათვალი (მფლობელისთვის)

ყველა ბრძანება PowerShell-ში, პროექტის საქაღალდიდან: `cd D:\AST\astro-oracle-app`.
**გასაღებებს და ბაზის მისამართებს** ჩატში, ფაილში ან GitHub-ზე არასოდეს ჩაწერო: მხოლოდ ამ ფანჯრის `$env:` ცვლადში ან Render-ის ფორმაში.
PowerShell-ის ფანჯრის დახურვისას `$env:` ცვლადები თავისით იშლება.

---

## ა) ტესტები Neon-ის ცალკე branch-ზე (არასოდეს production-ზე)

ტესტები ბაზის ცხრილებს **შლის და თავიდან ქმნის**. ამიტომ მხოლოდ ცალკე, ერთჯერად branch-ზე.

1. Neon console → შენი პროექტი → **Branches** → **Create branch**. სახელი: `test-launch`, წყარო: `main`.
2. ახალ branch-ზე → **Connect** → დააკოპირე connection string. დარწმუნდი, რომ მისამართში branch-ის host წერია და **არა** production-ის.
3. PowerShell-ში:
   ```powershell
   $env:TEST_DATABASE_URL = "<test-launch branch-ის connection string>"
   .\.venv\Scripts\python.exe -m pytest -q
   ```
4. ბოლოს უნდა ეწეროს `passed` და არცერთი `failed`.
5. გაასუფთავე: `Remove-Item Env:TEST_DATABASE_URL`. Neon-ში ეს branch შეგიძლია წაშალო (ან დატოვე ნაბიჯ ბ-სთვის).

### ა2) ჩავარდნილი ტესტის გამეორება + განახლების შემოწმება production-ის ასლზე

მისამართს `Read-Host` გკითხავს და ეკრანზე არ ჩანს. ჩასვი `test-launch` branch-ის connection string (ბაზა `neondb`, production-ის ასლი; `-pooler` მისამართიც გამოდგება).

1. მხოლოდ ის ერთი ტესტი (დროებით ბაზას თვითონ ქმნის და შლის):
   ```powershell
   $env:TEST_DATABASE_URL = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR((Read-Host "test-launch URL" -AsSecureString)))
   .\.venv\Scripts\python.exe -m pytest -q "tests/test_migrations.py::test_guards_on_a_populated_old_postgres_database"
   ```
   უნდა ეწეროს `1 passed`.
2. **ჯერ Neon-ში:** branch `test-launch` → **Reset from parent**. სრულმა pytest-მა (ნაბიჯი ა) ამ branch-ის ცხრილები წაშალა და თავიდან შექმნა,
   ამიტომ ის აღარ არის production-ის ასლი. reset მას ისევ production-ის ზუსტ ასლად აქცევს (connection string იგივე რჩება).
3. განახლების შემოწმება იმავე branch-ზე (აპის ნამდვილი გაშვება ასლზე: რაოდენობები და მონეტები არ უნდა შეიცვალოს; ძველ ცხრილებს არ შლის):
   ```powershell
   $env:UPGRADE_CHECK_URL = $env:TEST_DATABASE_URL
   .\.venv\Scripts\python.exe -m scripts.upgrade_check --i-know-this-is-a-copy
   ```
   ბოლოს უნდა ეწეროს `RESULT: PASS`. `FAIL` ხაზი = გამიგზავნე ცხრილი (მისამართი იქ არ იბეჭდება).
4. გაასუფთავე: `Remove-Item Env:TEST_DATABASE_URL, Env:UPGRADE_CHECK_URL`.

---

## ბ) production-ის სარეზერვო ასლი და აღდგენის ტესტი

საჭიროა `pg_dump` / `pg_restore` (PostgreSQL client tools). თუ PATH-ში არ არის, დაამატე `--pg-bin "<bin საქაღალდე>"`.

1. production-ის მისამართი ჩაწერე **ცალკე ცვლადში** (არა DATABASE_URL-ში):
   ```powershell
   $env:PROD_URL = "<production-ის connection string Neon-იდან>"
   ```
2. ასლის გადაღება (ინახება `D:\AST\backups`-ში, ბოლო 4 ასლი რჩება):
   ```powershell
   .\.venv\Scripts\python.exe -m scripts.backup_db --var PROD_URL --direct --keep 4 --out D:\AST\backups
   ```
3. Neon-ში შექმენი ცარიელი branch აღდგენისთვის (მაგ. `restore-test`) და მისი მისამართი ჩაწერე:
   ```powershell
   $env:TEST_DATABASE_URL = "<restore-test branch-ის connection string>"
   ```
4. ჯერ მშრალი გაშვება (არაფერს ცვლის, მხოლოდ გეტყვის რას გააკეთებს):
   ```powershell
   .\.venv\Scripts\python.exe -m scripts.restore_test --target-var TEST_DATABASE_URL --prod-var PROD_URL
   ```
5. მერე ნამდვილი აღდგენა branch-ში (სკრიპტი უარს იტყვის, თუ სამიზნე production-ია):
   ```powershell
   .\.venv\Scripts\python.exe -m scripts.restore_test --target-var TEST_DATABASE_URL --prod-var PROD_URL --confirm
   ```
6. შეადარე დაბეჭდილი ცხრილების რაოდენობები (users, readings, coin_transactions...) production-ს. უნდა ემთხვეოდეს.
7. გაასუფთავე: `Remove-Item Env:PROD_URL, Env:TEST_DATABASE_URL`. dump და branch შეინახე ერთი კვირა.

---

## გ) Render-ის Environment ცვლადები (შეამოწმე / დაამატე)

Render → სერვისი → **Environment**. მნიშვნელობები აქ არ წერია, მხოლოდ სახელები.

**უკვე უნდა იყოს (შეამოწმე):**
1. `ENV` (= production)
2. `BOT_TOKEN`
3. `BOT_USERNAME`
4. `MINI_APP_SHORT_NAME`
5. `ADMIN_IDS`
6. `WEBHOOK_SECRET`
7. `CRON_SECRET`
8. `GROQ_API_KEY`
9. `DATABASE_URL`
10. `MORNING_PUSH_MODE`
11. `PUBLIC_BASE_URL`: Render-ზე ცარიელი დატოვე (თავად იღებს RENDER_EXTERNAL_URL-ს).

**ახალი night-run-იდან (დაამატე):**
12. `ECONOMY_CHARGING` (true = მკითხაობები ფასიანია; false = ყველაფერი უფასო)
13. `STARS_ENABLED` (false, სანამ docs/STARS_ENABLE.md არ დასრულდება)
14. `SUPPORT_CONTACT` (@username ან email: ჩანს /paysupport-ში და privacy/terms გვერდებზე. **ცარიელია = „მზადდება“**)
15. `PRIVACY_URL`, `TERMS_URL`: **ცარიელი დატოვე** = ჩვენი გვერდები `/privacy` და `/terms`
16. `QUEST_CHANNEL` (არასავალდებულო: არხის დავალება)
17. `AI_RATE_PER_MINUTE`, `AI_DAILY_TOTAL`, `IP_RATE_PER_MINUTE`, `IP_FAIL_PER_MINUTE` (არასავალდებულო: ნაგულისხმევი კარგია)
18. `AI_TIMEOUT_SECONDS`, `AI_TOTAL_TIMEOUT_SECONDS`, `AI_MAX_CONCURRENCY` (არასავალდებულო; თუ `AI_TIMEOUT_SECONDS=40` ძველიდან დარჩა, წაშალე ან 25 ჩაწერე)

**არასოდეს ჩაწერო production-ში:** `DB_NULL_POOL`, `DEV_AUTH_BYPASS`, `TEST_DATABASE_URL`.

---

## დ) BotFather-ის ტექსტები (scripts/set_bot_texts.py)

1. ჯერ მშრალი გაშვება (არაფერს აგზავნის, მხოლოდ ბეჭდავს):
   ```powershell
   .\.venv\Scripts\python.exe -m scripts.set_bot_texts
   ```
2. წაიკითხე სამივე ენაზე (აღწერა, მოკლე აღწერა, ბრძანებები). თუ რამე შესაცვლელია, ჯერ ის შეცვალე.
3. ჯერ **სატესტო ბოტზე** (docs/TELEGRAM_TEST.md):
   ```powershell
   $env:BOT_TOKEN = "<სატესტო ბოტის ტოკენი>"
   .\.venv\Scripts\python.exe -m scripts.set_bot_texts --apply
   Remove-Item Env:BOT_TOKEN
   ```
4. თუ სატესტო ბოტში ყველაფერი კარგად ჩანს, იგივე გაიმეორე **მთავარი ბოტის** ტოკენით და ბოლოს ისევ `Remove-Item Env:BOT_TOKEN`.
5. BotFather → @astrogm2026bot → **Bot Settings** → Privacy Policy: ჩაწერე `https://<შენი-render-მისამართი>/privacy`.

---

## ე) გაშვება (deploy) და დაბრუნება (rollback)

მხოლოდ მას შემდეგ, რაც ა, ბ, გ, დ დასრულდა და release_check-მა `ALL CHECKS PASSED` თქვა.

1. შეამოწმე, რომ ცვლილებები არ გაქვს:
   ```powershell
   git status
   ```
2. სარეზერვო tag (ის commit, რომელიც ახლა production-ზეა):
   ```powershell
   git tag backup-before-launch-2026-11-25 main
   git push origin backup-before-launch-2026-11-25
   ```
3. საბოლოო შემოწმება night-run-ზე:
   ```powershell
   git switch night-run
   .\.venv\Scripts\python.exe -m scripts.release_check
   ```
4. შერწყმა main-ში:
   ```powershell
   git switch main
   git pull origin main
   git merge --no-ff night-run -m "Launch: night-run"
   git log --oneline -3
   ```
5. გაგზავნა (Render-ი თავისით დაიწყებს build-ს, 3-5 წუთი):
   ```powershell
   git push origin main
   ```
6. ცოცხალი შემოწმება:
   - ბრაუზერში `https://<შენი-render-მისამართი>/healthz` → `{"ok":true}`
   - `https://<შენი-render-მისამართი>/privacy` და `/terms` → იხსნება სამივე ენაზე, კონტაქტი ჩანს
   - Telegram-ში ბოტს გაუგზავნე `/diag` → ყველა ხაზი მწვანე (token, Groq, ბაზა, webhook)
   - ტელეფონზე გახსენი Mini App: აიღე სკივრი, გააკეთე ერთი უფასო მკითხაობა, ყავის სადგურზე ნახე თანხმობის ხაზი
   - ბოტს გაუგზავნე `/privacy`, `/terms`, `/paysupport`
7. **დაბრუნება (rollback), თუ რამე გაფუჭდა:**
   - ყველაზე სწრაფი: Render → სერვისი → **Events/Deploys** → ბოლო კარგი deploy → **Rollback**.
   - ან Git-ით:
     ```powershell
     git switch main
     git log --oneline -5
     git revert -m 1 <merge-commit-ის-hash>
     git push origin main
     ```
   - ბაზას production-ზე თავზე **ნუ აღადგენ**, თუ მონაცემები არ დაზიანებულა (ნახე docs/DEPLOY.md, ნაწილი 6).
