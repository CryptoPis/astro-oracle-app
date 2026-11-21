# პროექტის მდგომარეობა (read-only აუდიტი, 2026-11-20)

ამ აუდიტში კოდი არ შეცვლილა, არაფერი დაკომიტებულა/გაგზავნილა. საიდუმლო მნიშვნელობები არ იბეჭდება.

## A) ბრენჩი და კომიტები
- მიმდინარე ბრენჩი: `night-run`, სამუშაო ხე სუფთაა (git status ცარიელია).
- `night-run` main-ზე **149 კომიტით წინაა**, main-ს მასზე წინ არაფერი აქვს (0/149). main ბოლოს შეეხო 21 ოქტ.; night-run - 2 ნოემბერს.
- Upstream არ არის მითითებული: night-run **არასდროს გაგზავნილა** origin-ზე. არც room-v2-ში, არც main-ში არ არის შერწყმული.
- ბოლო კომიტები: Alive scenes ეტაპი 2 (8ddaefd) და 1 (ca5c19a), Finger guide (1ceb51b, 8757c16), სადგურებზე კონტურების მოხსნა, Medea's Circle-ის რიცხვები კონფიგში (99c1eee), Polish-ის სერია (aura live, hints, sound, dome, raven-ის მოხსნა).
- ბექაფ-თეგები არსებობს (backup-before-alive, -finger, -polish, -night-run და სხვ.).
- ლოკალური ბრენჩები: astro-room-1, room-v2, night-run და ძველები (chamber-*, visual-*, cache-v2...). origin-ზე room-v2 და night-run არ არის.
- **ბოლო აქტიური ჩატის კვალი:** "Alive scenes, ეტაპი 2" (8ddaefd). მის შემდეგ კომიტი არ არის.

