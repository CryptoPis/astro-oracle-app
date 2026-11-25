"""The privacy policy and the terms of use as our own pages: /privacy and /terms, in every registered language (?lang=,
else the browser's language, else English). ka / en / ru are written here; the later languages come from
app/locales/<code>.json ("legal": a machine translation marked as such at the top until a native speaker reviews it). Written from docs/legal/ and checked against the code on 2026-11-25 (version v1).

Only what the code does is promised here: the photo path (practices2.vision: re-encoded in memory, sent to Groq, never
stored), the erasure (services/erasure.py, /delete_me), the share cards (api/share.py: memory only, one hour), the refunds
(services/stars.refund). The contact is SUPPORT_CONTACT; empty = an honest "being set up". A lawyer reviews it before v2.
"""
import html

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app.config import get_settings
from app.i18n import LANGUAGES
from app.locales import section

router = APIRouter(tags=["legal"])

VERSION, DATE = "v1", "2026-11-25"

# A string block is a paragraph; a list block is a bulleted list. {bot}, {contact}, {privacy} are filled in at render.
T = {
    "en": {
        "names": {"privacy": "Privacy policy", "terms": "Terms of use"},
        "version": "Version", "updated": "updated", "back": "Back to Astro Room", "none": "being set up",
        "privacy": [
            (None, ["Astro Room (the Telegram bot @{bot} and its Mini App) offers readings for entertainment and self-reflection. "
                    "This page says what we store, why, who else handles it, and how you delete it."]),
            ("1. What we store", [[
                "<b>Your Telegram account:</b> user id, first name, username, profile-photo link, language, and whether you have Telegram Premium. Telegram sends these when you open the app.",
                "<b>Birth data:</b> date of birth (needed for a horoscope), and if you give them, time and city of birth. For the city we also store the coordinates and time zone we look up.",
                "<b>Your device's time zone</b>, so your day starts at your midnight.",
                "<b>Your readings:</b> type, date, the result, and what you typed into them (for example a tarot question, a partner's birth date and name).",
                "<b>Your dream journal:</b> the dreams you save and their readings.",
                "<b>Coins and game data:</b> coin balance and history, streak, daily counters, invites and quests.",
                "<b>Payments (when enabled):</b> Telegram's payment id, the pack, the amount in Telegram Stars and the date. We never see card details: Telegram handles the payment.",
            ], "Messages to the AI astrologer are sent to the AI for the answer and are not stored. "
               "We do not sell your data and do not use it for advertising."]),
            ("2. Aura and coffee photos", [
                "A photo is used only for its reading. Our server re-encodes it in memory (location and camera data are removed) and sends it to "
                "<b>Groq, our AI provider in the USA</b>, which writes the reading. <b>We do not store the photo</b>, only the text of the result. "
                "Groq handles the image under its own terms.",
                "For the aura reading only the live front camera is used. The check that a live face turns left and right runs on your phone, "
                "and those frames do not leave it; only the one frame the reading needs is sent.",
                "Before you take a photo, the app says this in one line. By sending the photo you agree to it.",
                "A story card you choose to share is kept in our server's memory for up to one hour, then deleted."]),
            ("3. Who else handles your data", [[
                "<b>Telegram</b>: the messenger, your account, and payments.",
                "<b>Groq</b> (USA): the AI that writes the readings. It receives the text of your request, the facts of your birth chart, and the photo for photo readings.",
                "<b>Neon</b>: our database.",
                "<b>Render</b>: our server and its logs (IP address and request details).",
                "<b>Open-Meteo</b>: finds the coordinates of your birth city. It receives only the city name.",
                "<b>Google Fonts</b>: your device loads the app's fonts from Google, which sees your IP address.",
                "<b>cron-job.org</b>: starts the morning message on time. It receives no personal data.",
            ], "Some of these companies are outside your country."]),
            ("4. How long we keep it", [[
                "Account, readings and dream journal: until you delete them.",
                "Server logs: as long as our hosting provider keeps them.",
                "Database backups: we keep the latest few. Deleted data disappears from them as they are replaced.",
                "Coin and payment records are kept for accounting, without your name or Telegram id.",
            ]]),
            ("5. Delete your data", [
                "Send <b>/delete_me</b> to the bot and confirm. This removes at once your profile, birth details, readings and dream journal. Coins left on your balance are lost.",
                "What remains is anonymous: coin and payment records with a random number instead of your id, and a one-way code that only stops the welcome gift from being taken twice.",
                "You can delete a single dream in the app, and see or change your details on your profile page. For a copy of your data, or any question, write to {contact}."]),
            ("6. Age", ["Astro Room is for people aged <b>16 or older</b>, or the age of digital consent where you live, if that is higher. "
                        "If you think a younger child uses it, write to {contact} and we will delete the data."]),
            ("7. Security", ["Every request from the app is checked against Telegram's signature, traffic uses HTTPS, use is rate-limited, "
                             "and secrets are kept out of the code. No system is perfectly safe: if you find a problem, write to {contact}."]),
            ("8. Contact and changes", ["Contact: {contact}. When the service changes we update this page and its version."]),
        ],
        "terms": [
            (None, ["These terms apply to Astro Room (the Telegram bot @{bot} and its Mini App). By using it you agree to them."]),
            ("1. What this is", [
                "Astro Room offers tarot, horoscopes, dream readings, numerology, aura and coffee readings <b>for entertainment and self-reflection only</b>. "
                "Readings are written with the help of artificial intelligence. They are <b>not predictions and not medical, psychological, legal or financial advice</b>, and they can be wrong.",
                "Do not make health, money, legal or safety decisions because of a reading: ask a qualified professional. If you are in distress or danger, call your local emergency number."]),
            ("2. Who may use it", ["You must be <b>16 or older</b>, or the age of digital consent where you live, if that is higher. "
                                   "You are responsible for what you type and upload. Do not upload photos of other people without their permission, or anything illegal."]),
            ("3. Your account", ["Your account is your Telegram account. You can delete your data at any time with <b>/delete_me</b> (see the {privacy})."]),
            ("4. Coins", [
                "Coins are a <b>virtual in-app token</b>. They have <b>no cash value</b>, are not money, and <b>cannot be withdrawn, sold, exchanged for money or transferred</b>.",
                "You earn them (welcome gift, daily chest, streaks, quests, invites, sharing) or, when purchases are enabled, buy them with Telegram Stars, and you spend them on readings. "
                "We may change prices, rewards and limits, and may remove coins gained by cheating, automation, several accounts or errors. Coins end when your data is deleted or the service closes."]),
            ("5. Purchases and refunds", [
                "Purchases are made with <b>Telegram Stars</b> inside Telegram. The coins are digital content, credited at once.",
                "Refunds follow <b>Telegram's rules for Stars</b> and the consumer law that applies to you. To ask for one, send <b>/paysupport</b> to the bot or write to {contact}, with the date and the pack. "
                "A refund returns the Stars and takes back the coins that purchase credited (your balance never goes below zero)."]),
            ("6. Fair use", ["No bots or scripts, no attempts to get around limits or farm coins, no attacks on the service, no abuse of people or of the AI. "
                             "We may limit or block accounts that do this."]),
            ("7. Content", ["The app, its art, texts and code belong to us or our licensors. Readings are for your personal use. "
                            "What you write stays yours; you allow us to process it to give you the service."]),
            ("8. Availability", ["The service depends on hosting and third-party AI. It can be slow, unavailable or change. We may change or end features, with a notice in the app when practical."]),
            ("9. Liability", ["The service is provided \"as is\". As far as the law allows, we are not liable for decisions you make because of readings or for losses from downtime. "
                              "Nothing here limits rights you have by law that cannot be limited."]),
            ("10. Changes and contact", ["We may update these terms; the version and date are at the top. Using the service after a change means you accept it. Contact: {contact}."]),
        ],
    },
    "ka": {
        "names": {"privacy": "კონფიდენციალურობის პოლიტიკა", "terms": "გამოყენების პირობები"},
        "version": "ვერსია", "updated": "განახლდა", "back": "Astro Room-ში დაბრუნება", "none": "მზადდება",
        "privacy": [
            (None, ["Astro Room (Telegram-ის ბოტი @{bot} და მისი Mini App) გთავაზობს მკითხაობას გართობისა და საკუთარ თავზე დაფიქრებისთვის. "
                    "ამ გვერდზე წერია, რას ვინახავთ, რისთვის, ვის გადაეცემა და როგორ წაშალო."]),
            ("1. რას ვინახავთ", [[
                "<b>შენი Telegram ანგარიში:</b> მომხმარებლის id, სახელი, username, პროფილის ფოტოს ბმული, ენა და გაქვს თუ არა Telegram Premium. ამას Telegram გვიგზავნის, როცა აპს ხსნი.",
                "<b>დაბადების მონაცემები:</b> დაბადების თარიღი (ჰოროსკოპისთვის საჭიროა) და, თუ მიუთითებ, დაბადების დრო და ქალაქი. ქალაქისთვის ვინახავთ მის კოორდინატებსა და დროის სარტყელს.",
                "<b>შენი მოწყობილობის დროის სარტყელი</b>, რომ შენი დღე შენს შუაღამეზე დაიწყოს.",
                "<b>შენი მკითხაობები:</b> სახე, თარიღი, შედეგი და რაც მათში ჩაწერე (მაგ. ტაროს კითხვა, პარტნიორის დაბადების თარიღი და სახელი).",
                "<b>სიზმრების დღიური:</b> სიზმრები, რომლებსაც ინახავ, და მათი ახსნა.",
                "<b>მონეტები და თამაშის მონაცემები:</b> ბალანსი და ისტორია, სერია, დღიური მთვლელები, მოწვევები და დავალებები.",
                "<b>გადახდები (როცა ჩაირთვება):</b> Telegram-ის გადახდის id, პაკეტი, თანხა Telegram Stars-ში და თარიღი. ბარათის მონაცემებს ვერ ვხედავთ: გადახდას Telegram ამუშავებს.",
            ], "AI ასტროლოგთან გაგზავნილი შეტყობინებები პასუხისთვის AI-ს გადაეცემა და არ ინახება. "
               "შენს მონაცემებს არ ვყიდით და რეკლამისთვის არ ვიყენებთ."]),
            ("2. აურისა და ყავის ფოტოები", [
                "ფოტო მხოლოდ თავისი მკითხაობისთვის გამოიყენება. ჩვენი სერვერი მას მეხსიერებაში გადაამუშავებს (მდებარეობა და კამერის მონაცემები იშლება) და უგზავნის "
                "<b>Groq-ს, ჩვენს AI პროვაიდერს აშშ-ში</b>, რომელიც მკითხაობას წერს. <b>ფოტოს არ ვინახავთ</b>, მხოლოდ შედეგის ტექსტს. "
                "Groq სურათს საკუთარი წესებით ამუშავებს.",
                "აურისთვის მხოლოდ ცოცხალი წინა კამერა გამოიყენება. შემოწმება, რომ ცოცხალი სახე მარცხნივ და მარჯვნივ ბრუნავს, შენს ტელეფონზე ხდება "
                "და ეს კადრები ტელეფონს არ ტოვებს; იგზავნება მხოლოდ ერთი კადრი, რომელიც მკითხაობას სჭირდება.",
                "ფოტოს გადაღებამდე აპი ამას ერთი ხაზით გეუბნება. ფოტოს გაგზავნით ეთანხმები.",
                "Story-ბარათი, რომელსაც გაზიარებას ირჩევ, ჩვენი სერვერის მეხსიერებაში მაქსიმუმ ერთი საათი ინახება, მერე იშლება."]),
            ("3. ვის გადაეცემა შენი მონაცემები", [[
                "<b>Telegram</b>: მესენჯერი, შენი ანგარიში და გადახდები.",
                "<b>Groq</b> (აშშ): AI, რომელიც მკითხაობას წერს. იღებს შენი მოთხოვნის ტექსტს, შენი ნატალური რუკის ფაქტებს და ფოტოს ფოტო-მკითხაობისთვის.",
                "<b>Neon</b>: ჩვენი მონაცემთა ბაზა.",
                "<b>Render</b>: ჩვენი სერვერი და მისი ჟურნალები (IP მისამართი და მოთხოვნის დეტალები).",
                "<b>Open-Meteo</b>: პოულობს დაბადების ქალაქის კოორდინატებს. იღებს მხოლოდ ქალაქის სახელს.",
                "<b>Google Fonts</b>: შენი მოწყობილობა აპის შრიფტებს Google-დან ტვირთავს, რომელიც შენს IP მისამართს ხედავს.",
                "<b>cron-job.org</b>: დილის შეტყობინებას დროზე რთავს. პირად მონაცემებს არ იღებს.",
            ], "ზოგი ამ კომპანიიდან შენი ქვეყნის გარეთაა."]),
            ("4. რამდენ ხანს ვინახავთ", [[
                "ანგარიში, მკითხაობები და სიზმრების დღიური: სანამ არ წაშლი.",
                "სერვერის ჟურნალები: რამდენ ხანსაც ჰოსტინგ-პროვაიდერი ინახავს.",
                "ბაზის სარეზერვო ასლები: ვინახავთ ბოლო რამდენიმეს. წაშლილი მონაცემები მათგან ქრება, როცა ასლები იცვლება.",
                "მონეტებისა და გადახდების ჩანაწერები ბუღალტერიისთვის ინახება, შენი სახელისა და Telegram id-ის გარეშე.",
            ]]),
            ("5. მონაცემების წაშლა", [
                "გაუგზავნე ბოტს <b>/delete_me</b> და დაადასტურე. ერთბაშად იშლება შენი პროფილი, დაბადების მონაცემები, მკითხაობები და სიზმრების დღიური. ბალანსზე დარჩენილი მონეტები იკარგება.",
                "რჩება მხოლოდ ანონიმური: მონეტებისა და გადახდების ჩანაწერები შემთხვევითი ნომრით შენი id-ის ნაცვლად და ცალმხრივი კოდი, რომელიც მხოლოდ იმას აფერხებს, რომ მისასალმებელი საჩუქარი ორჯერ არ აიღო.",
                "ცალკე სიზმრის წაშლა აპში შეგიძლია, ხოლო შენი მონაცემების ნახვა და შეცვლა პროფილის გვერდზე. მონაცემების ასლისთვის ან ნებისმიერი კითხვისთვის მოგვწერე: {contact}."]),
            ("6. ასაკი", ["Astro Room განკუთვნილია <b>16 წლის და უფროსი</b> ადამიანებისთვის, ან შენს ქვეყანაში ციფრული თანხმობის ასაკისთვის, თუ ის მეტია. "
                          "თუ ფიქრობ, რომ აპს უფრო პატარა ბავშვი იყენებს, მოგვწერე {contact} და მონაცემებს წავშლით."]),
            ("7. უსაფრთხოება", ["აპიდან ყოველი მოთხოვნა Telegram-ის ხელმოწერით მოწმდება, კავშირი HTTPS-ით მიდის, გამოყენებას ლიმიტები აქვს, "
                                "საიდუმლო გასაღებები კი კოდში არ ინახება. სრულად დაცული სისტემა არ არსებობს: თუ პრობლემას იპოვი, მოგვწერე {contact}."]),
            ("8. კონტაქტი და ცვლილებები", ["კონტაქტი: {contact}. როცა სერვისი იცვლება, ამ გვერდს და მის ვერსიას ვანახლებთ."]),
        ],
        "terms": [
            (None, ["ეს პირობები ეხება Astro Room-ს (Telegram-ის ბოტი @{bot} და მისი Mini App). მისი გამოყენებით ეთანხმები მათ."]),
            ("1. რა არის ეს", [
                "Astro Room გთავაზობს ტაროს, ჰოროსკოპებს, სიზმრების ახსნას, ნუმეროლოგიას, აურისა და ყავის მკითხაობას <b>მხოლოდ გართობისა და საკუთარ თავზე დაფიქრებისთვის</b>. "
                "მკითხაობები ხელოვნური ინტელექტის დახმარებით იწერება. ისინი <b>არ არის წინასწარმეტყველება და არ არის სამედიცინო, ფსიქოლოგიური, იურიდიული ან ფინანსური რჩევა</b> და შეიძლება მცდარი იყოს.",
                "ჯანმრთელობის, ფულის, სამართლის ან უსაფრთხოების გადაწყვეტილებებს მკითხაობის გამო ნუ მიიღებ: მიმართე კვალიფიციურ სპეციალისტს. თუ გიჭირს ან საფრთხეში ხარ, დარეკე გადაუდებელი დახმარების ნომერზე (საქართველოში 112)."]),
            ("2. ვის შეუძლია გამოყენება", ["უნდა იყო <b>16 წლის ან უფროსი</b>, ან შენს ქვეყანაში ციფრული თანხმობის ასაკის, თუ ის მეტია. "
                                            "პასუხისმგებელი ხარ იმაზე, რასაც წერ და ტვირთავ. ნუ ატვირთავ სხვა ადამიანების ფოტოებს მათი ნებართვის გარეშე, ან რაიმე უკანონოს."]),
            ("3. შენი ანგარიში", ["შენი ანგარიში შენი Telegram ანგარიშია. მონაცემების წაშლა ნებისმიერ დროს შეგიძლია ბრძანებით <b>/delete_me</b> (იხ. {privacy})."]),
            ("4. მონეტები", [
                "მონეტები <b>აპის ვირტუალური ჟეტონია</b>. მათ <b>ფულადი ღირებულება არ აქვს</b>, ფული არ არის და <b>მათი გატანა, გაყიდვა, ფულზე გადაცვლა ან სხვისთვის გადაცემა არ შეიძლება</b>.",
                "მათ იღებ (მისასალმებელი საჩუქარი, დღის სკივრი, სერიები, დავალებები, მოწვევები, გაზიარება) ან, როცა შეძენა ჩაირთვება, ყიდულობ Telegram Stars-ით და ხარჯავ მკითხაობებზე. "
                "შეიძლება შევცვალოთ ფასები, ჯილდოები და ლიმიტები და მოვხსნათ მონეტები, რომლებიც თაღლითობით, ავტომატიზაციით, რამდენიმე ანგარიშით ან შეცდომით იქნა მიღებული. მონეტები ქრება, როცა მონაცემები იშლება ან სერვისი იხურება."]),
            ("5. შეძენა და თანხის დაბრუნება", [
                "შეძენა ხდება <b>Telegram Stars-ით</b> Telegram-ის შიგნით. მონეტები ციფრული შინაარსია და მაშინვე ერიცხება.",
                "თანხის დაბრუნება ექვემდებარება <b>Telegram-ის წესებს Stars-ისთვის</b> და შენთვის მოქმედ მომხმარებელთა უფლებების კანონს. მოსათხოვად გაუგზავნე ბოტს <b>/paysupport</b> ან მოგვწერე {contact}, თარიღისა და პაკეტის მითითებით. "
                "დაბრუნებისას Stars გიბრუნდება და იმ შეძენით დარიცხული მონეტები გეჭრება (ბალანსი ნულზე ქვემოთ არ ჩადის)."]),
            ("6. პატიოსანი გამოყენება", ["არანაირი ბოტები ან სკრიპტები, ლიმიტების გვერდის ავლა ან მონეტების „ფარმვა“, სერვისზე შეტევა, ადამიანების ან AI-ს ბოროტად გამოყენება. "
                                          "ასეთ ანგარიშებს შეიძლება შევუზღუდოთ ან დავბლოკოთ."]),
            ("7. შინაარსი", ["აპი, მისი ხელოვნება, ტექსტები და კოდი ჩვენ ან ჩვენს ლიცენზიარებს ეკუთვნის. მკითხაობები შენი პირადი გამოყენებისთვისაა. "
                             "რასაც წერ, შენია; გვაძლევ ნებას, დავამუშაოთ, რომ სერვისი მოგაწოდოთ."]),
            ("8. ხელმისაწვდომობა", ["სერვისი ჰოსტინგსა და გარე AI-ზეა დამოკიდებული. შეიძლება ნელი, მიუწვდომელი იყოს ან შეიცვალოს. შეიძლება ფუნქციები შევცვალოთ ან დავხუროთ, შესაძლებლობისას აპში გაფრთხილებით."]),
            ("9. პასუხისმგებლობა", ["სერვისი მოწოდებულია „როგორც არის“. კანონით დაშვებულ ფარგლებში არ ვაგებთ პასუხს გადაწყვეტილებებზე, რომლებსაც მკითხაობის გამო იღებ, ან შეფერხებით მიყენებულ ზარალზე. "
                                    "აქ არაფერი ზღუდავს შენს უფლებებს, რომელთა შეზღუდვაც კანონით არ შეიძლება."]),
            ("10. ცვლილებები და კონტაქტი", ["შეიძლება ეს პირობები განვაახლოთ; ვერსია და თარიღი ზემოთ წერია. ცვლილების შემდეგ სერვისის გამოყენება ნიშნავს, რომ ეთანხმები. კონტაქტი: {contact}."]),
        ],
    },
    "ru": {
        "names": {"privacy": "Политика конфиденциальности", "terms": "Условия использования"},
        "version": "Версия", "updated": "обновлено", "back": "Назад в Astro Room", "none": "готовится",
        "privacy": [
            (None, ["Astro Room (Telegram-бот @{bot} и его Mini App) предлагает чтения для развлечения и размышлений о себе. "
                    "Здесь написано, что мы храним, зачем, кому это передаётся и как это удалить."]),
            ("1. Что мы храним", [[
                "<b>Твой аккаунт Telegram:</b> id пользователя, имя, username, ссылка на фото профиля, язык и есть ли у тебя Telegram Premium. Это присылает Telegram, когда ты открываешь приложение.",
                "<b>Данные рождения:</b> дата рождения (нужна для гороскопа) и, если укажешь, время и город рождения. Для города мы храним его координаты и часовой пояс.",
                "<b>Часовой пояс твоего устройства</b>, чтобы твой день начинался в твою полночь.",
                "<b>Твои чтения:</b> вид, дата, результат и то, что ты в них написал(а) (например, вопрос к таро, дата рождения и имя партнёра).",
                "<b>Дневник снов:</b> сны, которые ты сохраняешь, и их толкования.",
                "<b>Монеты и игровые данные:</b> баланс и история монет, серия, дневные счётчики, приглашения и задания.",
                "<b>Платежи (когда включены):</b> id платежа Telegram, пакет, сумма в Telegram Stars и дата. Данные карты мы не видим: платёж проводит Telegram.",
            ], "Сообщения ИИ-астрологу передаются ИИ для ответа и не сохраняются. "
               "Мы не продаём твои данные и не используем их для рекламы."]),
            ("2. Фото для ауры и кофе", [
                "Фото используется только для своего чтения. Наш сервер перекодирует его в памяти (данные о месте и камере удаляются) и отправляет "
                "<b>Groq, нашему ИИ-провайдеру в США</b>, который пишет чтение. <b>Мы не храним фото</b>, только текст результата. "
                "Groq обрабатывает изображение по своим правилам.",
                "Для ауры используется только живая фронтальная камера. Проверка, что живое лицо поворачивается влево и вправо, идёт на твоём телефоне, "
                "и эти кадры его не покидают; отправляется только один кадр, нужный для чтения.",
                "Перед снимком приложение говорит об этом одной строкой. Отправляя фото, ты соглашаешься.",
                "Story-карточка, которой ты решаешь поделиться, хранится в памяти нашего сервера не больше часа, затем удаляется."]),
            ("3. Кому передаются данные", [[
                "<b>Telegram</b>: мессенджер, твой аккаунт и платежи.",
                "<b>Groq</b> (США): ИИ, который пишет чтения. Получает текст твоего запроса, факты твоей натальной карты и фото для фото-чтений.",
                "<b>Neon</b>: наша база данных.",
                "<b>Render</b>: наш сервер и его журналы (IP-адрес и детали запросов).",
                "<b>Open-Meteo</b>: находит координаты города рождения. Получает только название города.",
                "<b>Google Fonts</b>: твоё устройство загружает шрифты приложения у Google, который видит твой IP-адрес.",
                "<b>cron-job.org</b>: вовремя запускает утреннее сообщение. Личных данных не получает.",
            ], "Некоторые из этих компаний находятся за пределами твоей страны."]),
            ("4. Как долго мы храним", [[
                "Аккаунт, чтения и дневник снов: пока ты их не удалишь.",
                "Журналы сервера: столько, сколько их хранит хостинг-провайдер.",
                "Резервные копии базы: мы храним несколько последних. Удалённые данные исчезают из них по мере замены копий.",
                "Записи о монетах и платежах хранятся для бухгалтерии, без твоего имени и id Telegram.",
            ]]),
            ("5. Удаление данных", [
                "Отправь боту <b>/delete_me</b> и подтверди. Сразу удаляются твой профиль, данные рождения, чтения и дневник снов. Монеты на балансе сгорают.",
                "Остаётся только анонимное: записи о монетах и платежах со случайным номером вместо твоего id и односторонний код, который лишь не даёт получить приветственный подарок дважды.",
                "Отдельный сон можно удалить в приложении, а свои данные посмотреть и изменить на странице профиля. За копией данных или с любым вопросом пиши: {contact}."]),
            ("6. Возраст", ["Astro Room предназначен для людей <b>от 16 лет</b> или от возраста цифрового согласия в твоей стране, если он выше. "
                            "Если ты думаешь, что приложением пользуется ребёнок младше, напиши {contact}, и мы удалим данные."]),
            ("7. Безопасность", ["Каждый запрос из приложения проверяется подписью Telegram, связь идёт по HTTPS, у использования есть лимиты, "
                                 "а секретные ключи не хранятся в коде. Полностью защищённых систем нет: если найдёшь проблему, напиши {contact}."]),
            ("8. Контакт и изменения", ["Контакт: {contact}. Когда сервис меняется, мы обновляем эту страницу и её версию."]),
        ],
        "terms": [
            (None, ["Эти условия относятся к Astro Room (Telegram-бот @{bot} и его Mini App). Пользуясь им, ты с ними соглашаешься."]),
            ("1. Что это", [
                "Astro Room предлагает таро, гороскопы, толкование снов, нумерологию, чтения ауры и кофе <b>только для развлечения и размышлений о себе</b>. "
                "Чтения пишутся с помощью искусственного интеллекта. Это <b>не предсказания и не медицинский, психологический, юридический или финансовый совет</b>, и они могут ошибаться.",
                "Не принимай решений о здоровье, деньгах, праве или безопасности из-за чтения: обратись к специалисту. Если тебе плохо или ты в опасности, звони в местную экстренную службу."]),
            ("2. Кто может пользоваться", ["Тебе должно быть <b>16 лет или больше</b>, либо столько, сколько требует возраст цифрового согласия в твоей стране, если он выше. "
                                           "Ты отвечаешь за то, что пишешь и загружаешь. Не загружай фото других людей без их разрешения и ничего незаконного."]),
            ("3. Твой аккаунт", ["Твой аккаунт — это твой аккаунт Telegram. Удалить данные можно в любой момент командой <b>/delete_me</b> (см. {privacy})."]),
            ("4. Монеты", [
                "Монеты — <b>виртуальный жетон приложения</b>. У них <b>нет денежной стоимости</b>, это не деньги, и их <b>нельзя вывести, продать, обменять на деньги или передать</b> другому.",
                "Ты получаешь их (приветственный подарок, дневной сундук, серии, задания, приглашения, репосты) или, когда покупки включены, покупаешь за Telegram Stars и тратишь на чтения. "
                "Мы можем менять цены, награды и лимиты и списывать монеты, полученные обманом, автоматизацией, несколькими аккаунтами или из-за ошибок. Монеты пропадают при удалении данных или закрытии сервиса."]),
            ("5. Покупки и возвраты", [
                "Покупки делаются за <b>Telegram Stars</b> внутри Telegram. Монеты — цифровой контент, они зачисляются сразу.",
                "Возвраты подчиняются <b>правилам Telegram для Stars</b> и закону о защите прав потребителей, который к тебе применим. Чтобы попросить возврат, отправь боту <b>/paysupport</b> или напиши {contact}, указав дату и пакет. "
                "При возврате Stars возвращаются, а монеты, зачисленные этой покупкой, списываются (баланс не уходит ниже нуля)."]),
            ("6. Честное использование", ["Никаких ботов и скриптов, обхода лимитов или «фарма» монет, атак на сервис, злоупотребления людьми или ИИ. "
                                           "Такие аккаунты мы можем ограничить или заблокировать."]),
            ("7. Контент", ["Приложение, его графика, тексты и код принадлежат нам или нашим лицензиарам. Чтения — для твоего личного пользования. "
                            "То, что ты пишешь, остаётся твоим; ты разрешаешь нам обрабатывать это, чтобы предоставлять сервис."]),
            ("8. Доступность", ["Сервис зависит от хостинга и стороннего ИИ. Он может работать медленно, быть недоступен или меняться. Мы можем менять или закрывать функции, по возможности с уведомлением в приложении."]),
            ("9. Ответственность", ["Сервис предоставляется «как есть». В пределах, разрешённых законом, мы не отвечаем за решения, принятые из-за чтений, и за потери от простоя. "
                                    "Ничто здесь не ограничивает права, которые по закону ограничить нельзя."]),
            ("10. Изменения и контакт", ["Мы можем обновлять эти условия; версия и дата указаны вверху. Пользуясь сервисом после изменения, ты их принимаешь. Контакт: {contact}."]),
        ],
    },
}

