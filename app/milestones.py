"""
The built-in list of typical milestones, newborn to school age.

Two sorts of entry:

* Developmental ones carry a typical age window in months (`from_m`..`to_m`)
  and where it comes from:
    - "who": WHO Motor Development Study windows (1st-99th percentile of
      healthy children), e.g. walking alone 8.2-17.6 months.
    - "cdc": CDC "Learn the Signs. Act Early." (2022) checklists. `to_m` is the
      checklist age, by which *most* (75%+) children do it; `from_m` is the
      previous checklist age, i.e. only a rough "start looking around here".
    - "approx": a commonly quoted rough range with no single source.
* Keepsakes ("first haircut", "first snow") have no window - they only say
  roughly when the app should start suggesting them (`from_m`), and nothing is
  ever "late".

Keys are stored in the database: never rename or reuse one. Adding is free.
"""

CATEGORIES = [
    {"key": "firsts", "icon": "✨", "en": "Firsts & keepsakes", "uk": "Перші рази"},
    {"key": "motor", "icon": "🤸", "en": "Movement", "uk": "Рух"},
    {"key": "hands", "icon": "✋", "en": "Hands & play", "uk": "Руки та гра"},
    {"key": "language", "icon": "💬", "en": "Talking", "uk": "Мовлення"},
    {"key": "social", "icon": "😊", "en": "Feelings & people", "uk": "Емоції та люди"},
    {"key": "thinking", "icon": "🧠", "en": "Thinking", "uk": "Мислення"},
    {"key": "self", "icon": "🥄", "en": "Doing it myself", "uk": "Самостійність"},
]