## B) შესრულებულია / ნაწილობრივ / აკლია
| პუნქტი | სტატუსი | შენიშვნა |
|---|---|---|
| a) სცენა ერთხელ ითამაშებს და ბოლო კადრზე რჩება | DONE | კოდში + POLISH_REPORT. ახლა (alive) ერთხელ intro, მერე 2.5 წმ tail-ის ციკლი |
| a) გიდი-ყორნის მოხსნა | DONE | გიდი-ყორანი წაშლილია, tour.js (თითი-გიდი) ცვლის. ყორანი დარჩა როგორც სცენის დეკორი და ხმა (caw) - ეს ცალკე ობიექტია |
| a) გიდი-გოგრა | DONE | კოდში "pumpkin" არ არის |
| a) ხმა პირველ ჟესტზე | DONE | `window.__astroAudio` app.html-ში, sound_check |
| a) სადგურის საკუთარი ჰინტები | DONE (შეცვლილი) | ჰინტები შეიქმნა, მერე სუფთა სადგურებისთვის კონტურები მოიხსნა: ახლა მხოლოდ რბილი ნათება pointerdown-ზე |
| a) aura live კამერა + თავის მოქცევა, ატვირთვის გარეშე | DONE | BlazeFace+TF.js, source=live სერვერზე; ნამდვილ კამერაზე არ გამოცდილა |
| b) ჰოროსკოპის გუმბათი მოკლე ეკრანებზე | DONE (2026-11-21) | გასწორდა, იხ. ქვემოთ. ძველი ჩანაწერი: ზედა არ იჭრება, 12 ნიშანი ირჩევა, წაკითხვა არ ფარავს (`--h2-top`), horo_check არსებობს. შემოწმებულია 358x640 / 358x800 / 360x780 / 412x915; **360x560 და 412x760 არ შედის** |
| c) ვიდეოს loop-წერტილები | DONE | alive_tails/alive_measure, ჭრილი იზომება |
| c) პირველი ჩატვირთვის ბიუჯეტი | PARTIAL | ვიდეო 13.85 MB; ბიუჯეტის ტესტები არსებობს, მაგრამ release_check alive-ის შემდეგ არ გაშვებულა (ბოლო PASS 26 ოქტ.) |
| c) ოთახის რეგრესია 360x780, 412x915, 358x800, FULL/LITE | PARTIAL | სკრიპტი ამ სამივეს და ორივე რეჟიმს მოიცავს; alive-ის შემდეგ სრული გაშვება დადასტურებული არ არის (~25 წთ) |
| d) ფოტოს ვალიდაცია (ცარიელი ფინჯანი / სახის გარეშე / ხელი) | DONE | image_ok + subject ორივე უნდა დაემთხვეს; ტესტები და "refused photo costs nothing" |
| d) ნამდვილი მთვარის ფაზა | DONE | core/astro.py, სინოდური თვე 29.53 |
| e) დროის სარტყელი თითო მომხმარებლისთვის | DONE | tz, 20-საათიანი წესი, ცვლილება კვირაში ერთხელ; test_timezone.py (8 ტესტი) |
| f) ეკონომიკა | DONE | ფასები მხოლოდ სერვერზე; ჩამოჭრა წარმატებული AI პასუხის შემდეგ; ECONOMY_CHARGING=true; მისალმება 100; ძველი ბალანსი ხელუხლებელი; ზოლი +10/+25/+75 (3/7/30 დღე) |
| g) მოწვევა/რეფერალი | DONE | startapp=ref_<id>; 50+50 მხოლოდ მეგობრის პირველი წაკითხვის შემდეგ; ძველი რეფერალები ორჯერ არ ფასდება |
| h) Telegram მზადყოფნა | DONE (კოდში) | BackButton, დახურვის დადასტურება, კამერის fallback, set_bot_texts.py, /start მომხმარებლის ენაზე. **ნამდვილ Telegram-ში არ გამოცდილა** |
| i) Stars: 50/150/400/1000, STARS_ENABLED, refund, იდემპოტენტობა | DONE | ჩართვა არა: დეფოლტი false; ტესტი 19, ყალბი Telegram-ით |
| i) Medea's Circle კონფიგი | DONE | 299 Stars, 30 დღე, 20 მონეტა/დღე, 30%, 15 უფასო კითხვა; **თვითონ Circle აგებული არ არის** |
| j) DB/ბექაფის სკრიპტები | DONE | backup_db.py/.ps1, restore_test.py, docs/BACKUP.md, POSTGRES_TESTING.md |
| j) Postgres-ზე ტესტი | DONE (ძველი) | 26 ოქტ. ლოკალურ PG 18.4-ზე: 287 გავიდა. მას შემდეგ არ გამეორებულა. Neon-ზე pg_dump არასდროს გაშვებულა |

ამ აუდიტის გაშვება: `pytest` = **291 გავიდა, 2 გამოტოვა** (PG-only); `build_frontend` = OK.

## C) ცნობილი ხარვეზები და ტელეფონის ტესტი
- ჰოროსკოპის ზედა გაჭრა headless Chrome-ში ვერ გამოვლინდა; თუ ტელეფონზე კვლავ ჩანს, საჭიროა ეკრანის სურათი.
- ტელეფონზე უნდა შემოწმდეს: ხმა პირველ შეხებაზე; თითი-გიდი; სუფთა სადგურები (კონტური აღარ ჩანს); aura-ს ნამდვილი სახე და თავის მოქცევა; alive ციკლები (ნახტომი ხომ არ ჩანს); ჰოროსკოპი მოკლე ეკრანზე; ენის არჩევა; Lite რეჟიმი.
- Telegram ტესტ-ბოტით (docs/TELEGRAM_TEST.md, 12 პუნქტი): BackButton, დახურვის დადასტურება, კამერა, კლავიატურა, share, რეფერალის ბმული, ბოტის დაბლოკვა, Desktop/Web.
- ცნობილი ლიმიტები: ზოდიაქოს მედლები და ორი ბარათი 40-41px (44-ზე ნაკლები); `--forwarded-allow-ips "*"` IP-ლიმიტს სუსტს ხდის; ქართული თვეების სახელები თარიღებში; ჩესტი 20 საათამდე ვერ გაიხსნება (23:50-ის შემდეგ 00:10-ზე არა).