for _code, _texts in section("legal").items():
    T.setdefault(_code, _texts)
LANGS = tuple(c for c in LANGUAGES if c in T)   # the registry's order; a language needs its texts here first

# Devanagari is not in the Google fonts the pages load: our own subset (static/fonts), fetched only for Hindi text
DEVANAGARI = ("@font-face{font-family:'Noto Serif Devanagari';font-weight:400 600;font-display:swap;"
              "src:url(/static/fonts/noto-serif-devanagari.woff2) format('woff2');unicode-range:U+0900-097F,U+200C-200D,U+25CC}")

CSS = """
:root{color-scheme:dark;--bg:#120d09;--ink:#eadfca;--muted:#b9a88a;--gold:#d8b25e;--line:rgba(216,178,94,.25)}
*{box-sizing:border-box}
body{margin:0;background:var(--bg) radial-gradient(ellipse at 50% -10%,#2a1c10 0,transparent 60%) no-repeat;color:var(--ink);
  font:400 16px/1.6 "Noto Serif Georgian","Cormorant","Noto Serif Devanagari",Georgia,serif;-webkit-text-size-adjust:100%}
main{max-width:680px;margin:0 auto;padding:28px 18px 56px}
h1{font:600 1.9rem/1.2 "Cormorant","Noto Serif Georgian","Noto Serif Devanagari",Georgia,serif;color:var(--gold);margin:6px 0 4px}
h2{font:600 1.15rem/1.3 "Cormorant","Noto Serif Georgian","Noto Serif Devanagari",Georgia,serif;color:var(--gold);margin:28px 0 6px;letter-spacing:.02em}
p,li{margin:8px 0}
ul{padding-left:1.2em}
b{color:#f4e7cc;font-weight:600}
.top{display:flex;justify-content:space-between;align-items:center;gap:12px;font-size:.88rem;color:var(--muted)}
.langs a{color:var(--muted);text-decoration:none;margin-left:10px;padding:2px 4px;border-bottom:1px solid transparent}
.langs a[aria-current]{color:var(--gold);border-color:var(--gold)}
.meta{color:var(--muted);font-size:.85rem;margin:0 0 18px;padding-bottom:14px;border-bottom:1px solid var(--line)}
.notice{font-size:.85rem;color:var(--muted);border-left:2px solid var(--line);padding-left:10px}
:lang(hi) p,:lang(hi) li{line-height:1.75}
.other{margin-top:36px;padding-top:14px;border-top:1px solid var(--line);font-size:.92rem}
a{color:var(--gold)}
"""