# key, category, icon, from_m, to_m (None = keepsake), source, EN, UK
_ROWS = [
    # ---- keepsakes ----
    ("came_home", "firsts", "🏠", 0, None, None, "Came home", "Приїзд додому"),
    ("first_bath", "firsts", "🛁", 0, None, None, "First bath", "Перше купання"),
    ("cord_off", "firsts", "🎀", 0, None, None, "Umbilical cord fell off", "Відпала пуповина"),
    ("first_walk_outside", "firsts", "🌤️", 0, None, None, "First walk outside", "Перша прогулянка"),
    ("met_grandparents", "firsts", "👵", 0, None, None, "Met the grandparents", "Знайомство з бабусею й дідусем"),
    ("first_visit", "firsts", "🚗", 0, None, None, "First visit to friends", "Перший візит у гості"),
    ("first_trip", "firsts", "🧳", 1, None, None, "First trip away", "Перша подорож"),
    ("slept_through", "firsts", "🌙", 2, None, None, "First full night of sleep", "Перша ніч без пробуджень"),
    ("first_swim", "firsts", "🏊", 2, None, None, "First time in a pool or the sea", "Перше плавання"),
    ("first_flight", "firsts", "✈️", 2, None, None, "First flight", "Перший політ"),
    ("first_christmas", "firsts", "🎄", 0, None, None, "First Christmas", "Перше Різдво"),
    ("first_snow", "firsts", "❄️", 1, None, None, "First snow", "Перший сніг"),
    ("first_sea", "firsts", "🌊", 2, None, None, "Saw the sea", "Побачили море"),
    ("own_room", "firsts", "🛏️", 4, None, None, "First night in own room", "Перша ніч у своїй кімнаті"),
    ("first_haircut", "firsts", "💇", 6, None, None, "First haircut", "Перша стрижка"),
    ("first_shoes", "firsts", "👟", 9, None, None, "First shoes", "Перше взуття"),
    ("first_birthday", "firsts", "🎂", 11, None, None, "First birthday", "Перший день народження"),
    ("first_friend", "firsts", "🧑‍🤝‍🧑", 18, None, None, "First friend", "Перший друг"),
    ("first_kindergarten", "firsts", "🎒", 10, None, None, "First day at nursery or kindergarten", "Перший день у садочку"),
    ("first_cinema", "firsts", "🎬", 30, None, None, "First film at the cinema", "Перший похід у кіно"),
    ("first_school", "firsts", "🏫", 60, None, None, "First day of school", "Перший день у школі"),
    ("tooth_first", "firsts", "🦷", 4, 15, "approx", "First tooth", "Перший зуб"),
    ("tooth_lost", "firsts", "🧚", 60, 90, "approx", "Lost the first baby tooth", "Випав перший молочний зуб"),
    # ---- movement ----
    ("head_up", "motor", "🐣", 0, 2, "cdc", "Lifts head on tummy", "Піднімає голову на животі"),
    ("head_steady", "motor", "🙂", 2, 4, "cdc", "Holds head steady", "Впевнено тримає голову"),
    ("elbows", "motor", "💪", 2, 4, "cdc", "Pushes up on elbows", "Спирається на лікті"),
    ("rolls", "motor", "🔄", 4, 6, "cdc", "Rolls from tummy to back", "Перевертається з живота на спину"),
    ("sits", "motor", "🧘", 3.8, 9.2, "who", "Sits without support", "Сидить без підтримки"),
    ("crawls", "motor", "🐾", 5.2, 13.5, "who", "Crawls on hands and knees", "Повзає на руках і колінах"),
    ("stands_help", "motor", "🧍", 4.8, 11.4, "who", "Stands holding on", "Стоїть з опорою"),
    ("walks_help", "motor", "🤝", 5.9, 13.7, "who", "Walks holding on", "Ходить, тримаючись"),
    ("stands", "motor", "🗽", 6.9, 16.9, "who", "Stands alone", "Стоїть самостійно"),
    ("walks", "motor", "🚶", 8.2, 17.6, "who", "Walks alone", "Ходить самостійно"),
    ("climbs", "motor", "🛋️", 15, 18, "cdc", "Climbs on and off a sofa", "Залазить на диван і злазить"),
    ("runs", "motor", "🏃", 18, 24, "cdc", "Runs", "Бігає"),
    ("kicks_ball", "motor", "⚽", 18, 24, "cdc", "Kicks a ball", "Копає м'яч"),
    ("stairs", "motor", "🪜", 18, 24, "cdc", "Walks up a few stairs", "Піднімається сходами"),
    ("jumps", "motor", "🦘", 24, 30, "cdc", "Jumps with both feet", "Стрибає на двох ногах"),
    ("tricycle", "motor", "🛴", 24, 48, "approx", "Rides a tricycle or scooter", "Їздить на триколісному велосипеді чи самокаті"),
    ("catches_ball", "motor", "🏐", 36, 48, "cdc", "Catches a big ball", "Ловить великий м'яч"),
    ("hops", "motor", "🐇", 48, 60, "cdc", "Hops on one foot", "Стрибає на одній нозі"),
    ("bike", "motor", "🚲", 42, 84, "approx", "Rides a bike without training wheels", "Їздить на двоколісному велосипеді"),
    ("swims", "motor", "🤿", 48, 96, "approx", "Swims without help", "Плаває самостійно"),
    # ---- hands & play ----
    ("opens_hands", "hands", "🖐️", 0, 2, "cdc", "Opens hands briefly", "Розтискає кулачки"),
    ("hands_mouth", "hands", "👊", 2, 4, "cdc", "Brings hands to mouth", "Тягне руки до рота"),
    ("holds_toy", "hands", "🧸", 2, 4, "cdc", "Holds a toy", "Тримає іграшку"),
    ("reaches", "hands", "🫳", 4, 6, "cdc", "Reaches for a toy", "Тягнеться по іграшку"),
    ("passes_hands", "hands", "🔁", 6, 9, "cdc", "Passes things from hand to hand", "Перекладає з руки в руку"),
    ("bangs", "hands", "🥁", 6, 9, "cdc", "Bangs two things together", "Стукає предметами один об одний"),
    ("pincer", "hands", "🤏", 9, 12, "cdc", "Picks things up with thumb and finger", "Бере двома пальцями"),
    ("stacks", "hands", "🧱", 12, 15, "cdc", "Stacks two blocks", "Ставить кубик на кубик"),
    ("scribbles", "hands", "🖍️", 15, 18, "cdc", "Scribbles", "Малює карлючки"),
    ("turns_pages", "hands", "📖", 24, 30, "cdc", "Turns book pages one by one", "Гортає сторінки по одній"),
    ("draws_circle", "hands", "⭕", 30, 36, "cdc", "Draws a circle", "Малює коло"),
    ("draws_person", "hands", "🧑‍🎨", 36, 48, "cdc", "Draws a person", "Малює людину"),
    ("writes_name", "hands", "✍️", 48, 60, "cdc", "Writes some letters of own name", "Пише літери свого імені"),
    # ---- talking ----
    ("coos", "language", "🎶", 2, 4, "cdc", "Coos (“ooo”, “aah”)", "Гулить («ууу», «ааа»)"),
    ("laughs", "language", "😂", 4, 6, "cdc", "Laughs out loud", "Сміється вголос"),
    ("raspberries", "language", "😛", 4, 6, "cdc", "Blows raspberries", "Пускає бульбашки губами"),
    ("babbles", "language", "🗣️", 6, 9, "cdc", "Babbles (“mamama”, “bababa”)", "Лепече («мамама», «бабаба»)"),
    ("mama_dada", "language", "👩‍👦", 9, 12, "cdc", "Calls a parent “mama” or “dada”", "Каже «мама» або «тато» батькам"),
    ("first_word", "language", "💬", 12, 15, "cdc", "First word besides mama/dada", "Перше слово, крім «мама» й «тато»"),
    ("points", "language", "👉", 12, 15, "cdc", "Points to ask for something", "Показує пальцем, щоб попросити"),
    ("three_words", "language", "3️⃣", 15, 18, "cdc", "Says three or more words", "Каже три слова або більше"),
    ("two_word_phrase", "language", "🗨️", 18, 24, "cdc", "Puts two words together", "Поєднує два слова"),
    ("fifty_words", "language", "📚", 24, 30, "cdc", "Says about 50 words", "Каже близько 50 слів"),
    ("says_name", "language", "📛", 30, 36, "cdc", "Says own first name", "Називає своє ім'я"),
    ("asks_why", "language", "❓", 30, 36, "cdc", "Asks “why?”", "Питає «чому?»"),
    ("sings", "language", "🎤", 36, 48, "cdc", "Says words from a song or rhyme", "Повторює слова з пісні чи віршика"),
    ("tells_story", "language", "📜", 48, 60, "cdc", "Tells a story", "Розповідає історію"),
    ("reads_word", "language", "🔤", 48, 84, "approx", "Reads the first word", "Читає перше слово"),
    # ---- feelings & people ----
    ("first_smile", "social", "😊", 0, 2, "cdc", "First social smile", "Перша усмішка у відповідь"),
    ("looks_face", "social", "👀", 0, 2, "cdc", "Looks at your face", "Дивиться в обличчя"),
    ("knows_people", "social", "🤗", 4, 6, "cdc", "Knows familiar people", "Впізнає знайомих людей"),
    ("shy_strangers", "social", "🫣", 6, 9, "cdc", "Shy around strangers", "Соромиться чужих"),
    ("arms_up", "social", "🙌", 6, 9, "cdc", "Lifts arms to be picked up", "Тягне руки, щоб узяли"),
    ("peekaboo", "social", "🙈", 6, 9, "cdc", "Laughs at peek-a-boo", "Сміється від гри в «ку-ку»"),
    ("waves", "social", "👋", 9, 12, "cdc", "Waves bye-bye", "Махає «па-па»"),
    ("claps", "social", "👏", 12, 15, "cdc", "Claps when excited", "Плескає в долоні від радості"),
    ("first_hug", "social", "🫂", 12, 15, "cdc", "Gives a hug or a kiss", "Обіймає або цілує"),
    ("comforts", "social", "💞", 18, 24, "cdc", "Notices when someone is sad", "Помічає, коли хтось сумує"),
    ("plays_together", "social", "👫", 30, 36, "cdc", "Joins other children to play", "Грається з іншими дітьми"),
    ("pretends", "social", "🦸", 36, 48, "cdc", "Pretends to be someone else", "Вдає когось іншого в грі"),
    ("takes_turns", "social", "🎲", 48, 60, "cdc", "Follows rules and takes turns", "Грає за правилами й по черзі"),
    # ---- thinking ----
    ("follows_eyes", "thinking", "👁️", 0, 2, "cdc", "Watches you as you move", "Стежить за вами очима"),
    ("knows_own_name", "thinking", "👂", 6, 9, "cdc", "Responds to own name", "Відгукується на своє ім'я"),
    ("finds_hidden", "thinking", "🔍", 9, 12, "cdc", "Looks for hidden things", "Шукає заховане"),
    ("body_parts", "thinking", "👃", 18, 24, "cdc", "Points to body parts", "Показує частини тіла"),
    ("pretend_play", "thinking", "🫖", 24, 30, "cdc", "Simple pretend play (feeds a doll)", "Проста гра «наче» (годує ляльку)"),
    ("knows_color", "thinking", "🎨", 24, 30, "cdc", "Knows a color", "Знає колір"),
    ("counts_ten", "thinking", "🔢", 48, 60, "cdc", "Counts to 10", "Рахує до 10"),
    # ---- doing it myself ----
    ("first_solids", "self", "🥕", 4, 7, "approx", "First solid food", "Перший прикорм"),
    ("finger_food", "self", "🫐", 12, 15, "cdc", "Feeds self with fingers", "Їсть руками"),
    ("cup", "self", "🥤", 15, 18, "cdc", "Drinks from an open cup", "П'є з чашки"),
    ("spoon", "self", "🥄", 18, 24, "cdc", "Eats with a spoon", "Їсть ложкою"),
    ("undresses", "self", "🧦", 24, 30, "cdc", "Takes some clothes off", "Знімає частину одягу"),
    ("potty", "self", "🚽", 18, 42, "approx", "Uses the potty", "Ходить на горщик"),
    ("dresses", "self", "👕", 30, 36, "cdc", "Puts on some clothes", "Одягає частину одягу"),
    ("fork", "self", "🍴", 30, 36, "cdc", "Uses a fork", "Їсть виделкою"),
    ("buttons", "self", "🔘", 48, 60, "cdc", "Fastens some buttons", "Застібає ґудзики"),
    ("shoelaces", "self", "👞", 60, 84, "approx", "Ties shoelaces", "Зав'язує шнурки"),
]

CATALOG = [
    {
        "key": key,
        "category": category,
        "icon": icon,
        "from_m": from_m,
        "to_m": to_m,
        "source": source,
        "en": en,
        "uk": uk,
    }
    for key, category, icon, from_m, to_m, source, en, uk in _ROWS
]
BY_KEY = {m["key"]: m for m in CATALOG}
CATEGORY_KEYS = {c["key"] for c in CATEGORIES}

SOURCES = [
    {"label": "WHO Motor Development Study", "url": "https://www.who.int/tools/child-growth-standards/standards/motor-development-milestones"},
    {"label": "CDC Learn the Signs. Act Early.", "url": "https://www.cdc.gov/act-early/milestones/index.html"},
]