## D) რა აბლოკავს გაშვებას (DEPLOY.md)
1. შერწყმა მხოლოდ შენი სიტყვით "approved"; main-ზე merge **მაშინვე** ანახლებს პროდაქშენს (autoDeploy).
2. night-run არც review-ს გასვლია, არც room-v2-ში გადასულა; release_check სრულად (alive-ის შემდეგ) უნდა გაიაროს.
3. ბექაფი: Neon branch + pg_dump (ნამდვილ Neon-ზე არასდროს გამოცდილა) + git-თეგი.
4. იურისტი/ბუღალტერი: docs/legal (PRIVACY, TERMS დრაფტებია, [ფრჩხილები] შესავსებია); PRIVACY_URL, TERMS_URL, SUPPORT_CONTACT Render-ში.
5. cron-job.org-ის 2 ამოცანა (keep-alive 10 წთ /healthz; დილის push X-Cron-Key-ით) - ჯერ არ გაშვებულა.
6. შენ უნდა გადაამოწმო: Neon უფასო მოცულობა (1 GB თუ 0.5 GB), Render "ერთი უფასო სერვისი", Stars-ის გამოტანის წესები, რეგიონები.

## E) შემდეგი 3 ნაბიჯი
1. `python -m scripts.release_check` (~15 წთ) + ოთახის რეგრესია alive-ის შემდეგ + ჰოროსკოპი 360x560 / 412x760-ზე; ტელეფონის ტესტი cloudflared-ით.
2. ტესტ-ბოტის სესია (TELEGRAM_TEST.md) და იურიდიული პაკეტი (URL-ები Render-ში).
3. ბექაფი + restore ტესტი, შემდეგ "approved" -> DEPLOY.md-ის შერწყმის თანმიმდევრობა (rollback: პუნქტი 6). Stars და Circle - ამის შემდეგ.

## F) კითხვები შენთვის
1. night-run-ს ჯერ room-v2-ში ვაერთიანოთ, თუ პირდაპირ main-ში გავიდეს?
2. ჰოროსკოპი: რეალურად რომელ ტელეფონზე/ეკრანზე ჩანს ზედა გაჭრილი? (სურათი თუ გაქვს)
3. აშენდეს Medea's Circle, თუ ჯერ მხოლოდ გაშვება?
4. /delete_me-ის შემდეგ ჰეში (ორმაგი საჩუქრის წინააღმდეგ) დავტოვოთ?
5. ჩესტის 20 საათიანი ინტერვალი დარჩეს, თუ შევამციროთ?

## ფლაგები და env სახელები (მხოლოდ სახელი = დეფოლტი)
ECONOMY_CHARGING=true; STARS_ENABLED=false; QUEST_CHANNEL=""; PRIVACY_URL=""; TERMS_URL=""; SUPPORT_CONTACT=""; BOT_ENABLED=true; MORNING_PUSH_MODE=internal (render.yaml: external); MORNING_PUSH_HOUR=9; SCHEDULER_TIMEZONE=Asia/Tbilisi; ENV=production; LOG_LEVEL=INFO; BOT_TOKEN (საჭირო); BOT_USERNAME=astrogm2026bot; MINI_APP_SHORT_NAME=app; PUBLIC_BASE_URL (ცარიელი -> RENDER_EXTERNAL_URL); WEBHOOK_SECRET=""; CRON_SECRET=""; INIT_DATA_MAX_AGE=86400; DATABASE_URL=sqlite ლოკალური ფაილი; TEST_DATABASE_URL (მხოლოდ ტესტი); DB_NULL_POOL=false; AI_PROVIDER=groq; GROQ_API_KEY=""; GROQ_TEXT_MODEL=openai/gpt-oss-120b; GROQ_FAST_MODEL=openai/gpt-oss-20b; GROQ_VISION_MODEL=qwen/qwen3.8-27b; GROQ_MODEL_KA/RU=""; AI_PROVIDER_KA/RU=""; ANTHROPIC/OPENAI/GEMINI_API_KEY=""; AI_TIMEOUT_SECONDS=25; AI_TOTAL_TIMEOUT_SECONDS=50; AI_MAX_CONCURRENCY=3; AI_RATE_PER_MINUTE=8; AI_DAILY_TOTAL=80; IP_RATE_PER_MINUTE=600; IP_FAIL_PER_MINUTE=60; ADMIN_IDS; CORS_ORIGINS; DEV_AUTH_BYPASS=false; DEV_USER_ID=1.
**ADS_ENABLED კოდში არ არსებობს** (რეკლამა არ არის აგებული).