FONTS = ("https://fonts.googleapis.com/css2?family=Cormorant:wght@500;600&family=Noto+Serif+Georgian:wght@400;600&display=swap")


def pick_lang(request: Request, lang: str | None) -> str:
    if lang in LANGS:
        return lang
    for part in request.headers.get("accept-language", "").split(","):
        code = part.split(";")[0].strip()[:2].lower()
        if code in LANGS:
            return code
    return "en"


def render(which: str, lang: str) -> str:
    L, s = T[lang], get_settings()
    contact = html.escape(s.support_contact.strip()) or f"<i>({L['none']})</i>"
    other = "terms" if which == "privacy" else "privacy"
    fill = {"bot": html.escape(s.bot_username), "contact": contact,
            "privacy": f'<a href="/privacy?lang={lang}">{L["names"]["privacy"]}</a>'}
    out = []
    for head, blocks in L[which]:
        if head:
            out.append(f"<h2>{head}</h2>")
        for b in blocks:
            if isinstance(b, list):
                out.append("<ul>" + "".join(f"<li>{x.format(**fill)}</li>" for x in b) + "</ul>")
            else:
                out.append(f"<p>{b.format(**fill)}</p>")
    langs = "".join(f'<a href="?lang={c}" hreflang="{c}"{" aria-current=page" if c == lang else ""}>{c.upper()}</a>' for c in LANGS)
    title = L["names"][which]
    return (f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} · Astro Room</title>'
            f'<link rel="stylesheet" href="{FONTS}"><style>{DEVANAGARI}{CSS}</style></head><body><main>'
            f'<div class="top"><span>Astro Room</span><nav class="langs">{langs}</nav></div>'
            f'<h1>{title}</h1><p class="meta">{L["version"]} {VERSION} · {L["updated"]} {DATE}</p>'
            + (f'<p class="notice">{L["notice"]}</p>' if L.get("notice") else "")
            + "".join(out) +
            f'<p class="other"><a href="/{other}?lang={lang}">{L["names"][other]}</a> · '
            f'<a href="https://t.me/{html.escape(s.bot_username)}">{L["back"]}</a></p></main></body></html>')


def _page(which: str, request: Request, lang: str | None) -> HTMLResponse:
    return HTMLResponse(render(which, pick_lang(request, lang)),
                        headers={"Cache-Control": "public, max-age=600", "Vary": "Accept-Language"})


@router.get("/privacy", include_in_schema=False)
async def privacy(request: Request, lang: str | None = None):
    return _page("privacy", request, lang)


@router.get("/terms", include_in_schema=False)
async def terms(request: Request, lang: str | None = None):
    return _page("terms", request, lang)
