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

* Seasonal ones belong to a time of the year rather than an age: see _SEASONAL.

Keys are stored in the database: never rename or reuse one. Adding is free.
"""
from datetime import date, timedelta

from app.vaccine_schedules import add_months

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
    ("passport", "firsts", "🛂", 0, None, None, "First passport or ID card", "Перший паспорт"),
    ("first_doctor", "firsts", "🩺", 0, None, None, "First check-up", "Перший огляд у лікаря"),
    ("met_sibling", "firsts", "🧒", 0, None, None, "Met a brother, sister or cousin", "Знайомство з братом, сестрою чи кузенами"),
    ("first_restaurant", "firsts", "🍽️", 1, None, None, "First time at a café or restaurant", "Перший похід у кафе чи ресторан"),
    ("first_train", "firsts", "🚆", 1, None, None, "First train ride", "Перша поїздка потягом"),
    ("hundred_days", "firsts", "💯", 3, None, None, "100 days old", "100 днів"),
    ("first_sitter", "firsts", "🧑‍🍼", 3, None, None, "First time with a babysitter", "Перший раз із нянею"),
    ("first_boat", "firsts", "⛵", 3, None, None, "First boat trip", "Перша прогулянка на човні"),
    ("favorite_toy", "firsts", "🧸", 4, None, None, "Chose a favorite toy", "З'явилася улюблена іграшка"),
    ("half_year", "firsts", "🌗", 5.9, None, None, "Half a year old", "Пів року"),
    ("first_zoo", "firsts", "🦒", 6, None, None, "First visit to the zoo", "Перший похід у зоопарк"),
    ("first_animal", "firsts", "🐶", 6, None, None, "Petted an animal", "Погладили тварину"),
    ("first_swing", "firsts", "🎠", 6, None, None, "First time on a swing", "Перше катання на гойдалці"),
    ("first_slide", "firsts", "🛝", 10, None, None, "First time down a slide", "Перший спуск з гірки"),
    ("first_night_away", "firsts", "🏡", 6, None, None, "First night without the parents", "Перша ніч без батьків"),
    ("first_camping", "firsts", "⛺", 6, None, None, "First night in a tent", "Перша ніч у наметі"),
    ("weaned", "firsts", "🤱", 6, None, None, "Last breastfeed or bottle", "Останнє годування груддю чи з пляшечки"),
    ("no_pacifier", "firsts", "👶", 12, None, None, "Said goodbye to the pacifier", "Прощання з пустушкою"),
    ("first_drawing", "firsts", "🖼️", 15, None, None, "First drawing on the fridge", "Перший малюнок на холодильнику"),
    ("big_bed", "firsts", "🛌", 18, None, None, "Moved to a big bed", "Переїзд у велике ліжко"),
    ("first_theatre", "firsts", "🎭", 24, None, None, "First theatre, puppet show or concert", "Перший театр, лялькова вистава чи концерт"),
    ("first_bike", "firsts", "🚴", 24, None, None, "First bike of their own", "Перший власний велосипед"),
    ("first_joke", "firsts", "🤪", 30, None, None, "Told a joke", "Розповідає жарт"),
    ("first_medal", "firsts", "🏅", 36, None, None, "First medal or performance", "Перша медаль або виступ"),
    ("first_sleepover", "firsts", "😴", 48, None, None, "First sleepover with a friend", "Перша ночівля в друга"),
    ("pocket_money", "firsts", "🪙", 60, None, None, "First pocket money", "Перші кишенькові гроші"),
    # ---- movement ----
    ("head_up", "motor", "🐣", 0, 2, "cdc", "Lifts head on tummy", "Піднімає голову на животі"),
    ("head_steady", "motor", "🙂", 2, 4, "cdc", "Holds head steady", "Впевнено тримає голову"),
    ("elbows", "motor", "💪", 2, 4, "cdc", "Pushes up on elbows", "Спирається на лікті"),
    ("straight_arms", "motor", "🦭", 4, 6, "cdc", "Pushes up with straight arms on tummy", "Піднімається на прямих руках на животі"),
    ("rolls", "motor", "🔄", 4, 6, "cdc", "Rolls from tummy to back", "Перевертається з живота на спину"),
    ("rolls_back_tummy", "motor", "🔃", 4, 8, "approx", "Rolls from back to tummy", "Перевертається зі спини на живіт"),
    ("sits_hands", "motor", "🪑", 4, 6, "cdc", "Sits leaning on own hands", "Сидить, спираючись на руки"),
    ("creeps", "motor", "🐛", 5, 10, "approx", "Crawls on the tummy", "Повзає на животі"),
    ("sits_up", "motor", "🆙", 6, 9, "cdc", "Gets into a sitting position alone", "Сідає самостійно"),
    ("pulls_up", "motor", "🧗", 9, 12, "cdc", "Pulls up to stand", "Підтягується й встає"),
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
    ("somersault", "motor", "🤸", 30, 60, "approx", "Does a somersault", "Робить перекид"),
    ("tricycle", "motor", "🛴", 24, 48, "approx", "Rides a tricycle or scooter", "Їздить на триколісному велосипеді чи самокаті"),
    ("catches_ball", "motor", "🏐", 36, 48, "cdc", "Catches a big ball", "Ловить великий м'яч"),
    ("hops", "motor", "🐇", 48, 60, "cdc", "Hops on one foot", "Стрибає на одній нозі"),
    ("swings_alone", "motor", "🎡", 48, 72, "approx", "Swings without being pushed", "Сам розгойдується на гойдалці"),
    ("bike", "motor", "🚲", 42, 84, "approx", "Rides a bike without training wheels", "Їздить на двоколісному велосипеді"),
    ("swims", "motor", "🤿", 48, 96, "approx", "Swims without help", "Плаває самостійно"),
    # ---- hands & play ----
    ("opens_hands", "hands", "🖐️", 0, 2, "cdc", "Opens hands briefly", "Розтискає кулачки"),
    ("looks_hands", "hands", "🤲", 2, 4, "cdc", "Looks at own hands", "Розглядає свої руки"),
    ("hands_mouth", "hands", "👊", 2, 4, "cdc", "Brings hands to mouth", "Тягне руки до рота"),
    ("holds_toy", "hands", "🧸", 2, 4, "cdc", "Holds a toy", "Тримає іграшку"),
    ("reaches", "hands", "🫳", 4, 6, "cdc", "Reaches for a toy", "Тягнеться по іграшку"),
    ("grabs_feet", "hands", "🦶", 4, 7, "approx", "Grabs own feet", "Хапає себе за ніжки"),
    ("passes_hands", "hands", "🔁", 6, 9, "cdc", "Passes things from hand to hand", "Перекладає з руки в руку"),
    ("bangs", "hands", "🥁", 6, 9, "cdc", "Bangs two things together", "Стукає предметами один об одний"),
    ("fills_box", "hands", "📦", 9, 12, "cdc", "Puts things into a box or cup", "Складає речі в коробку чи чашку"),
    ("pincer", "hands", "🤏", 9, 12, "cdc", "Picks things up with thumb and finger", "Бере двома пальцями"),
    ("stacks", "hands", "🧱", 12, 15, "cdc", "Stacks two blocks", "Ставить кубик на кубик"),
    ("scribbles", "hands", "🖍️", 15, 18, "cdc", "Scribbles", "Малює карлючки"),
    ("turns_knob", "hands", "🚪", 24, 30, "cdc", "Turns a doorknob or unscrews a lid", "Повертає ручку дверей або відкручує кришку"),
    ("turns_pages", "hands", "📖", 24, 30, "cdc", "Turns book pages one by one", "Гортає сторінки по одній"),
    ("draws_circle", "hands", "⭕", 30, 36, "cdc", "Draws a circle", "Малює коло"),
    ("strings_beads", "hands", "📿", 30, 36, "cdc", "Strings beads", "Нанизує намистини"),
    ("scissors", "hands", "✂️", 36, 54, "approx", "Cuts with scissors", "Ріже ножицями"),
    ("draws_person", "hands", "🧑‍🎨", 36, 48, "cdc", "Draws a person", "Малює людину"),
    ("writes_name", "hands", "✍️", 48, 60, "cdc", "Writes some letters of own name", "Пише літери свого імені"),
    ("whole_name", "hands", "🖊️", 54, 78, "approx", "Writes own name", "Пише своє ім'я повністю"),
    # ---- talking ----
    ("coos", "language", "🎶", 2, 4, "cdc", "Coos (“ooo”, “aah”)", "Гулить («ууу», «ааа»)"),
    ("laughs", "language", "😂", 4, 6, "cdc", "Laughs out loud", "Сміється вголос"),
    ("sound_turns", "language", "🔊", 4, 6, "cdc", "Takes turns making sounds with you", "«Розмовляє» з вами по черзі"),
    ("raspberries", "language", "😛", 4, 6, "cdc", "Blows raspberries", "Пускає бульбашки губами"),
    ("babbles", "language", "🗣️", 6, 9, "cdc", "Babbles (“mamama”, “bababa”)", "Лепече («мамама», «бабаба»)"),
    ("understands_no", "language", "✋", 9, 12, "cdc", "Understands “no”", "Розуміє «ні»"),
    ("mama_dada", "language", "👩‍👦", 9, 12, "cdc", "Calls a parent “mama” or “dada”", "Каже «мама» або «тато» батькам"),
    ("first_word", "language", "💬", 12, 15, "cdc", "First word besides mama/dada", "Перше слово, крім «мама» й «тато»"),
    ("points", "language", "👉", 12, 15, "cdc", "Points to ask for something", "Показує пальцем, щоб попросити"),
    ("three_words", "language", "3️⃣", 15, 18, "cdc", "Says three or more words", "Каже три слова або більше"),
    ("two_word_phrase", "language", "🗨️", 18, 24, "cdc", "Puts two words together", "Поєднує два слова"),
    ("fifty_words", "language", "📚", 24, 30, "cdc", "Says about 50 words", "Каже близько 50 слів"),
    ("says_me", "language", "🙋", 24, 30, "cdc", "Says “I”, “me” or “we”", "Каже «я», «мене» або «ми»"),
    ("conversation", "language", "👄", 30, 36, "cdc", "Has a little conversation", "Веде маленьку розмову"),
    ("says_name", "language", "📛", 30, 36, "cdc", "Says own first name", "Називає своє ім'я"),
    ("asks_why", "language", "❓", 30, 36, "cdc", "Asks “why?”", "Питає «чому?»"),
    ("sings", "language", "🎤", 36, 48, "cdc", "Says words from a song or rhyme", "Повторює слова з пісні чи віршика"),
    ("four_words", "language", "📝", 36, 48, "cdc", "Says sentences of four or more words", "Каже речення з чотирьох і більше слів"),
    ("tells_story", "language", "📜", 48, 60, "cdc", "Tells a story", "Розповідає історію"),
    ("reads_word", "language", "🔤", 48, 84, "approx", "Reads the first word", "Читає перше слово"),
    ("reads_book", "language", "📕", 66, 96, "approx", "Reads a whole book", "Читає цілу книжку"),
    # ---- feelings & people ----
    ("first_smile", "social", "😊", 0, 2, "cdc", "First social smile", "Перша усмішка у відповідь"),
    ("looks_face", "social", "👀", 0, 2, "cdc", "Looks at your face", "Дивиться в обличчя"),
    ("calms", "social", "🤱", 0, 2, "cdc", "Calms down when picked up", "Заспокоюється на руках"),
    ("knows_people", "social", "🤗", 4, 6, "cdc", "Knows familiar people", "Впізнає знайомих людей"),
    ("mirror", "social", "🪞", 4, 6, "cdc", "Likes the mirror", "Любить дивитися в дзеркало"),
    ("shy_strangers", "social", "🫣", 6, 9, "cdc", "Shy around strangers", "Соромиться чужих"),
    ("arms_up", "social", "🙌", 6, 9, "cdc", "Lifts arms to be picked up", "Тягне руки, щоб узяли"),
    ("peekaboo", "social", "🙈", 6, 9, "cdc", "Laughs at peek-a-boo", "Сміється від гри в «ку-ку»"),
    ("waves", "social", "👋", 9, 12, "cdc", "Waves bye-bye", "Махає «па-па»"),
    ("pat_a_cake", "social", "🎵", 9, 12, "cdc", "Plays clapping games with you", "Грає з вами в «ладусі»"),
    ("claps", "social", "👏", 12, 15, "cdc", "Claps when excited", "Плескає в долоні від радості"),
    ("first_hug", "social", "🫂", 12, 15, "cdc", "Gives a hug or a kiss", "Обіймає або цілує"),
    ("blows_kiss", "social", "😘", 18, 24, "cdc", "Blows a kiss or nods yes", "Посилає поцілунок або киває «так»"),
    ("comforts", "social", "💞", 18, 24, "cdc", "Notices when someone is sad", "Помічає, коли хтось сумує"),
    ("look_at_me", "social", "🌟", 24, 30, "cdc", "Says “look at me!”", "Каже «дивись на мене!»"),
    ("plays_together", "social", "👫", 30, 36, "cdc", "Joins other children to play", "Грається з іншими дітьми"),
    ("pretends", "social", "🦸", 36, 48, "cdc", "Pretends to be someone else", "Вдає когось іншого в грі"),
    ("helper", "social", "🧹", 36, 48, "cdc", "Likes to be a helper", "Любить допомагати"),
    ("takes_turns", "social", "🎲", 48, 60, "cdc", "Follows rules and takes turns", "Грає за правилами й по черзі"),
    # ---- thinking ----
    ("follows_eyes", "thinking", "👁️", 0, 2, "cdc", "Watches you as you move", "Стежить за вами очима"),
    ("turns_voice", "thinking", "📣", 2, 4, "cdc", "Turns towards your voice", "Повертається на ваш голос"),
    ("knows_own_name", "thinking", "👂", 6, 9, "cdc", "Responds to own name", "Відгукується на своє ім'я"),
    ("finds_hidden", "thinking", "🔍", 9, 12, "cdc", "Looks for hidden things", "Шукає заховане"),
    ("uses_right", "thinking", "📞", 12, 15, "cdc", "Uses things the right way (phone, brush)", "Використовує речі за призначенням (телефон, щітка)"),
    ("copies_chores", "thinking", "🧽", 15, 18, "cdc", "Copies you doing chores", "Повторює за вами хатні справи"),
    ("body_parts", "thinking", "👃", 18, 24, "cdc", "Points to body parts", "Показує частини тіла"),
    ("pretend_play", "thinking", "🫖", 24, 30, "cdc", "Simple pretend play (feeds a doll)", "Проста гра «наче» (годує ляльку)"),
    ("knows_color", "thinking", "🎨", 24, 30, "cdc", "Knows a color", "Знає колір"),
    ("counts_ten", "thinking", "🔢", 48, 60, "cdc", "Counts to 10", "Рахує до 10"),
    ("names_letters", "thinking", "🅰️", 48, 60, "cdc", "Names some letters", "Називає деякі літери"),
    ("tells_time", "thinking", "🕒", 72, 96, "approx", "Tells the time", "Визначає час на годиннику"),
    # ---- doing it myself ----
    ("first_solids", "self", "🥕", 4, 7, "approx", "First solid food", "Перший прикорм"),
    ("finger_food", "self", "🫐", 12, 15, "cdc", "Feeds self with fingers", "Їсть руками"),
    ("cup", "self", "🥤", 15, 18, "cdc", "Drinks from an open cup", "П'є з чашки"),
    ("spoon", "self", "🥄", 18, 24, "cdc", "Eats with a spoon", "Їсть ложкою"),
    ("undresses", "self", "🧦", 24, 30, "cdc", "Takes some clothes off", "Знімає частину одягу"),
    ("potty", "self", "🚽", 18, 42, "approx", "Uses the potty", "Ходить на горщик"),
    ("no_diapers", "self", "🩲", 24, 48, "approx", "No more diapers by day", "Удень без підгузків"),
    ("dry_night", "self", "🌜", 30, 72, "approx", "Dry through the night", "Суха ніч"),
    ("brushes_teeth", "self", "🪥", 24, 48, "approx", "Brushes own teeth (with help)", "Чистить зуби (з допомогою)"),
    ("dresses", "self", "👕", 30, 36, "cdc", "Puts on some clothes", "Одягає частину одягу"),
    ("fork", "self", "🍴", 30, 36, "cdc", "Uses a fork", "Їсть виделкою"),
    ("buttons", "self", "🔘", 48, 60, "cdc", "Fastens some buttons", "Застібає ґудзики"),
    ("shoelaces", "self", "👞", 60, 84, "approx", "Ties shoelaces", "Зав'язує шнурки"),
]

# The part of the year when something is suggested. Two kinds:
#   * a holiday comes for the first time once: afterwards it is a thing of the past;
#   * an activity is suggested every year in its season until it is recorded.
# Seasons are those of the northern hemisphere. Dates are "MM-DD" (a season may
# cross New Year), or days before and after Easter.
#
# key, icon, from_m, holiday?, start, end, EN, UK
_SEASONAL = [
    ("first_new_year", "🎆", 0, True, "12-26", "01-07", "First New Year", "Перший Новий рік"),
    ("first_christmas", "🎄", 0, True, "12-17", "01-08", "First Christmas", "Перше Різдво"),
    ("first_st_nicholas", "🎅", 0, True, "12-01", "12-10", "First St Nicholas Day", "Перший День святого Миколая"),
    ("first_carnival", "🎭", 0, True, -54, -45, "First carnival", "Перший карнавал"),
    ("first_easter", "🐣", 0, True, -7, 3, "First Easter", "Перший Великдень"),
    ("first_halloween", "🎃", 0, True, "10-24", "11-02", "First Halloween", "Перший Гелловін"),
    # winter
    ("first_snow", "❄️", 0, False, "11-20", "03-15", "First snow", "Перший сніг"),
    ("first_sledge", "🛷", 10, False, "12-01", "03-10", "First sledge ride", "Перше катання на санчатах"),
    ("first_snowman", "⛄", 12, False, "12-01", "03-10", "Built a snowman", "Зліпили сніговика"),
    ("first_ski", "⛷️", 30, False, "12-01", "03-25", "First time on skis", "Перший раз на лижах"),
    ("first_skating", "⛸️", 30, False, "11-25", "03-05", "First time on ice skates", "Перший раз на ковзанах"),
    ("trims_tree", "✨", 10, False, "12-10", "01-06", "Helped to decorate the tree", "Допомагає прикрашати ялинку"),
    ("santa_letter", "💌", 30, False, "11-20", "12-24", "First letter to Santa or St Nicholas", "Перший лист Миколаю чи Санті"),
    ("bakes_cookies", "🍪", 18, False, "12-01", "12-31", "Baked holiday cookies", "Спекли святкове печиво"),
    ("first_fireworks", "🎇", 0, False, "12-29", "01-02", "Saw fireworks", "Побачили феєрверк"),
    # spring
    ("spring_flowers", "🌷", 0, False, "03-10", "05-15", "First spring flowers", "Перші весняні квіти"),
    ("easter_eggs", "🥚", 12, False, -7, 1, "Painted Easter eggs", "Розмалювали писанки"),
    ("plants_seed", "🌱", 18, False, "03-15", "05-31", "Planted something", "Посадили рослину"),
    # summer
    ("barefoot_grass", "🌿", 4, False, "05-10", "09-15", "Barefoot on the grass", "Босоніж по траві"),
    ("first_picnic", "🧺", 2, False, "04-20", "09-25", "First picnic", "Перший пікнік"),
    ("picks_berries", "🍓", 10, False, "05-15", "07-31", "Picked berries", "Збирали ягоди"),
    ("first_ice_cream", "🍦", 12, False, "05-15", "09-15", "First ice cream", "Перше морозиво"),
    ("sandcastle", "🏖️", 12, False, "06-01", "09-15", "Built a sandcastle", "Збудували замок з піску"),
    # autumn
    ("autumn_leaves", "🍂", 6, False, "09-25", "11-25", "Played in autumn leaves", "Грали в осінньому листі"),
    ("chestnuts", "🌰", 12, False, "09-15", "10-31", "Collected chestnuts", "Збирали каштани"),
    ("puddles", "☔", 12, False, "09-15", "11-30", "Jumped in puddles", "Стрибали по калюжах"),
    ("carves_pumpkin", "🔪", 18, False, "10-10", "11-02", "Carved a pumpkin", "Вирізали гарбуз"),
]
# The holiday itself: a child born after it has its first one next year. For
# Easter the later of the two dates.
_MAIN_DAY = {
    "first_new_year": "01-01", "first_christmas": "12-25", "first_st_nicholas": "12-06",
    "first_carnival": -47, "first_easter": 0, "first_halloween": "10-31",
}
_SEASONS = {key: (from_m, holiday, start, end) for key, _, from_m, holiday, start, end, _, _ in _SEASONAL}
_ROWS = [(key, "firsts", icon, from_m, None, None, en, uk) for key, icon, from_m, _, _, _, en, uk in _SEASONAL] + _ROWS


def _easters(year: int) -> tuple[date, date]:
    """Western and Orthodox, both in our calendar (Meeus' algorithms)."""
    a, b, c = year % 19, year // 100, year % 100
    d = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    e = (32 + 2 * (b % 4) + 2 * (c // 4) - d - c % 4) % 7
    f = d + e - 7 * ((a + 11 * d + 22 * e) // 451) + 114
    western = date(year, f // 31, f % 31 + 1)
    d = (19 * a + 15) % 30
    e = (2 * (year % 4) + 4 * (year % 7) - d + 34) % 7
    f = d + e + 114
    julian = date(year, f // 31, f % 31 + 1)
    return western, julian + timedelta(days=year // 100 - year // 400 - 2)


def _window(start, end, year: int) -> tuple[date, date]:
    """The season that begins in `year`."""
    if isinstance(start, int):
        western, orthodox = _easters(year)
        # carnival goes by the western date; Easter itself covers both
        return western + timedelta(days=start), (orthodox if end > 0 else western) + timedelta(days=end)
    first = date.fromisoformat(f"{year}-{start}")
    return first, date.fromisoformat(f"{year + (end < start)}-{end}")


def season(key: str, today: date, birth: date | None) -> dict | None:
    """When to suggest a seasonal entry: for a holiday the first one in the
    child's life (possibly past), for an activity the current or next season in
    which the child is old enough."""
    if key not in _SEASONS:
        return None
    from_m, holiday, start, end = _SEASONS[key]
    ready = add_months(birth, int(from_m)) if birth else None
    not_before = (birth if holiday else max(ready, today)) if birth else today
    for year in range(not_before.year - 1, not_before.year + 3):
        first, last = _window(start, end, year)
        reached = last
        if holiday and birth:
            main = _MAIN_DAY[key]
            if isinstance(main, int):
                reached = _easters(year)[main == 0] + timedelta(days=main)
            else:
                reached = next(d for d in (date.fromisoformat(f"{y}-{main}") for y in (year, year + 1)) if first <= d <= last)
        if reached >= not_before:
            return {"start": max(first, ready) if ready else first, "end": last, "holiday": holiday}
    return None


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