## ღია საქმეები (docs-დან)
- მფლობელის გასაკეთებელი: იურიდიული გადახედვა (docs/legal/REVIEW_LIST.md); URL-ების დაყენება; Telegram ტესტ-ბოტი; ბექაფი და restore-ტესტი; cron-job.org; 7 ფაქტის გადამოწმება (Neon, Render, Stars წესები, რეგიონები).
- STARS_ENABLE.md: 13 ნაბიჯი (ტესტ-ბოტი, ერთი 50-ვარსკვლავიანი რეალური გადახდა, refund-ტესტი, kill-switch ტესტი, მერე პროდაქშენი, ერთი კვირა /stats).
- მომავალი: ახალი ენები (~660 სტრიქონი თითოეულზე), Circle, ქართული თვეების სახელები, ხმოვანი ფუნქცია, მიღწევები.
- DEPLOY.md-სა და BACKUP.md-ში მონიშნული `[ ]` პუნქტები არ არის (ჩამონათვალი ტექსტურია).

## განახლება 2026-11-21 (alive-ის შემდგომი შემოწმებები)
- release_check (1-ლი გაშვება): build, pytest 291, size budget (first paint 174 KB, ვიდეო 6.6 MB), secrets, env, migrations = PASS. chamber_check ამ გაშვებაში FAIL (გამოტოვებული ლოგი), მაგრამ ცალკე გაშვებით "all chamber checks passed" - არასტაბილური/დროზე დამოკიდებული.
- ოთახის რეგრესია: 358x800 ჩავარდა ძველი ტურის ტესტის გამო (თითი-გიდი ერთი შეხებით სრულდება, ტესტი 4 შეხებას ელოდა) - ტესტი გასწორდა (651cceb), 358x800 FULL+LITE გადის. ერთხელ LITE aura 20 წმ-იანი ლოდინი გაითიშა; განმეორებით გავიდა, aura_check გადის (flake).
- ჰოროსკოპი, მიზეზი: ვიდეო-სცენა სიგანეზე ჯდება და სიმაღლეში ცენტრირდება; მოკლე ეკრანზე (360x560..600, 320x568) ზედა ~25-45px იჭრებოდა და Aries/Scorpio მედალიონები ეკრანს სცილდებოდა. გასწორება: horo.json `pin:"top"` + living.js: სცენა ზემოდან ეწყობა, ქვემოდან იჭრება (Medea-ს კაბა). ზოგადი სცენები არ შეცვლილა.
- horo_check ახლა: 358x800, 360x780, 412x915, 358x640, 360x560, 360x600, 360x680, 393x700, 412x760, 320x568 x FULL/LITE, დახურული და ღია წაკითხვით. ვარდება, თუ მედალიონის ცენტრი ეკრანს გარეთაა ან ხილულია <75%, ან მას ფარავს სხვა ელემენტი, ან სცენის ზედა y<0. (ფერადი რგოლის მარჯვენა კიდე Cancer/Libra-სთვის ყველა ტელეფონზე რამდენიმე px-ით გადადის - ეს ნახატის კიდეა, 75%-იანი ზღვარი ამას უშვებს.) სურათები: dist/motion/room2/horo/360x600-* და 360x680-*.
- შედეგი: horo_check 20/20 კომბინაცია ok; pytest 291 passed, 2 skipped; build_frontend ok.
