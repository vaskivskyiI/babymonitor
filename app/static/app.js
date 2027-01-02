// MyChild frontend: app shell, settings and the everyday tracking (dashboard,
// history, stats, competition). Milestones, the story and photos are in
// mychild.js. Vanilla JS, no build step, no external deps.

// ---------- cookies ----------

function setCookie(name, value, days = 400) {
  const expires = new Date(Date.now() + days * 86400000).toUTCString();
  document.cookie = `${name}=${encodeURIComponent(value)}; expires=${expires}; path=/; samesite=lax`;
}

function getCookie(name) {
  const match = document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : null;
}

// ---------- i18n ----------
//
// EN/UK dictionary keyed by the exact English source string. `t()` looks a
// string up as-is (used for static chrome and for chore-type/field labels,
// which are always fixed English strings coming from the API for built-in
// types - custom user-created types just pass through untranslated, which
// is correct since the user typed them in whatever language they wanted).
// `tSummary()` instead does a global longest-phrase-first substring swap,
// since an event's `summary` is a short string *composed* server-side from
// several of these same fixed phrases (e.g. "🤱 Breast 80ml") rather than
// one dictionary entry on its own.
const I18N = {
  uk: {
    // topbar / tabs
    "Language": "Мова",
    "Dashboard": "Панель",
    "History": "Історія",
    "Stats": "Статистика",
    "Competition": "Змагання",
    "Settings": "Налаштування",
    // dashboard
    "No events yet": "Ще немає записів",
    "Edit last entry": "Редагувати останній запис",
    "Add a calendar alarm for this": "Додати нагадування в календар",
    "Start a new one": "Почати новий запис",
    "+ Log now": "+ Записати зараз",
    "+ New": "+ Новий",
    "Today:": "Сьогодні:",
    "Next: tomorrow": "Наступний: завтра",
    "Due today": "Сьогодні",
    "Overdue by": "Прострочено на",
    "Next": "Наступний",
    "Start": "Почати",
    "End": "Завершити",
    "ago": "тому",
    "in": "через",
    "just now": "щойно",
    "old": "вік",
    "weight": "вага",
    "height": "зріст",
    // modal
    "Log ": "Записати ",
    "Add to ": "Додати до ",
    "Edit ": "Редагувати ",
    "End ": "Завершити ",
    "Delete": "Видалити",
    "Close": "Закрити",
    "Saving…": "Збереження…",
    "Saved": "Збережено",
    "+ Add value": "+ Додати значення",
    "+ Add checkpoint": "+ Додати контрольну точку",
    "Time": "Час",
    "Delete this event?": "Видалити цей запис?",
    "Deleted": "Видалено",
    "Person": "Особа",
    "Unassigned": "Не призначено",
    "People": "Люди",
    "Add person": "Додати людину",
    "This device belongs to": "Цей пристрій належить",
    "Their logged events stay, just unassigned.": "Записані події залишаться, просто без прив'язки.",
    "Events": "Подій",
    "Add people in Settings to compare stats.": "Додайте людей у Налаштуваннях, щоб порівнювати статистику.",
    "Edit exact time": "Змінити точний час",
    "Bath": "Купання",
    "With soap": "З милом",
    "🧼 Bath with soap": "🧼 Купання з милом",
    "🛁 Bath": "🛁 Купання",
    // chore type labels
    "Diaper Change": "Зміна підгузка",
    "Feeding": "Годування",
    "Height": "Зріст",
    "Head circumference": "Обвід голови",
    "Probiotic": "Пробіотик", "from Probiotic": "з пробіотика", "from Vitamin D": "з вітаміну D", "Product": "Препарат",
    " drops": " крап.", " drop": " крап.", " tablets": " табл.", " tablet": " табл.", " capsules": " капс.", " capsule": " капс.", " sachets": " саше", " sachet": " саше", " puffs": " впорск.", " puff": " впорск.",
    "Pumping": "Зціджування",
    "Sleep": "Сон",
    "Weight": "Вага",
    // field labels
    "Pee": "Пісяв",
    "Poop": "Какав",
    "Peed during the change": "Пісяв під час зміни",
    "Pooped during the change": "Какав під час зміни",
    "Notes": "Нотатки",
    "Checkpoints": "Контрольні точки",
    "Type": "Тип",
    "Breast": "Груди",
    "Breast (left)": "Груди (ліва)",
    "Breast (right)": "Груди (права)",
    "Pumped milk (bottle)": "Зціджене молоко (пляшечка)",
    "Formula": "Суміш",
    "Weight before": "Вага до",
    "Weight after": "Вага після",
    "Amount": "Кількість",
    "Note": "Примітка",
    "Total breast milk": "Всього грудного молока",
    "Total formula": "Всього суміші",
    "Total milk": "Всього молока",
    "Sub-steps": "Під-кроки",
    "Side": "Сторона",
    "Left": "Ліва",
    "Right": "Права",
    "Both": "Обидві",
    "Duration": "Тривалість",
    "Total amount": "Загальна кількість",
    "Woke up at": "Прокинувся о",
    // history
    "All types": "Всі типи",
    "Refresh": "Оновити",
    "No events yet.": "Ще немає записів.",
    // stats
    "← All": "← Всі",
    "Last 24h": "Останні 24 год",
    "Last 7 days": "Останні 7 днів",
    "Last 14 days": "Останні 14 днів",
    "Last 30 days": "Останні 30 днів",
    "Last 90 days": "Останні 90 днів",
    "Last year": "Останній рік",
    "All time": "Весь час",
    "Loading…": "Завантаження…",
    "No data yet": "Ще немає даних",
    "No chore types yet.": "Ще немає типів подій.",
    "No data for this period.": "Немає даних за цей період.",
    "total": "всього",
    "Events per day": "Подій на день",
    "typical range per": "типовий діапазон за даними",
    "Shaded band = commonly-cited normal range": "Затінена смуга = загальновизнаний нормальний діапазон",
    "General guidance only, not medical advice.": "Лише загальна інформація, не медична консультація.",
    "Actual weight": "Фактична вага",
    "Trend (dashed = projected)": "Тренд (пунктир = прогноз)",
    "Ideal range (age-based)": "Ідеальний діапазон (за віком)",
    "Weight over time": "Вага з часом",
    "Weight gain (g/day, between weigh-ins)": "Приріст ваги (г/день, між зважуваннями)",
    "events": "подій",
    "avg interval": "серед. інтервал",
    // settings
    "Chore types": "Типи подій",
    "+ Add": "+ Додати",
    "Reminders": "Нагадування",
    "Save": "Зберегти",
    "Edit": "Редагувати",
    "custom": "власний",
    "This also deletes all of its logged events.": "Це також видалить усі пов'язані записи.",
    "no reminder": "без нагадування",
    "Baby profile": "Профіль малюка",
    "days old": "днів",
    "Name": "Ім'я",
    "Birth date": "Дата народження",
    "Hour of birth": "Година народження",
    "Length at birth (cm)": "Зріст при народженні (см)",
    "Birth weight (g)": "Вага при народженні (г)",
    "Timezone": "Часовий пояс",
    "Auto-detected from your device": "Визначено автоматично з вашого пристрою",
    "Reminder": "Нагадування",
    "Session window": "Вікно сесії",
    "min": "хв",
    "Due once per calendar day": "Раз на календарний день",
    "Repeat every": "Повторювати кожні",
    "Reminder off": "Нагадування вимкнено",
    "Change the next reminder time": "Змінити час наступного нагадування",
    "Reminder time updated": "Час нагадування змінено",
    "Reminder reset to default": "Нагадування скинуто до стандартного",
    "Remind me in": "Нагадати через",
    "Next one after the last event": "Наступний через (від останньої події)",
    "Or at a specific time": "Або в конкретний час",
    "Set time": "Встановити",
    "Reset to default": "Скинути до стандартного",
    // push notifications
    "Push notifications": "Push-сповіщення",
    "Push": "Push",
    "Enable on this device": "Увімкнути на цьому пристрої",
    "Enabled on this device": "Увімкнено на цьому пристрої",
    "Disable": "Вимкнути",
    "Send test": "Надіслати тест",
    "Test notification sent": "Тестове сповіщення надіслано",
    "Get a notification on this device when a reminder is due.": "Отримуйте сповіщення на цьому пристрої, коли настає час нагадування.",
    "Choose which chores notify this device in the list below.": "Оберіть у списку нижче, про які події сповіщати цей пристрій.",
    "Notifications were not allowed": "Сповіщення не дозволено",
    "Notifications are blocked for this site - allow them in your browser's site settings.": "Сповіщення для цього сайту заблоковано - дозвольте їх у налаштуваннях сайту в браузері.",
    "Push notifications need HTTPS (or localhost).": "Push-сповіщення потребують HTTPS (або localhost).",
    "On iPhone/iPad, add this app to your Home Screen first, then open it from there.": "На iPhone/iPad спочатку додайте застосунок на Початковий екран і відкрийте його звідти.",
    "This browser doesn't support push notifications.": "Цей браузер не підтримує push-сповіщення.",
    // stats: controls, charts, healthy ranges, forecast
    "Period": "Період",
    "Forecast": "Прогноз",
    "Actual": "Фактично",
    "today": "сьогодні",
    "Today": "Сьогодні",
    "Yesterday": "Вчора",
    "as of": "станом на",
    "so far": "поки що",
    "no data": "немає даних",
    "Healthy": "Норма",
    "Healthy range": "Норма",
    "Outside range": "Поза нормою",
    "Today (so far)": "Сьогодні (поки що)",
    "In range": "У нормі",
    "Below range": "Нижче норми",
    "Above range": "Вище норми",
    "Feeds per day": "Годувань на день",
    "Tap a day for details": "Торкніться дня, щоб побачити деталі",
    "At a glance": "Коротко",
    "WHO percentile": "Перцентиль ВООЗ",
    "avg per day, last {n} days": "середнє за день, останні {n} дн.",
    "{k} of {m} days in range": "{k} з {m} днів у нормі",
    "Healthy ranges ahead": "Норма на майбутнє",
    "Forecast: per-day metrics assume the last 7 days continue; weight and height keep tracking the same WHO growth percentile. Healthy ranges are the guidance for the baby's age on each date.": "Прогноз: для показників за день припускаємо, що останні 7 днів триватимуть; вага й зріст залишаються на тому ж перцентилі росту ВООЗ. Норма - це орієнтир для віку малюка на кожну дату.",
    "Set the baby's birth date in Settings to see healthy ranges and forecasts.": "Вкажіть дату народження малюка в Налаштуваннях, щоб бачити норму та прогнози.",
    "Set the baby's birth date in Settings to compare with healthy ranges and see forecasts.": "Вкажіть дату народження малюка в Налаштуваннях, щоб порівнювати з нормою та бачити прогнози.",
    "Set the baby's sex in Settings for a tighter growth range and the exact WHO percentile.": "Вкажіть стать малюка в Налаштуваннях для точнішої норми росту та перцентиля ВООЗ.",
    "Sex": "Стать",
    "Not specified": "Не вказано",
    "Girl": "Дівчинка",
    "Boy": "Хлопчик",
    "Picks the exact WHO growth curves; if not set, the healthy range spans both.": "Обирає точні криві росту ВООЗ; якщо не вказано, норма охоплює обидві.",
    "Feeding calculator": "Калькулятор годування",
    "Set a birth date in Settings to use the calculator, or enter an age below.": "Вкажіть дату народження в Налаштуваннях або введіть вік нижче.",
    "Age (days)": "Вік (днів)",
    "Weight (g)": "Вага (г)",
    "Calculate": "Розрахувати",
    "Recalculate": "Перерахувати",
    "per feed": "за годування",
    "per day": "за день",
    "feeds/day": "годувань/день",
    "suggested interval": "рекомендований інтервал",
    "Formula (weight-based rule)": "Суміш (правило за вагою)",
    "day": "день",
    "feed": "годування",
    "Sources:": "Джерела:",
    "How this works": "Як це працює",
    // competition
    "Standings": "Турнірна таблиця",
    "Who leads what": "Хто в чому лідирує",
    "Points by category": "Бали за категоріями",
    "By category": "За категоріями",
    "Per person and total": "По людях і разом",
    "Total": "Разом",
    "Move up": "Вгору",
    "Move down": "Вниз",
    "Show on the dashboard": "Показувати на панелі",
    "Reminder on": "Нагадування увімкнено",
    "Push to this device": "Push на цей пристрій",
    "Ask when logging something else around the usual time": "Питати, коли записую щось інше приблизно в звичний час",
    "For items done once a day: when you log anything else near the time it is usually done and it is not logged yet today, ask about it.": "Для справ раз на добу: коли записуєте щось інше поблизу звичного часу, а цього ще не записано сьогодні, запитати про це.",
    "Ask": "Питати",
    "min before": "хв до",
    "min after the usual time": "хв після звичного часу",
    "How long after the last checkpoint new ones still join the same entry.": "Скільки після останньої контрольної точки нові ще додаються до того ж запису.",
    "Name, fields and quick actions": "Назва, поля та швидкі дії",
    "Which categories count, and how hard each is (points multiplier). Applies to everyone, on every device.": "Які категорії враховуються і наскільки вони складні (множник балів). Для всіх, на всіх пристроях.",
    "Yes, log it now": "Так, записати зараз",
    "Not yet": "Ще ні",
    "logged": "записано",
    "Sleep per day": "Сон за добу",
    "typical": "типово",
    "Average awake window": "Середнє вікно неспання",
    "Awake windows in the typical range": "Вікон неспання у типовому діапазоні",
    "Naps per day": "Денних снів за добу",
    "Average sleep": "Середній сон",
    "longest": "найдовший",
    "Longest awake window": "Найдовше вікно неспання",
    "Usual bedtime": "Звичний час відходу до сну",
    "Usual wake-up": "Звичний час підйому",
    "Regularity": "Регулярність",
    "how steady bedtime and wake-up are": "наскільки стабільні відхід до сну і підйом",
    "Night wake-ups": "Нічні пробудження",
    "per night": "за ніч",
    "Sleep diary (last days)": "Щоденник сну (останні дні)",
    "Each row is a day, the bar is when the baby slept.": "Кожен рядок - день, смуга - коли малюк спав.",
    "Typical day": "Типова доба",
    "Share of each clock hour the baby is usually asleep.": "Яку частку кожної години доби малюк зазвичай спить.",
    "Total sleep per day": "Загальний сон за добу",
    "Shaded band: typical total for the baby's age. General guidance only, not medical advice.": "Смуга: типова тривалість для віку малюка. Лише загальна інформація, не медична порада.",
    "Awake windows": "Вікна неспання",
    "Time awake between two sleeps. Shaded band: typical for the baby's age; too long a window tends to mean an overtired baby.": "Час неспання між двома снами. Смуга - типове для віку; надто довге вікно часто означає перевтому.",
    "Bedtime": "Час відходу до сну",
    "The flatter the line, the more regular the evening routine.": "Чим рівніша лінія, тим регулярніший вечірній режим.",
    "Wake-up time": "Час підйому",
    "No reminder": "Без нагадування",
    "Every N hours after the last one": "Кожні N годин після останнього",
    "At aimed times of the day": "У задані години доби",
    "Once per calendar day": "Раз на календарний день",
    "Every": "Кожні",
    "every": "кожні",
    "hours": "год",
    "days": "дн.",
    "+ Add time": "+ Додати час",
    "No aimed times yet": "Часу ще не задано",
    "Due again after midnight, whatever time of day it was given.": "Знову актуально після півночі, незалежно від часу доби.",
    "Fill in the interval or add at least one time": "Вкажіть інтервал або додайте хоча б один час",
    "Aimed times today": "Заплановані часи на сьогодні",
    "done at": "зроблено о",
    "missed": "пропущено",
    "upcoming": "попереду",
    "Asleep for": "Спить уже",
    "Awake for": "Не спить уже",
    "awake before": "перед тим не спав",
    "last sleep": "попередній сон",
    "slept": "спав",
    "Reminder schedule": "Розклад нагадувань",
    "Has a start and an end (tracks duration, like sleep)": "Має початок і кінець (рахує тривалість, як сон)",
    "Start from a preset": "Почати з шаблону",
    "Blank": "Порожній",
    "Growth percentile (WHO)": "Перцентиль росту (ВООЗ)",
    "Where the baby sits among peers of the same age and sex; P50 is average, the shaded band is P15-P85.": "Де малюк серед однолітків такої ж статі; P50 - середнє значення, затінена смуга - P15-P85.",
    "Diaper": "Підгузок",
    "No diaper change logged lately": "Підгузок давно не записано",
    "Was it changed?": "Його міняли?",
    "Wet": "Мокрий",
    "Dirty": "Брудний",
    "Clean / dry": "Чистий / сухий",
    "never": "ніколи",
    "Diaper change logged": "Зміну підгузка записано",
    "Breastfeedings": "Годування грудьми",
    "Yes, end sleep": "Так, завершити сон",
    "No, keep sleeping": "Ні, ще спить",
    "Possible duplicate": "Можливий дубль",
    "Add new anyway": "Все одно додати",
    "Edit the previous one": "Змінити попередній",
    "Cancel": "Скасувати",
    "How much did the baby eat?": "Скільки з'їла дитина?",
    "Enter other amount": "Інша кількість",
    "Skip": "Пропустити",
    "Amount (ml)": "Кількість (мл)",
    "It's been more than 24 hours since the last probiotic. Was it given?": "Минуло понад 24 години від останнього пробіотика. Його давали?",
    "Yes, given now": "Так, дали зараз",
    "No": "Ні",
    "Probiotic logged": "Пробіотик записано",
    "No bath logged today. Did the baby have a bath?": "Сьогодні купання не записано. Малюка купали?",
    "Yes, with soap": "Так, з милом",
    "Yes, without soap": "Так, без мила",
    "Bath logged": "Купання записано",
    "Water": "Вода",
    "🚰 Water": "🚰 Вода",
    "Wet or dirty diapers": "Підгузки з пісею чи какою",
    "Overall": "Загалом",
    "pts": "очок",
    "entries": "записів",
    "tie": "порівну",
    "Which categories count": "Які категорії враховуються",
    "Show all": "Показати все",
    "Applies to everyone, on every device. Categories switched off are left out of the standings and points too.": "Діє для всіх і на всіх пристроях. Вимкнені категорії не враховуються в таблиці й очках.",
    "Every category is switched off - turn some on in Settings → What we record.": "Усі категорії вимкнено - увімкніть щось у Налаштування → Що ми записуємо.",
    "{n} categories switched off in the competition - change in Settings": "{n} категорій вимкнено в змаганні - змінити в Налаштуваннях",
    "Nothing logged in this period yet.": "За цей період ще нічого не записано.",
    "Nothing contested in this period yet - it takes two people logging the same thing.": "За цей період ще немає змагання - потрібно, щоб двоє людей записували те саме.",
    "3 points for 1st, 2 for 2nd and 1 for 3rd in every category where at least two people are competing. Scores count who logged each entry.": "3 очки за 1-е місце, 2 за 2-е і 1 за 3-є в кожній категорії, де змагаються щонайменше двоє. Рахується, хто зробив запис.",
    "Points are won day by day and added up over the period, and multiplied by each category's difficulty (set in the list below, e.g. ×2 for a dirty diaper).": "Бали здобуваються по днях і додаються за період, а також множаться на складність категорії (задається в списку нижче, напр. ×2 за брудний підгузок).",
    "Difficulty (points multiplier)": "Складність (множник балів)",
    // push: lead time, delivery diagnostics
    "Notify": "Сповіщати за",
    "min before due": "хв до терміну",
    "Push at": "Push о",
    "Push sent": "Push надіслано",
    "Push due now": "Push зараз",
    "push: received on device": "отримано на пристрої",
    "push: not confirmed yet": "ще не підтверджено",
    "Already overdue - no push for this one": "Вже прострочено - для цього push не буде",
    "Test in 1 min": "Тест через 1 хв",
    "Test scheduled - lock your phone now": "Тест заплановано - заблокуйте телефон зараз",
    "Test in 1 min: lock your phone right after tapping it - if it arrives, reminders will reach you while it sleeps.": "Тест через 1 хв: заблокуйте телефон одразу після натискання - якщо сповіщення прийде, нагадування дійдуть і коли він спить.",
    "Not arriving while the phone is locked? On Android, set battery usage for the browser (or installed app) to Unrestricted. On iPhone, the app must be added to the Home Screen.": "Не приходять, коли телефон заблокований? На Android встановіть для браузера (або встановленого застосунку) використання батареї «Без обмежень». На iPhone застосунок має бути доданий на Початковий екран.",
    "Server checks every {n} s - last check {s} s ago": "Сервер перевіряє кожні {n} с - остання перевірка {s} с тому",
    "Server check is not running - see the server log": "Перевірка на сервері не працює - дивіться журнал сервера",
    "Delivery log": "Журнал доставки",
    "push log: sent": "надіслано",
    "push log: resend": "надіслано повторно (немає підтвердження)",
    "push log: retry": "повторна спроба",
    "push log: received": "отримано на пристрої",
    "push log: error": "помилка",
    "push log: gone": "пристрій видалено",
    "push log: test": "тест надіслано",
    "push log: test-scheduled": "тест заплановано",
    "push log: resubscribed": "підписку оновлено",
    "General guidance only, not medical advice - every baby is different.": "Лише загальна інформація, не медична консультація - кожна дитина різна.",
    // toasts / errors
    "Error: ": "Помилка: ",
    "Quick action added": "Швидку дію додано",
    "Label and value are required": "Потрібні мітка та значення",
    "Alarm downloaded - open it to add to your calendar": "Нагадування завантажено - відкрийте, щоб додати в календар",
    " logged": " записано",
    // summary phrases (composed server-side; matched as substrings via tSummary)
    "💊 Given": "💊 Дано",
    "😴 Sleeping...": "😴 Спить...",
    "😴 Slept": "😴 Спав",
    "😴 Sleep": "😴 Сон",
    "🍶 Pumping": "🍶 Зціджування",
    "⚖️ Weight": "⚖️ Вага",
    "📏 Height": "📏 Зріст",
    "🤱 Breast": "🤱 Груди",
    "🍼 Formula": "🍼 Суміш",
    "💧 Pee": "💧 Пісяв",
    "💩 Poop": "💩 Какав",
    "Dry change": "Суха зміна",
    "peed during change": "пісяв під час зміни",
    "pooped during change": "какав під час зміни",
    "🍶 Pumped": "🍶 Зціджене",
    "🥛 Milk": "🥛 Молоко",
    "🥣 Purée": "🥣 Пюре",
    "🍽️ Meal": "🍽️ Їжа",
    "🍎 Snack": "🍎 Перекус",
    "(didn't want it)": "(не захотіли)",
    "(just tasted)": "(лише скуштовано)",
    "(a little)": "(трохи)",
    "(about half)": "(приблизно половину)",
    "(most of it)": "(майже все)",
    "(all of it)": "(усе)",
    "☀️ Given": "☀️ Дано",
    "💅 Hands and feet": "💅 Руки й ноги",
    "💅 Hands": "💅 Руки",
    "🦶 Feet": "🦶 Ноги",
    "🪥 Morning": "🪥 Вранці",
    "🌙 Evening": "🌙 Увечері",
    "💧 In the potty": "💧 У горщик",
    "💩 In the potty": "💩 У горщик",
    "👖 Accident": "👖 Не встигли",
    "🌙 Dry": "🌙 Суха",
    "💦 Wet": "💦 Мокра",
    "😊 Happy": "😊 Весело",
    "😐 So-so": "😐 Так собі",
    "😢 Sad": "😢 Сумно",
    "😡 Tantrum": "😡 Істерика",
    "🧹 Helped": "🧹 Допомагав(-ла)",
    "🌳 Outdoors...": "🌳 Надворі…",
    "🌳 Outdoors": "🌳 Надворі",
    "💧 Wet": "💧 Мокрий",
    "💩 Dirty": "💩 Брудний",
    "💧💩 Both": "💧💩 Обидва",
  },
};

// order longest-key-first once, so tSummary()'s substring pass never lets a
// short phrase (e.g. "Sleep") shadow a longer one that contains it (e.g.
// "Sleeping...", "Slept") before the longer one gets its turn.
// Short generic words used only as UI labels (never part of a composed
// server-side summary). Left out of tSummary()'s substring swap so they
// can't mangle unrelated text that happens to contain them.
const I18N_NO_SUMMARY = new Set([
  "Period", "Forecast", "Actual", "Healthy", "so far", "no data", "today", "Today", "Yesterday",
  "days", "Sex", "Boy", "Girl", "as of", "Latest", "day", "feed", "per feed", "per day", "feeds/day",
  "Calculate", "Recalculate", "Sources:", "Healthy range", "At a glance",
  "Notify",
  "Overall", "pts", "entries", "tie", "Standings",
]);
const I18N_SUMMARY_KEYS = {};
for (const lang of Object.keys(I18N)) {
  I18N_SUMMARY_KEYS[lang] = Object.keys(I18N[lang])
    .filter((k) => !I18N_NO_SUMMARY.has(k))
    .sort((a, b) => b.length - a.length);
}

function detectDefaultLang() {
  const nav = (navigator.language || "en").toLowerCase();
  return nav.startsWith("uk") ? "uk" : "en";
}

function t(str) {
  if (str == null) return str;
  const dict = I18N[state.lang];
  return (dict && dict[str]) ?? str;
}

// For strings *composed* elsewhere (server-side summaries) rather than
// looked up whole - swaps every known phrase it contains.
function tSummary(str) {
  if (!str || state.lang === "en") return str;
  const dict = I18N[state.lang];
  let result = str;
  for (const key of I18N_SUMMARY_KEYS[state.lang]) {
    if (result.includes(key)) result = result.split(key).join(dict[key]);
  }
  return result.replace(/(\d)h\b/g, "$1 год").replace(/(\d)m\b/g, "$1 хв"); // "9h 40m"
}

function setLang(lang) {
  state.lang = lang;
  setCookie("bm_lang", lang);
  document.documentElement.lang = lang;
  applyStaticTranslations();
  syncPushLang();
  loadDashboard();
  loadTab(state.tab);
}

// Static (load-time, never-rebuilt) chrome text - tab labels, section
// headings, modal titles baked into index.html rather than generated by JS.
function applyStaticTranslations() {
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = t(el.dataset.i18n);
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
    el.placeholder = t(el.dataset.i18nPlaceholder);
  });
  document.querySelectorAll("[data-i18n-label]").forEach((el) => {
    el.setAttribute("aria-label", t(el.dataset.i18nLabel));
    if (el.tagName !== "LABEL") el.title = t(el.dataset.i18nLabel);
  });
  document.querySelectorAll("[data-i18n-title]").forEach((el) => (el.title = t(el.dataset.i18nTitle)));
}

const state = {
  tab: "dashboard",
  trackingTab: "history",
  children: [],
  child: null, // the one this page is about; changing it reloads the page
  choreTypes: [], // switched on for this child
  knownTypes: [], // all of them
  currentEdit: null, // {mode: 'create'|'edit', choreType, eventId}
  profile: null,
  lang: getCookie("bm_lang") || detectDefaultLang(),
  people: [],
  push: null, // this device's push status, see loadPushState()
  pushStatus: null, // what the server reports about delivery, see loadPushStatus()
  // Competition page: selected period, and which boards this device hides (cookies)
  competition: {
    data: null,
    period: getCookie("bm_competition_period") || "7",
    hidden: new Set(), // board ids the household excluded - shared, from the server
  },
  // Stats page selection; period/forecast persist in cookies. Validated in init.
  stats: { key: null, days: getCookie("bm_stats_days") || "90", forecast: getCookie("bm_stats_forecast") || "0" },
};

// Who is signed in (see account.js): entries are attributed to them by
// default, and a viewer can look at everything but change nothing.
function currentPersonId() {
  return state.me?.person_id ?? null;
}

const canEdit = () => state.me?.role !== "viewer";

function personName(id) {
  const p = state.people.find((p) => p.id === id);
  return p ? p.name : null;
}

// ---------- helpers ----------

// The server's own explanation when it gave one, else the raw answer.
function errorText(status, body) {
  try {
    const { detail } = JSON.parse(body);
    const lacks = "The Immich API key lacks the permission"; // followed by which
    if (typeof detail === "string" && detail.startsWith(lacks)) return t(lacks) + detail.slice(lacks.length);
    if (typeof detail === "string") return t(detail);
    if (Array.isArray(detail)) return detail.map((d) => d.msg).join("; "); // a value the server can't accept
  } catch (err) {
    /* not JSON */
  }
  return `${status}: ${body}`;
}

// The request itself; `api()` in offline.js wraps it for when there is no
// connection. Errors say with `offline` that the server wasn't reached at all.
async function apiFetch(path, { timeout, child, ...opts } = {}) {
  const stop = new AbortController();
  const timer = timeout && setTimeout(() => stop.abort(), timeout);
  const unreachable = () => Object.assign(new Error(t("Could not reach the server.")), { offline: true });
  try {
    return await apiAnswer(path, { ...opts, signal: stop.signal }, child ?? state.child?.id, unreachable);
  } catch (err) {
    // a broken connection or our own time limit, also in the middle of the answer
    throw err.name === "AbortError" || err instanceof TypeError ? unreachable() : err;
  } finally {
    clearTimeout(timer);
  }
}

async function apiAnswer(path, opts, child, unreachable) {
  const res = await fetch(path, {
    // the server refuses changes without X-Requested-With (see app/auth.py)
    headers: { "Content-Type": "application/json", "X-Requested-With": "MyChild", ...(child ? { "X-Child": child } : {}) },
    ...opts,
  });
  if ([502, 503, 504].includes(res.status) && !/json/.test(res.headers.get("Content-Type") || "")) throw unreachable(); // the proxy is up, the app isn't
  if (res.status === 401) sessionEnded();
  if (!res.ok) {
    const body = await res.text();
    const err = new Error(errorText(res.status, body));
    err.status = res.status;
    try {
      err.detail = JSON.parse(body).detail; // some answers carry more than a sentence
    } catch (e) {
      /* not JSON */
    }
    throw err;
  }
  if (res.status === 204) return null;
  return res.json();
}

function toast(msg) {
  const el = document.getElementById("toast");
  document.getElementById("action-toast").classList.add("hidden"); // same spot
  el.textContent = tSummary(msg);
  el.classList.remove("hidden");
  setTimeout(() => el.classList.add("hidden"), 2500);
}

// "45m", "2h 5m", "3d 4h"
function shortTime(mins) {
  const [d, h, m] = state.lang === "uk" ? [" д", " год", " хв"] : ["d", "h", "m"];
  const two = (a, x, b, y) => (b ? `${a}${x} ${b}${y}` : `${a}${x}`);
  if (mins < 60) return `${mins}${m}`;
  if (mins < 1440) return two(Math.floor(mins / 60), h, mins % 60, m);
  return two(Math.floor(mins / 1440), d, Math.floor((mins % 1440) / 60), h);
}

function fmtDurationMinutes(minutes) {
  minutes = Math.round(minutes);
  if (minutes <= 90) return `${minutes}${t("min")}`;
  return shortTime(minutes);
}

// Formats a field's value for display given its declared type/display hint
// (e.g. duration fields as "2h 15m" instead of raw minutes).
function fmtFieldValue(field, value) {
  if (field.display === "duration") return fmtDurationMinutes(value);
  return `${value}${field.unit || ""}`;
}

// Absolute clock time (e.g. "14:05"), shown alongside relative due text so
// it's clear exactly when "next"/"overdue" actually is, not just how long.
function fmtClockTime(dateOrIso) {
  const d = dateOrIso instanceof Date ? dateOrIso : new Date(dateOrIso);
  return d.toLocaleTimeString(locale(), { hour: "2-digit", minute: "2-digit" });
}

// bare=true returns just the duration ("2h 15m"), no "ago"/"in" wrapper -
// used where the caller supplies its own prefix (e.g. "Overdue by 2h 15m").
function fmtRelative(dateIso, futureLabel = "in", bare = false) {
  const now = new Date();
  const d = new Date(dateIso);
  let diffMs = d - now;
  const future = diffMs >= 0;
  diffMs = Math.abs(diffMs);
  const mins = Math.round(diffMs / 60000);
  if (mins < 1) return t("just now");
  const text = shortTime(mins);
  if (bare) return text;
  return future ? `${t(futureLabel)} ${text}` : `${text} ${t("ago")}`;
}

function toLocalInputValue(date) {
  const d = date ? new Date(date) : new Date();
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function fromLocalInputValue(str) {
  // datetime-local value is local time with no timezone; Date() parses it as local.
  return str ? new Date(str).toISOString() : null;
}

// ---------- tabs ----------

// History, Days and Stats live together under "Tracking" in the main navigation,
// with their own switcher.
const TRACKING_TABS = ["history", "days", "stats"];

function loadTab(name) {
  if (name === "story") loadStory();
  if (name === "milestones") loadMilestones();
  if (name === "health") loadHealth();
  if (name === "history") loadHistory();
  if (name === "days") loadDays();
  if (name === "stats") {
    if (document.getElementById("stats-detail").classList.contains("hidden")) loadStatsOverview();
    else loadStats();
  }
  if (name === "competition") loadCompetition();
  if (name === "dashboard" && state.statuses) loadDashboard().catch(() => {});
  if (name === "settings") loadSettings();
}

// `address` is a page, or a page and a view in it: "story/photos", "stats/feeding".
function showTab(address) {
  let [name, view, more] = address.split("/");
  if (name === "tracking") name = state.trackingTab;
  if (!document.getElementById(`tab-${name}`)) name = "dashboard";
  const tracking = TRACKING_TABS.includes(name);
  if (tracking) state.trackingTab = name;
  const again = state.tab === name;
  state.tab = name;
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${name}`));
  document.querySelectorAll("[data-tab]").forEach((b) => {
    const on = b.dataset.tab === name || (tracking && b.dataset.tab === "tracking");
    b.classList.toggle("active", on);
    if (on) b.setAttribute("aria-current", "page");
    else b.removeAttribute("aria-current");
  });
  document.getElementById("tracking-nav").classList.toggle("hidden", !tracking);
  document.getElementById("more-btn").classList.toggle("active", ["milestones", "health", "competition", "settings"].includes(name));
  if (NAV_VIEWS[name]?.all.includes(view)) NAV_VIEWS[name].set(view, more);
  if (!again) window.scrollTo(0, 0);
  if (name === "stats") choreType(view) ? showStatsDetail(view) : showStatsOverview();
  else {
    went(); // nav.js
    loadTab(name);
  }
}

function initTabs() {
  document.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-tab]");
    if (btn) showTab(btn.dataset.tab);
  });
}

// ---------- dashboard ----------

async function loadChoreTypes() {
  // entries of types that are switched off still show up in the history
  state.knownTypes = await api("/api/chore-types?include_disabled=true");
  state.choreTypes = state.knownTypes.filter((c) => c.enabled);
}

function choreType(key) {
  return state.knownTypes.find((c) => c.key === key);
}

function fmtAge(days) {
  if (days == null) return null;
  const u = state.lang === "uk" ? { d: "д", w: "тиж", mo: "міс", y: "р" } : { d: "d", w: "w", mo: "mo", y: "y" };
  if (days < 0) return `${state.lang === "uk" ? "очікуємо через" : "due in"} ${Math.abs(days)}${u.d}`;
  if (days < 14) return `${days}${u.d}`;
  if (days < 70) {
    const w = Math.floor(days / 7);
    const d = days % 7;
    return d ? `${w}${u.w} ${d}${u.d}` : `${w}${u.w}`;
  }
  const months = days / 30.44;
  if (months >= 24) {
    const y = Math.floor(days / 365.25);
    const m = Math.floor((days - y * 365.25) / 30.44);
    return m ? `${y}${u.y} ${m}${u.mo}` : `${y}${u.y}`;
  }
  return `${months.toFixed(months < 10 ? 1 : 0)}${u.mo}`;
}

// ---------- small drawing helpers ----------

// The shapes are in index.html.
const icon = (name) => `<svg class="ico" aria-hidden="true"><use href="#i-${name}"/></svg>`;

// Kinds the app knows have their colour in style.css; own ones get one from their name.
const CAT_COLORS = new Set(["feeding", "sleep", "diaper", "water", "pumping", "probiotic", "bath", "weight", "height", "head"]);
function catAttr(key, cls = "", style = "") {
  if (CAT_COLORS.has(key)) return `class="${cls} cat-${key}"${style && ` style="${style}"`}`;
  let hue = 0;
  for (const c of String(key)) hue = (hue * 31 + c.charCodeAt(0)) % 360;
  return `class="${cls}" style="--cat:hsl(${hue} 42% 52%);${style}"`;
}
const badgeHtml = (key, emoji) => `<span ${catAttr(key, "badge-ico")} aria-hidden="true">${esc(emoji)}</span>`;

// Sets innerHTML only when it differs, so the regular refresh costs nothing
// and never closes, scrolls or unfocuses what is on screen.
function setHtml(el, html) {
  if (el.shownHtml === html) return false;
  el.innerHTML = html;
  el.shownHtml = html;
  return true;
}

// "4 months 12 days"
function exactAge(profile) {
  if (!profile?.birth_date) return "";
  const a = ageParts(profile.birth_date, todayIso());
  if (a.total < 0) return fmtAge(profile.age_days) || "";
  if (a.months < 1) return nDays(a.total);
  return a.months >= 24 || !a.days ? monthsText(a.months) : `${monthsText(a.months)} ${nDays(a.days)}`;
}

function renderBabyInfoBar(profile, statuses) {
  const last = (key) => statuses.find((s) => s.chore_type === key)?.last_event?.data;
  const uk = state.lang === "uk";
  const chip = (value, label) => `<div class="info-chip"><span class="info-val">${value}</span><span class="info-lbl">${t(label)}</span></div>`;
  const w = last("weight")?.weight_g;
  const h = last("height")?.height_cm;
  const chips = [w != null ? chip(`${(w / 1000).toFixed(2)} ${uk ? "кг" : "kg"}`, "weight") : "", h != null ? chip(`${h} ${uk ? "см" : "cm"}`, "height") : ""].join("");
  const day = new Date().toLocaleDateString(locale(), { weekday: "long", day: "numeric", month: "long" });
  setHtml(
    document.getElementById("baby-info-bar"),
    `<div class="hero-who">${heroPhotoHtml(profile?.name)}<div><h1>${esc(profile?.name || t("Today"))}</h1><p>${esc([exactAge(profile), day].filter(Boolean).join(" · "))}</p></div></div>${chips ? `<div class="info-chips">${chips}</div>` : ""}`
  );
}

// Live facts from the server for a card (sleep: how long asleep/awake, last sleep).
function extraFacts(x) {
  if (!x) return [];
  const d = fmtDurationMinutes;
  const parts = [];
  if (x.sleeping_minutes != null) {
    parts.push(`${t("Asleep for")} <b>${d(x.sleeping_minutes)}</b>`);
    if (x.awake_before_minutes != null) parts.push(`${t("awake before")} ${d(x.awake_before_minutes)}`);
    if (x.last_sleep_minutes != null) parts.push(`${t("last sleep")} ${d(x.last_sleep_minutes)}`);
  } else {
    if (x.awake_minutes != null) parts.push(`${t("Awake for")} <b>${d(x.awake_minutes)}</b>`);
    if (x.last_sleep_minutes != null) parts.push(`${t("slept")} ${d(x.last_sleep_minutes)}`);
    if (x.awake_before_minutes != null) parts.push(`${t("awake before")} ${d(x.awake_before_minutes)}`);
  }
  return parts;
}

// When the next one is due, in words.
function dueInfo(s) {
  const mode = (s.schedule && s.schedule.mode) || "off";
  const daily = mode === "calendar_day" && !s.next_due_overridden;
  let text = "";
  let cls = "ok";
  if (!s.reminder_enabled) {
    // switched off in Settings - say so (only for chores that have a
    // reminder to switch off), rather than silently showing nothing
    if (mode !== "off") [text, cls] = [t("Reminder off"), "off"];
  } else if (daily && s.last_event) {
    // "once per day" reminders reset at local midnight, not 24h after the
    // last one - a live countdown-to-midnight isn't meaningful, so show
    // "Tomorrow" once satisfied, or an overdue-by based on the last time + 24h
    // (a more intuitive reference than "since midnight").
    if (!s.overdue) text = t("Next: tomorrow");
    else {
      cls = "overdue";
      const since = new Date(new Date(s.last_event.timestamp).getTime() + 24 * 3600 * 1000);
      text = since <= new Date() ? `${t("Overdue by")} ${fmtRelative(since.toISOString(), "in", true)} (${fmtClockTime(since)})` : t("Due today");
    }
  } else if (s.next_due) {
    cls = s.overdue ? "overdue" : "ok";
    text = s.overdue
      ? `${t("Overdue by")} ${fmtRelative(s.next_due, "in", true)} (${fmtClockTime(s.next_due)})`
      : `${t("Next")} ${entryTime(s.next_due)} · ${t("in")} ${fmtRelative(s.next_due, "in", true)}`;
  }
  if (!text) return null;
  if (s.next_due_overridden && s.reminder_enabled) text += " ✎";
  // an alarm only for a real future time: not the daily kind, not overdue
  const alarm = s.next_due && !s.overdue && !daily;
  let share = null; // of the interval that has passed
  if (alarm && s.last_event) {
    const from = +new Date(s.last_event.timestamp);
    const all = +new Date(s.next_due) - from;
    if (all > 0) share = Math.round(Math.min(1, Math.max(0, (Date.now() - from) / all)) * 100);
  }
  return { text, cls, alarm, edit: s.reminder_enabled && mode !== "off", share };
}

// The buttons of one kind, on its card and in the "Add" sheet. Start and end
// of a sleep, and the one-tap presets, are recorded at once without a form
// ("right now" is nearly always meant); "+" opens the form.
function actionsHtml(s, ct) {
  const more = (action, title) => `<button type="button" class="quick-btn more-btn" data-action="${action}" title="${t(title)}" aria-label="${t(title)}: ${esc(t(ct.label))}">${icon("plus")}</button>`;
  let buttons;
  if (!ct) return "";
  if (ct.has_start_end) {
    buttons = s?.open_event_id
      ? `<button type="button" class="quick-btn end-btn" data-action="quick-end">${t("End")} ${esc(t(ct.label))}</button>${more("end", "Edit exact time")}`
      : `<button type="button" class="quick-btn" data-action="quick-start">${t("Start")} ${esc(t(ct.label))}</button>${more("start", "Edit exact time")}`;
  } else if (ct.quick_actions?.some((qa) => qa.shown !== false)) {
    // those not in use at the moment are left out (see kinds.js)
    buttons = `${ct.quick_actions.map((qa, i) => (qa.shown === false ? "" : `<button type="button" class="quick-btn" data-quick="${i}">${esc(tSummary(qa.label))}</button>`)).join("")}${more("new", "Start a new one")}`;
  } else {
    buttons = `<button type="button" class="quick-btn" data-action="new">${t(s?.active_session_event_id ? "+ New" : "+ Log now")}</button>`;
  }
  return `<div class="quick-actions-row">${buttons}</div>`;
}

function cardHtml(s) {
  const ct = choreType(s.chore_type);
  const ev = s.last_event;
  const due = dueInfo(s);
  const button = (action, name, title) => `<button type="button" class="icon-btn" data-action="${action}" title="${t(title)}" aria-label="${t(title)}">${icon(name)}</button>`;
  const since = { pee: "💧", poop: "💩" };
  const facts = [
    ...Object.entries(s.last_true || {}).map(([f, ts]) => `${since[f] || t(f)} ${fmtRelative(ts)}`),
    ...extraFacts(s.extra),
  ];
  const today = (ct ? ct.fields : []).filter((f) => f.numeric_stat && (s.today[f.name] || 0) > 0).map((f) => esc(`${t(f.label)}: ${fmtFieldValue(f, s.today[f.name])}`));
  if (today.length) facts.push(`${t("Today:")} ${today.join(", ")}`);
  const slots = (s.slots_today || []).map((sl) => {
    const tip = sl.done_at ? `${t("done at")} ${fmtClockTime(sl.done_at)}` : sl.missed ? t("missed") : t("upcoming");
    return `<span class="slot ${sl.done_at ? "done" : sl.missed ? "missed" : ""}" title="${tip}">${sl.done_at ? "✓ " : ""}${sl.time}</span>`;
  });
  const said = ev ? plainSummary(ev, s.icon) : "";
  const mins = ev ? (Date.now() - new Date(ev.timestamp)) / 60000 : 0;
  const pencil = !ev || !canEdit() ? "" : `<button type="button" class="icon-btn card-edit" data-action="edit-last" title="${t("Edit last entry")}" aria-label="${t("Edit last entry")}: ${esc(t(s.label))}">${icon("edit")}</button>`;
  const top = `${badgeHtml(s.chore_type, s.icon)}<span class="card-main"><span class="label">${esc(t(s.label))}${s.open_event_id ? `<span class="live-pill">${t("now")}</span>` : ""}</span>
      <span class="last-summary">${ev ? esc(said === t(s.label) ? entryTime(ev.timestamp) : said) : t("No events yet")}</span></span>
      ${ev ? `<span class="card-when"><b>${mins < 1 ? t("now") : fmtRelative(ev.timestamp, "in", true)}</b><small>${mins < 1 ? "" : t(mins < 0 ? "ahead" : "ago")}</small></span>` : ""}`;
  return `<article ${catAttr(s.chore_type, `card ${ev ? "" : "no-entry"} ${due?.cls === "overdue" ? "overdue" : ""}`)} data-card="${esc(s.chore_type)}">
    <div class="card-head"><button type="button" class="card-top" data-action="stats" title="${t("Statistics")}">${top}</button>${pencil}</div>
    ${
      due
        ? `<div class="due ${due.cls}"><div class="due-line"><span>${due.text}</span><span class="due-btns">${due.edit ? button("edit-due", "clock", "Change the next reminder time") : ""}${
            due.alarm ? button("alarm", "bell", "Add a calendar alarm for this") : ""
          }</span></div>${due.share == null ? "" : `<div class="due-bar"><i style="width:${due.share}%"></i></div>`}</div>`
        : ""
    }
    ${facts.length ? `<div class="since-row">${facts.map((p) => `<span>${p}</span>`).join("")}</div>` : ""}
    ${slots.length ? `<div class="slots-row" title="${t("Aimed times today")}">${slots.join("")}</div>` : ""}
    ${s.chore_type === "feeding" ? plannedMealsHtml() : ""}
    ${actionsHtml(s, ct)}
  </article>`;
}

// "14:05", with the day unless it is today
function entryTime(iso) {
  const d = new Date(iso);
  const today = d.toDateString() === new Date().toDateString();
  return `${today ? "" : `${d.toLocaleDateString(locale(), { weekday: "short", day: "numeric", month: "short" })}, `}${fmtClockTime(d)}`;
}

// An entry in words, without the icon that is shown beside it anyway.
function plainSummary(ev, emoji) {
  const text = tSummary(ev.summary);
  return emoji && text.startsWith(emoji) ? text.slice(emoji.length).trim() || t(choreType(ev.chore_type)?.label) : text;
}

const statusOf = (key) => (state.statuses || []).find((s) => s.chore_type === key);

// Cards and the "Add" sheet are redrawn often, so their clicks are caught here.
function onActionClick(e) {
  let btn = e.target.closest("[data-action], [data-quick]");
  // anywhere else on a card is the same as its heading
  if (!btn && !e.target.closest("button, a, input, select, label")) btn = e.target.closest("#cards [data-card]")?.querySelector('[data-action="stats"]');
  const key = btn?.closest("[data-card]")?.dataset.card;
  if (!key) return;
  const ct = choreType(key);
  const s = statusOf(key) || { chore_type: key };
  if (typeof closeSheet === "function") closeSheet();
  if (btn.dataset.quick != null) {
    const qa = ct.quick_actions[Number(btn.dataset.quick)];
    if (["increment", "absolute", "log"].includes(qa.mode)) runFieldQuickAction(key, qa, s);
    else logQuickAction(key, qa);
    return;
  }
  const action = btn.dataset.action;
  if (action === "stats") showTab(`stats/${key}`);
  else if (action === "alarm") downloadAlarmICS(s.label, s.next_due);
  else if (action === "edit-due") openDueModal(s);
  else if (action === "edit-last") editLastEntry(key, s.last_event.id).catch((err) => toast("Error: " + err.message));
  else handleCardAction(key, action, (ct.has_start_end ? s.open_event_id : s.active_session_event_id) || null).catch((err) => toast("Error: " + err.message));
}
document.getElementById("cards").addEventListener("click", onActionClick);

let dashboardRequest = 0;
async function loadDashboard() {
  const request = ++dashboardRequest;
  let [statuses, profile] = await Promise.all([api("/api/status"), api("/api/profile"), loadRibbon(), loadTodaysPlan()]);
  if (!state.tzSynced) {
    profile = await syncTimezone(profile);
    state.tzSynced = true;
  }
  if (request !== dashboardRequest) return; // a newer answer is on its way
  renderDashboard(statuses, profile);
  maybePromptMissingAmount(statuses);
}

function renderDashboard(statuses, profile) {
  checkBackups();
  state.profile = profile;
  state.statuses = statuses;
  renderBabyInfoBar(profile, statuses);
  setHtml(document.getElementById("cards"), myCardsHtml(statuses));
  renderRibbon();
}

// ---------- change next reminder time ----------
//
// A one-off override for the current cycle (e.g. a longer gap after a night
// feed) - it reverts to the normal interval as soon as the next event is
// logged. The server just stores an absolute instant.

function closeDueModal() {
  document.getElementById("due-modal-backdrop").classList.add("hidden");
}

async function setNextDue(key, date) {
  try {
    await api(`/api/chore-types/${key}/next-due`, {
      method: "PUT",
      body: JSON.stringify({ due_at: date ? date.toISOString() : null }),
    });
  } catch (err) {
    toast(t("Error: ") + err.message);
    return;
  }
  closeDueModal();
  toast(date ? "Reminder time updated" : "Reminder reset to default");
  loadDashboard();
}

async function openDueModal(s) {
  if (!canEdit()) return;
  document.getElementById("due-modal-title").textContent = `${s.icon} ${t(s.label)}`;
  const presets = await rankedPresets(`due:${s.chore_type}`, [30, 60, 120, 180, 240, 300, 360], 7);
  const presetLabel = (m) => (m < 60 ? `${m}${t("min")}` : m % 60 === 0 ? `${m / 60}h` : `${Math.floor(m / 60)}h ${m % 60}${t("min")}`);
  const current = s.next_due
    ? `${t(s.overdue ? "Overdue by" : "Next")} ${fmtRelative(s.next_due, "in", true)} (${fmtClockTime(s.next_due)})`
    : "";
  const body = document.getElementById("due-modal-body");
  body.innerHTML = `
    ${current ? `<div class="due-current">${current}</div>` : ""}
    <div class="field">
      <label>${t(s.last_event ? "Next one after the last event" : "Remind me in")}</label>
      <div class="preset-row">
        ${presets.map((m) => `<button type="button" class="btn secondary" data-min="${m}">${presetLabel(m)}</button>`).join("")}
      </div>
    </div>
    <div class="field">
      <label>${t("Or at a specific time")}</label>
      <div class="row">
        <input type="time" id="due-time" style="flex:1 1 120px">
        <button type="button" class="btn" id="due-time-set">${t("Set time")}</button>
      </div>
    </div>
    ${s.next_due_overridden ? `<button type="button" class="btn secondary" id="due-reset" style="width:100%">${t("Reset to default")}</button>` : ""}
  `;
  const timeInput = body.querySelector("#due-time");
  if (s.next_due) timeInput.value = fmtClockTime24(new Date(s.next_due));
  body.querySelectorAll("[data-min]").forEach((btn) =>
    btn.addEventListener("click", () => {
      // relative to the last logged event, not to "now"; only without any
      // event on record does "now" make sense as the starting point
      const base = s.last_event ? new Date(s.last_event.timestamp).getTime() : Date.now();
      recordUsage(`due:${s.chore_type}`, Number(btn.dataset.min));
      setNextDue(s.chore_type, new Date(base + Number(btn.dataset.min) * 60000));
    })
  );
  body.querySelector("#due-time-set").addEventListener("click", () => {
    if (!timeInput.value) return;
    const [hh, mm] = timeInput.value.split(":").map(Number);
    const at = new Date();
    at.setHours(hh, mm, 0, 0);
    if (at <= new Date()) at.setDate(at.getDate() + 1); // that time already passed today -> tomorrow
    // the interval this works out to (from the last event) also counts as a "used" value
    const from = s.last_event ? new Date(s.last_event.timestamp).getTime() : Date.now();
    const gap = Math.round((at.getTime() - from) / 300000) * 5;
    if (gap > 0 && gap <= 24 * 60) recordUsage(`due:${s.chore_type}`, gap);
    setNextDue(s.chore_type, at);
  });
  const reset = body.querySelector("#due-reset");
  if (reset) reset.addEventListener("click", () => setNextDue(s.chore_type, null));
  document.getElementById("due-modal-backdrop").classList.remove("hidden");
}

// Date/time inputs: open the native calendar / clock picker on a click or tap
// anywhere in the field (browsers by default only open it from the tiny
// indicator icon, so on many devices tapping the field seemed to do nothing).
document.addEventListener("click", (e) => {
  const el = e.target;
  if (!(el instanceof HTMLInputElement) || !["date", "time", "datetime-local"].includes(el.type)) return;
  if (el.readOnly || el.disabled || typeof el.showPicker !== "function") return;
  try {
    el.showPicker();
  } catch (err) {
    /* picker already open / not allowed - the field stays editable by keyboard */
  }
});

// "HH:MM" in 24h, as <input type="time"> requires (fmtClockTime is locale-formatted)
function fmtClockTime24(d) {
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

document.getElementById("due-modal-close").addEventListener("click", closeDueModal);
document.getElementById("due-modal-backdrop").addEventListener("click", (e) => {
  if (e.target.id === "due-modal-backdrop") closeDueModal();
});

// ---------- most-used values ("smart presets") ----------

// Preset values for a scope: the `n` most commonly used lately (topped up
// with the defaults when history is short), shown in ascending order so
// they're easy to scan.
async function rankedPresets(scope, defaults, n = defaults.length) {
  let used = [];
  try {
    used = (await api("/api/common-values"))[scope] || [];
  } catch (err) {
    /* offline: just the defaults */
  }
  const out = used.slice(0, n);
  for (const d of defaults) {
    if (out.length >= n) break;
    if (!out.includes(d)) out.push(d);
  }
  return out.sort((a, b) => a - b);
}

function recordUsage(scope, value) {
  api("/api/usage", { method: "POST", body: JSON.stringify({ scope, value }) }).catch(() => {});
}

// ---------- duplicate guard ----------

const DUPLICATE_GAP_MIN = 10;

// Before recording a NEW event of this type: if the previous one is under 10
// minutes old, ask whether it's really another one. Resolves true to go
// ahead; false if cancelled (or the user chose to edit the previous entry).
async function confirmNotDuplicate(choreTypeKey) {
  let st;
  try {
    st = await api(`/api/status/${choreTypeKey}`);
  } catch (err) {
    return true;
  }
  const last = st.last_event;
  if (!last) return true;
  const mins = (Date.now() - new Date(last.timestamp).getTime()) / 60000;
  if (mins < 0 || mins >= DUPLICATE_GAP_MIN) return true;
  const ago = Math.max(1, Math.round(mins));
  const ct = choreType(choreTypeKey);
  const text =
    state.lang === "uk"
      ? `Останній запис "${tSummary(last.summary)}" (${t(ct ? ct.label : choreTypeKey)}) зроблено ${ago} хв тому. Додати ще один?`
      : `The last "${tSummary(last.summary)}" (${t(ct ? ct.label : choreTypeKey)}) was recorded ${ago} min ago. Add another one?`;
  const ans = await askModal(t("Possible duplicate"), esc(text), [
    { label: t("Add new anyway"), value: "new", primary: true },
    { label: t("Edit the previous one"), value: "edit" },
    { label: t("Cancel"), value: null },
  ]);
  if (ans === "new") return true;
  if (ans === "edit") await editLastEntry(choreTypeKey, last.id);
  return false;
}

// If the baby is asleep (an open sleep, or any start/end type), logging
// something else usually means they woke up - offer to end the sleep first.
async function confirmSleepOpen(choreTypeKey) {
  const self = choreType(choreTypeKey);
  // pumping and the like say nothing about whether the baby is awake
  if (self && (self.has_start_end || !self.per_child || DONE_ASLEEP.has(choreTypeKey))) return true;
  const open = state.choreTypes.filter((c) => c.key === "sleep");
  for (const c of open) {
    let st;
    try {
      st = await api(`/api/status/${c.key}`);
    } catch (err) {
      continue;
    }
    if (!st.open_event_id) continue;
    const since = st.last_event ? fmtRelative(st.last_event.timestamp) : "";
    const ans = await askModal(
      `${c.icon} ${t(c.label)}`,
      state.lang === "uk"
        ? `Малюк зараз спить (${since}). Завершити сон?`
        : `The baby is asleep (started ${since}). End sleep now?`,
      [
        { label: t("Yes, end sleep"), value: "end", primary: true },
        { label: t("No, keep sleeping"), value: "keep" },
        { label: t("Cancel"), value: null },
      ]
    );
    if (ans === null) return false;
    if (ans === "end") await quickEnd(st.open_event_id);
  }
  return true;
}

// Everything to settle before a NEW event of this type is recorded.
// Items done once a day (probiotic, bath, ... - schedule "once per calendar
// day" or a single aimed time): when something else is being logged around the
// time such an item is usually done and it isn't logged today, ask about it.
let usualStatuses = null;

function minutesNow() {
  const n = new Date();
  return n.getHours() * 60 + n.getMinutes();
}

// signed distance in minutes from "usual" to now, across midnight
function minutesPastUsual(usual) {
  const [h, m] = usual.split(":").map(Number);
  let diff = minutesNow() - (h * 60 + m);
  if (diff > 720) diff -= 1440;
  if (diff < -720) diff += 1440;
  return diff;
}

async function askDailyDue(excludeKey) {
  let statuses;
  try {
    statuses = await api("/api/status");
  } catch (err) {
    return;
  }
  usualStatuses = statuses;
  for (const s of statuses) {
    if (s.chore_type === excludeKey || !s.usual_time || s.done_today || !s.reminder_enabled) continue;
    const ct = choreType(s.chore_type);
    if (!ct || ct.has_start_end) continue;
    const diff = minutesPastUsual(s.usual_time);
    if (diff < -(s.usual_before ?? 45) || diff > (s.usual_after ?? 150)) continue;
    const key = `daily:${s.chore_type}`;
    if (askedRecently[key] && Date.now() - askedRecently[key] < 2 * 3600000) continue;
    const name = `${s.icon} ${t(s.label)}`;
    const text =
      state.lang === "uk"
        ? `${name} зазвичай відбувається близько ${s.usual_time}, а сьогодні ще не записано. Записати зараз?`
        : `${name} is usually done around ${s.usual_time} and isn't logged today. Log it now?`;
    const ans = await askModal(name, esc(text), [
      { label: t("Yes, log it now"), value: true, primary: true },
      { label: t("Not yet"), value: false },
    ]);
    if (ans) {
      try {
        await api("/api/events", {
          method: "POST",
          body: JSON.stringify({ chore_type: s.chore_type, data: {}, person_id: currentPersonId() }),
        });
        toast(`${name} ${t("logged")}`);
        refreshCurrentView();
      } catch (err) {
        toast(t("Error: ") + err.message);
      }
    } else {
      askedRecently[key] = Date.now();
    }
  }
}

async function confirmNewEvent(choreTypeKey) {
  if (!(await confirmNotDuplicate(choreTypeKey))) return false;
  if (!(await confirmSleepOpen(choreTypeKey))) return false;
  await askDailyDue(choreTypeKey);
  return true;
}

// ---------- follow-up questions around feeding ----------

// Generic question dialog: resolves with the clicked button's value, or null
// when dismissed (X / click outside). buttons: [{label, value, primary?}]
function askModal(title, text, buttons) {
  return new Promise((resolve) => {
    const backdrop = document.getElementById("ask-modal-backdrop");
    document.getElementById("ask-modal-title").textContent = title;
    const body = document.getElementById("ask-modal-body");
    body.innerHTML = `${text ? `<p class="ask-text">${text}</p>` : ""}
      <div class="ask-buttons">${buttons
        .map((b, i) => `<button type="button" class="btn ${b.primary ? "" : "secondary"}" data-i="${i}">${esc(b.label)}</button>`)
        .join("")}</div>`;
    const done = (v) => {
      backdrop.classList.add("hidden");
      backdrop.onclick = null;
      document.getElementById("ask-modal-close").onclick = null;
      resolve(v);
    };
    body.querySelectorAll("[data-i]").forEach((el) => el.addEventListener("click", () => done(buttons[el.dataset.i].value)));
    document.getElementById("ask-modal-close").onclick = () => done(null);
    backdrop.onclick = (e) => {
      if (e.target === backdrop) done(null);
    };
    backdrop.classList.remove("hidden");
  });
}

const DIAPER_ASK_AFTER_MIN = 120;
const AMOUNT_PROMPT_AFTER_MIN = 10;
let amountFirstCheck = true; // first dashboard load of this page view
const askedRecently = {}; // question key -> time it was answered "no" / dismissed
const amountDismissed = new Set(); // feeding event ids whose auto-popup was dismissed

// A feeding "has an amount" once any breast/formula total exists.
function feedingMissingAmount(status) {
  const ev = status && status.last_event;
  if (!ev) return null;
  const d = ev.data || {};
  if (!(d.entries || []).some((e) => MILK_METHODS.has(e?.method))) return null; // food isn't measured in ml
  if (d.total_amount_ml != null || d.total_breast_amount_ml != null || d.total_formula_amount_ml != null) return null;
  return ev;
}

async function promptFeedAmount(ev) {
  const presets = await rankedPresets("feeding", [30, 60, 90, 120, 150], 5);
  const entries = (ev.data.entries || []).filter((e) => MILK_METHODS.has(e?.method));
  const methodName = {
    breast: "Breast", breast_left: "Breast (left)", breast_right: "Breast (right)", pumped: "Pumped milk (bottle)", formula: "Formula", milk: "Milk (cow's or other)",
  };
  const last = entries[entries.length - 1];
  const what = last && methodName[last.method] ? ` (${t(methodName[last.method])})` : "";
  const choice = await askModal(
    t("How much did the baby eat?"),
    esc(`${tSummary(ev.summary)}${what} · ${fmtRelative(ev.timestamp)}`),
    [
      ...presets.map((m) => ({ label: `${m} ml`, value: m })),
      { label: t("Enter other amount"), value: "other" },
      { label: t("Skip"), value: null },
    ]
  );
  let amount = choice;
  if (choice === "other") {
    const typed = prompt(t("Amount (ml)"));
    amount = typed ? Number(typed) : null;
  }
  if (!amount || Number.isNaN(amount)) {
    amountDismissed.add(ev.id);
    return false;
  }
  // put the amount on the newest checkpoint that has none yet
  const fresh = await api(`/api/events/${ev.id}`);
  const list = [...(fresh.data.entries || [])];
  let idx = -1;
  for (let i = list.length - 1; i >= 0; i--) {
    if (MILK_METHODS.has(list[i].method) && list[i].amount_ml == null && list[i].weight_after_g == null) {
      idx = i;
      break;
    }
  }
  if (idx < 0) idx = list.findLastIndex((e) => MILK_METHODS.has(e.method));
  if (idx >= 0) list[idx] = { ...list[idx], amount_ml: amount };
  await api(`/api/events/${ev.id}`, { method: "PUT", body: JSON.stringify({ data: { ...fresh.data, entries: list } }) });
  toast(t("Saved"));
  return true;
}

// Time-based nudge from the dashboard refresh: 15 min after a feeding was
// logged without any amount, ask once (until dismissed).
let askBusy = false;
async function maybePromptMissingAmount(statuses) {
  if (!canEdit()) return;
  const wasFirst = amountFirstCheck;
  amountFirstCheck = false;
  if (askBusy || !document.getElementById("modal-backdrop").classList.contains("hidden")) return;
  const s = statuses.find((x) => x.chore_type === "feeding");
  const ev = feedingMissingAmount(s);
  if (!ev || amountDismissed.has(ev.id)) return;
  const stamps = [ev.timestamp, ...(ev.data.entries || []).map((e) => e.timestamp)].map((x) => new Date(x).getTime()).filter(Boolean);
  // right after a page (re)load ask straight away; while the page stays open,
  // give it AMOUNT_PROMPT_AFTER_MIN minutes before asking
  const immediate = wasFirst;
  if (!immediate && Date.now() - Math.max(...stamps) < AMOUNT_PROMPT_AFTER_MIN * 60000) return;
  askBusy = true;
  try {
    if (await promptFeedAmount(ev)) refreshCurrentView();
  } finally {
    askBusy = false;
  }
}

function localDay(d) {
  return `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
}

// Runs before a NEW feeding is recorded: missing amount on the previous one,
// probiotic overdue (>24h), evening bath not yet logged. "No"/dismiss is
// remembered for a few hours so it doesn't nag on every feed.
async function preFeedChecks() {
  let statuses;
  try {
    statuses = await api("/api/status");
  } catch (err) {
    return;
  }
  const by = (k) => statuses.find((x) => x.chore_type === k);
  const recentlyAsked = (k, hours) => askedRecently[k] && Date.now() - askedRecently[k] < hours * 3600000;

  askBusy = true;
  try {
    const prev = feedingMissingAmount(by("feeding"));
    if (prev && (await promptFeedAmount(prev))) refreshCurrentView();

    // no diaper logged lately: was it changed? (a feeding is a good moment to notice)
    const dia = by("diaper");
    if (dia && !recentlyAsked("diaper", 1)) {
      const mins = dia.last_event ? (Date.now() - new Date(dia.last_event.timestamp).getTime()) / 60000 : Infinity;
      if (mins > DIAPER_ASK_AFTER_MIN) {
        const since = dia.last_event ? fmtRelative(dia.last_event.timestamp) : t("never");
        const ans = await askModal(
          t("Diaper"),
          `${t("No diaper change logged lately")} (${since}). ${t("Was it changed?")}`,
          [
            { label: `💧 ${t("Wet")}`, value: "wet" },
            { label: `💩 ${t("Dirty")}`, value: "dirty" },
            { label: `💧💩 ${t("Both")}`, value: "both" },
            { label: t("Clean / dry"), value: "dry" },
            { label: t("No"), value: false },
          ]
        );
        if (ans) {
          const data = { wet: { pee: true, poop: false }, dirty: { pee: false, poop: true }, both: { pee: true, poop: true }, dry: { pee: false, poop: false } }[ans];
          await api("/api/events", {
            method: "POST",
            body: JSON.stringify({ chore_type: "diaper", data, person_id: currentPersonId() }),
          });
          toast(t("Diaper change logged"));
          refreshCurrentView();
        } else {
          askedRecently.diaper = Date.now();
        }
      }
    }

    const learned = (k) => usualStatuses && usualStatuses.find((x) => x.chore_type === k && x.usual_time);
    const pro = by("probiotic");
    if (pro && pro.last_event && !learned("probiotic") && !recentlyAsked("probiotic", 3)) {
      const hours = (Date.now() - new Date(pro.last_event.timestamp).getTime()) / 3600000;
      if (hours > 24) {
        const ans = await askModal(
          t("Probiotic"),
          t("It's been more than 24 hours since the last probiotic. Was it given?"),
          [
            { label: t("Yes, given now"), value: true, primary: true },
            { label: t("No"), value: false },
          ]
        );
        if (ans) {
          await api("/api/events", {
            method: "POST",
            body: JSON.stringify({ chore_type: "probiotic", data: {}, person_id: currentPersonId() }),
          });
          toast(t("Probiotic logged"));
          refreshCurrentView();
        } else {
          askedRecently.probiotic = Date.now();
        }
      }
    }

    const bath = by("bath");
    const now = new Date();
    if (bath && now.getHours() >= 20 && !learned("bath") && !recentlyAsked("bath", 3)) {
      const bathedToday = bath.last_event && localDay(new Date(bath.last_event.timestamp)) === localDay(now);
      if (!bathedToday) {
        const ans = await askModal(
          t("Bath"),
          t("No bath logged today. Did the baby have a bath?"),
          [
            { label: t("Yes, with soap"), value: "soap", primary: true },
            { label: t("Yes, without soap"), value: "plain" },
            { label: t("No"), value: false },
          ]
        );
        if (ans) {
          await api("/api/events", {
            method: "POST",
            body: JSON.stringify({ chore_type: "bath", data: { soap: ans === "soap" }, person_id: currentPersonId() }),
          });
          toast(t("Bath logged"));
          refreshCurrentView();
        } else {
          askedRecently.bath = Date.now();
        }
      }
    }
  } finally {
    askBusy = false;
  }
}

async function handleCardAction(choreTypeKey, action, targetEventId) {
  if (action === "quick-start") {
    await quickStart(choreTypeKey);
  } else if (action === "quick-end" && targetEventId) {
    await quickEnd(targetEventId);
  } else if ((action === "checkpoint" || action === "end") && targetEventId) {
    const event = await api(`/api/events/${targetEventId}`);
    openForm(choreTypeKey, action, event);
  } else if (action === "new" && targetEventId) {
    // targetEventId is only set here when there's a still-open session
    // (within the chore type's session window) - starting a genuinely new
    // one right on top of it is usually a mis-tap, so confirm first.
    const ct = choreType(choreTypeKey);
    if (confirm(sessionConflictMessage(t(ct ? ct.label : choreTypeKey)))) {
      const event = await api(`/api/events/${targetEventId}`);
      openForm(choreTypeKey, "checkpoint", event);
    } else {
      if (!(await confirmNewEvent(choreTypeKey))) return;
      if (choreTypeKey === "feeding") await preFeedChecks();
      openForm(choreTypeKey, "create");
    }
  } else {
    if (!(await confirmNewEvent(choreTypeKey))) return;
    if (choreTypeKey === "feeding" && action !== "start") await preFeedChecks();
    openForm(choreTypeKey, "create");
  }
}

function sessionConflictMessage(label) {
  if (state.lang === "uk") {
    return `Є нещодавній відкритий запис "${label}" - додати контрольну точку до нього замість нового запису?`;
  }
  return `There's already a recent "${label}" open - add a checkpoint to it instead of starting a new one?`;
}

async function editLastEntry(choreTypeKey, eventId) {
  const event = await api(`/api/events/${eventId}`);
  openForm(choreTypeKey, "edit", event);
}

async function logQuickAction(choreTypeKey, qa) {
  if (!(await confirmNewEvent(choreTypeKey))) return;
  try {
    const made = await api("/api/events", {
      method: "POST",
      body: JSON.stringify({ chore_type: choreTypeKey, data: qa.data, person_id: currentPersonId() }),
    });
    loggedToast(`${tSummary(qa.label)} ✓`, made);
    refreshCurrentView();
  } catch (err) {
    toast("Error: " + err.message);
  }
}

// Instant start/end for has_start_end types (sleep, ...) - no popup, since
// "right now" is almost always what's meant. The dashboard's "+" button is
// the escape hatch for a specific time via the regular modal instead.
async function quickStart(choreTypeKey) {
  if (!(await confirmNewEvent(choreTypeKey))) return;
  try {
    const made = await api("/api/events", {
      method: "POST",
      body: JSON.stringify({ chore_type: choreTypeKey, data: {}, person_id: currentPersonId() }),
    });
    loggedToast(`${t(choreType(choreTypeKey)?.label || choreTypeKey)} ✓`, made);
    refreshCurrentView();
  } catch (err) {
    toast("Error: " + err.message);
  }
}

async function quickEnd(eventId) {
  try {
    const event = await api(`/api/events/${eventId}`);
    await api(`/api/events/${eventId}`, {
      method: "PUT",
      body: JSON.stringify({ data: { ...event.data, ended_at: new Date().toISOString() } }),
    });
    loggedToast(`${t("End")} ${t(choreType(event.chore_type)?.label || event.chore_type)} ✓`, event, { ...event.data, ended_at: null });
    refreshCurrentView();
  } catch (err) {
    toast("Error: " + err.message);
  }
}

// Configurable quick action targeting an `entries` field: "Formula +10ml"
// (mode: increment) or "Formula 100ml" (mode: absolute) apply to the last
// entry matching match_field/match_value within the currently open session
// (if any), or start a new one-entry event otherwise - so repeated taps
// build up the same checkpoint instead of creating one each. Mode "log"
// (e.g. feeding's Breast/Formula/Pumped buttons) is simpler: always just
// appends a fresh checkpoint stamped with match_field=match_value, no
// amount - the same "log now, fill in the rest later" pattern as anywhere
// else in the app, just one tap instead of opening the modal.
async function runFieldQuickAction(choreTypeKey, qa, status) {
  try {
    const sessionEventId = status.active_session_event_id || status.open_event_id;
    if (!sessionEventId) {
      if (!(await confirmNewEvent(choreTypeKey))) return;
      if (choreTypeKey === "feeding") await preFeedChecks();
    }
    const event = sessionEventId ? await api(`/api/events/${sessionEventId}`) : null;
    const entries = event ? [...(event.data[qa.entries_field] || [])] : [];
    if (qa.mode === "log") {
      entries.push({ timestamp: new Date().toISOString(), [qa.match_field]: qa.match_value, ...qa.extra });
    } else {
      let idx = -1;
      for (let i = entries.length - 1; i >= 0; i--) {
        if (entries[i][qa.match_field] === qa.match_value) {
          idx = i;
          break;
        }
      }
      if (idx >= 0) {
        const cur = Number(entries[idx][qa.target_field]) || 0;
        entries[idx] = { ...entries[idx], [qa.target_field]: qa.mode === "increment" ? cur + qa.value : qa.value };
      } else {
        entries.push({ timestamp: new Date().toISOString(), [qa.match_field]: qa.match_value, [qa.target_field]: qa.value });
      }
    }
    // PUT replaces the whole `data` object, so merge onto the event's
    // existing data (e.g. a typed note) instead of dropping everything else.
    const data = { ...(event ? event.data : {}), [qa.entries_field]: entries };
    let made = event;
    if (event) {
      await api(`/api/events/${event.id}`, { method: "PUT", body: JSON.stringify({ data }) });
    } else {
      made = await api("/api/events", {
        method: "POST",
        body: JSON.stringify({ chore_type: choreTypeKey, data, person_id: currentPersonId() }),
      });
    }
    loggedToast(`${tSummary(qa.label)} ✓`, made, event?.data);
    refreshCurrentView();
    if (qa.mode === "log" && FOOD_METHODS.has(qa.match_value)) {
      if (await promptFood(made.id, qa)) refreshCurrentView();
      else if (qa.extra?.food) foodsLogged(made.id);
    }
  } catch (err) {
    toast("Error: " + err.message);
  }
}

// "Set alarm" - downloads a .ics calendar event with an alarm trigger at the
// due time. Real push notifications need HTTPS (not guaranteed on a home
// LAN deployment); a calendar reminder works everywhere, no server involved.
function downloadAlarmICS(title, dueIso) {
  const dt = new Date(dueIso);
  const pad = (n) => String(n).padStart(2, "0");
  const fmt = (d) =>
    `${d.getUTCFullYear()}${pad(d.getUTCMonth() + 1)}${pad(d.getUTCDate())}T${pad(d.getUTCHours())}${pad(d.getUTCMinutes())}${pad(d.getUTCSeconds())}Z`;
  const summary = `${title} due - MyChild`;
  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//MyChild//EN",
    "BEGIN:VEVENT",
    `UID:babymonitor-${Date.now()}@local`,
    `DTSTAMP:${fmt(new Date())}`,
    `DTSTART:${fmt(dt)}`,
    `DTEND:${fmt(new Date(dt.getTime() + 5 * 60000))}`,
    `SUMMARY:${summary}`,
    "BEGIN:VALARM",
    "TRIGGER:PT0M",
    "ACTION:DISPLAY",
    `DESCRIPTION:${summary}`,
    "END:VALARM",
    "END:VEVENT",
    "END:VCALENDAR",
  ];
  const blob = new Blob([lines.join("\r\n")], { type: "text/calendar" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "mychild-alarm.ics";
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
  toast("Alarm downloaded - open it to add to your calendar");
}

// ---------- dynamic form ----------

function buildFieldHtml(field, value) {
  const val = value !== undefined ? value : field.default;
  const id = `f_${field.name}`;
  if (field.type === "boolean") {
    return `<div class="field field-bool">
      <input type="checkbox" id="${id}" name="${esc(field.name)}" ${val ? "checked" : ""}>
      <label for="${id}">${esc(t(field.label))}</label>
    </div>`;
  }
  if (field.type === "select") {
    const opts = field.options
      .map((o) => `<option value="${esc(o.value)}" ${val === o.value ? "selected" : ""}>${esc(t(o.label))}</option>`)
      .join("");
    return `<div class="field">
      <label for="${id}">${esc(t(field.label))}</label>
      <select id="${id}" name="${esc(field.name)}" ${field.required ? "required" : ""}>${opts}</select>
    </div>`;
  }
  if (field.type === "textarea") {
    return `<div class="field">
      <label for="${id}">${esc(t(field.label))}</label>
      <textarea id="${id}" name="${esc(field.name)}">${esc(val)}</textarea>
    </div>`;
  }
  if (field.type === "number") {
    return `<div class="field">
      <label for="${id}">${esc(t(field.label))}${field.unit ? ` (${field.unit})` : ""}</label>
      <input type="number" step="any" inputmode="decimal" id="${id}" name="${esc(field.name)}" value="${val ?? ""}">
    </div>`;
  }
  if (field.type === "datetime") {
    return `<div class="field">
      <label for="${id}">${esc(t(field.label))}</label>
      <input type="datetime-local" id="${id}" name="${esc(field.name)}" value="${val ? toLocalInputValue(val) : ""}">
    </div>`;
  }
  if (field.type === "number_list") {
    const items = Array.isArray(val) ? val : [];
    return `<div class="field number-list" data-name="${esc(field.name)}">
      <label>${esc(t(field.label))}${field.unit ? ` (${field.unit})` : ""}</label>
      <div class="number-list-rows"></div>
      <button type="button" class="btn secondary add-row-btn">${t("+ Add value")}</button>
    </div>`;
  }
  if (field.type === "entries") {
    return `<div class="field entries-field" data-name="${esc(field.name)}">
      <label>${esc(t(field.label))}</label>
      ${field.help ? `<details class="field-help"><summary>ⓘ ${t("How this works")}</summary>${field.help}</details>` : ""}
      <div class="entries-rows"></div>
      <button type="button" class="btn secondary add-entry-btn">${t("+ Add checkpoint")}</button>
    </div>`;
  }
  // text (default)
  return `<div class="field">
    <label for="${id}">${esc(t(field.label))}</label>
    <input type="text" id="${id}" name="${esc(field.name)}" value="${esc(val)}">
  </div>`;
}

function attachNumberListHandlers(form, field, initialValues, onMutate) {
  const wrap = form.querySelector(`.number-list[data-name="${esc(field.name)}"]`);
  const rows = wrap.querySelector(".number-list-rows");
  function addRow(v) {
    const row = document.createElement("div");
    row.className = "number-list-row";
    row.innerHTML = `<input type="number" step="any" value="${v ?? ""}"><button type="button" class="icon-btn remove-row">${icon("close")}</button>`;
    row.querySelector(".remove-row").addEventListener("click", () => {
      row.remove();
      onMutate();
    });
    rows.appendChild(row);
  }
  (initialValues && initialValues.length ? initialValues : [null]).forEach(addRow);
  wrap.querySelector(".add-row-btn").addEventListener("click", () => {
    addRow(null);
    onMutate();
  });
}

function buildEntryRowHtml(entryFields, entry) {
  // Every input gets a visible label: a placeholder disappears once there's a
  // value, leaving a bare "124" nobody can tell is grams or millilitres. The
  // row is a two-column grid; the time and free-text fields take a full line
  // (a datetime-local input is too wide to squeeze into half a phone).
  const choice = entryFields.find((f) => f.type === "select");
  const method = choice && (entry ? entry[choice.name] : choice.default);
  // only what fits the chosen method, and whatever has been filled in
  const unfit = (f) => f.show_for && !f.show_for.includes(method) && (entry?.[f.name] ?? "") === "";
  const cell = (label, control, wide = false, f = {}) =>
    `<label class="entry-cell ${wide ? "wide" : ""} ${unfit(f) ? "hidden" : ""}" ${f.show_for ? `data-show-for="${esc(f.show_for.join(" "))}"` : ""}><span class="entry-cell-label">${label}</span>${control}</label>`;
  let html = cell(t("Time"), `<input type="datetime-local" class="entry-timestamp">`, true);
  entryFields.forEach((f) => {
    const val = entry ? entry[f.name] : f.default;
    const label = esc(`${t(f.label)}${f.unit ? ` (${f.unit})` : ""}`);
    if (f.type === "select") {
      html += cell(label, `<select class="entry-field" data-name="${f.name}">${optionsHtml(f.options, val)}</select>`, false, f);
    } else if (f.type === "number") {
      html += cell(label, `<input type="number" step="any" inputmode="decimal" class="entry-field" data-name="${f.name}" value="${val ?? ""}">`, false, f);
    } else {
      html += cell(label, `<input type="text" class="entry-field" data-name="${f.name}" value="${esc(val ?? "")}">`, true, f);
    }
  });
  return `<div class="entry-row">${html}<button type="button" class="icon-btn remove-entry" title="${t("Delete")}">${icon("close")}</button></div>`;
}

function attachEntriesHandlers(form, field, initialEntries, onMutate, at) {
  const wrap = form.querySelector(`.entries-field[data-name="${esc(field.name)}"]`);
  const rows = wrap.querySelector(".entries-rows");
  function addRow(entry) {
    const wrapper = document.createElement("div");
    const choice = field.entry_fields.find((f) => f.type === "select");
    const usual = choice && !entry && (rows.lastElementChild?.querySelector(`[data-name="${choice.name}"]`)?.value || usualMethod(form.dataset.kind, choice));
    wrapper.innerHTML = buildEntryRowHtml(usual ? field.entry_fields.map((f) => (f === choice ? { ...f, default: usual } : f)) : field.entry_fields, entry);
    const rowEl = wrapper.firstElementChild;
    if (entry?.plan) rowEl.dataset.plan = entry.plan; // the planned meal it is (see meals.js)
    rowEl.querySelector(".entry-timestamp").value = toLocalInputValue(entry ? entry.timestamp : at || new Date());
    rowEl.querySelector(`[data-name="${choice?.name}"]`)?.addEventListener("change", (e) =>
      rowEl.querySelectorAll("[data-show-for]").forEach((c) => c.classList.toggle("hidden", !c.dataset.showFor.split(" ").includes(e.target.value)))
    );
    rowEl.querySelector(".remove-entry").addEventListener("click", () => {
      rowEl.remove();
      onMutate();
    });
    rows.appendChild(rowEl);
    return rowEl;
  }
  (initialEntries && initialEntries.length ? initialEntries : [null]).forEach(addRow);
  wrap.querySelector(".add-entry-btn").addEventListener("click", () => {
    const prevRow = rows.lastElementChild;
    const newRow = addRow(null);
    // carry values forward from the previous row for any field with carry_from set
    if (prevRow) {
      field.entry_fields.forEach((f) => {
        if (!f.carry_from) return;
        const srcInput = prevRow.querySelector(`.entry-field[data-name="${f.carry_from}"]`);
        const destInput = newRow.querySelector(`.entry-field[data-name="${f.name}"]`);
        if (srcInput && destInput && srcInput.value !== "") destInput.value = srcInput.value;
      });
    }
    onMutate();
  });
}

function debounce(fn, wait) {
  let timer = null;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), wait);
  };
}

function setSaveStatus(text) {
  const el = document.getElementById("save-status");
  if (!el) return;
  const translated = t(text);
  el.textContent = translated;
  if (text) clearTimeout(el._fadeTimer);
  if (text === "Saved") {
    el._fadeTimer = setTimeout(() => {
      if (el.textContent === translated) el.textContent = "";
    }, 1500);
  }
}

// Reads the current form into {timestamp, data} matching the API's event
// shape. Pure/side-effect-free so it can be called on every field change.
function buildEventData(ct, form) {
  const data = {};
  ct.fields
    .filter((f) => !f.computed)
    .forEach((f) => {
      if (f.type === "boolean") {
        data[f.name] = form.querySelector(`[name="${f.name}"]`).checked;
      } else if (f.type === "number") {
        const raw = form.querySelector(`[name="${f.name}"]`).value;
        data[f.name] = raw === "" ? null : Number(raw);
      } else if (f.type === "datetime") {
        const raw = form.querySelector(`[name="${f.name}"]`).value;
        data[f.name] = raw === "" ? null : fromLocalInputValue(raw);
      } else if (f.type === "number_list") {
        const wrap = form.querySelector(`.number-list[data-name="${f.name}"]`);
        const vals = Array.from(wrap.querySelectorAll(".number-list-row input"))
          .map((i) => (i.value === "" ? null : Number(i.value)))
          .filter((v) => v !== null);
        data[f.name] = vals;
      } else if (f.type === "entries") {
        const wrap = form.querySelector(`.entries-field[data-name="${f.name}"]`);
        data[f.name] = Array.from(wrap.querySelectorAll(".entry-row")).map((row) => {
          const obj = { timestamp: fromLocalInputValue(row.querySelector(".entry-timestamp").value) };
          if (row.dataset.plan) obj.plan = row.dataset.plan;
          row.querySelectorAll(".entry-field").forEach((input) => {
            if (input.closest(".entry-cell.hidden")) return; // doesn't belong to the chosen method
            const fdef = f.entry_fields.find((x) => x.name === input.dataset.name);
            let val = input.value;
            if (fdef.type === "number") val = val === "" ? null : Number(val);
            else val = val || null;
            obj[input.dataset.name] = val;
          });
          return obj;
        });
      } else {
        data[f.name] = form.querySelector(`[name="${f.name}"]`).value || null;
      }
    });

  // Absent for entries-based types - their timestamp is derived server-side
  // from the first checkpoint (see ChoreType.event_timestamp).
  const timestampField = form.querySelector("#f_timestamp");
  const timestamp = timestampField ? fromLocalInputValue(timestampField.value) : undefined;
  const personField = form.querySelector("#f_person");
  const person_id = personField && personField.value !== "" ? Number(personField.value) : null;
  const childField = form.querySelector("#f_child");
  return { timestamp, data, person_id, ...(childField ? { child_id: Number(childField.value) } : {}) };
}

// autosaveChain serializes saves across the whole app (only one modal is
// ever open at a time) so two rapid field changes can't race each other.
let autosaveChain = Promise.resolve();

// #modal-form itself is never recreated (only its innerHTML is replaced on
// every openForm() call), so the change listener is bound once here and
// dispatches to whichever save function the currently-open modal registered
// - binding a fresh listener inside openForm() every time would stack up
// one extra listener per modal open, each still holding the *previous*
// modal's stale closure (wrong chore type, wrong form fields).
let currentDebouncedSave = null;
document.getElementById("modal-form").addEventListener("change", (e) => {
  if (e.target.closest(".form-actions")) return;
  if (currentDebouncedSave) currentDebouncedSave();
});

// `at`: the time a new entry starts with, instead of now.
function openForm(choreTypeKey, mode, event, at) {
  if (!canEdit()) return;
  if (event?.data?.from_event) return openWhereItComesFrom(event);
  const ct = choreType(choreTypeKey);
  state.currentEdit = { mode, choreType: choreTypeKey, eventId: event ? event.id : null };
  // local to this modal session - never read state.currentEdit for saves,
  // so a stale debounced save from a since-closed form can't be confused
  // about which event it belongs to if another modal opens in the meantime
  let currentEventId = event ? event.id : null;

  const titlePrefixes = { checkpoint: "Add to ", edit: "Edit ", end: "End " };
  document.getElementById("modal-title").textContent = t(titlePrefixes[mode] || "Log ") + t(ct.label);

  const form = document.getElementById("modal-form");
  const data = event ? { ...event.data } : {};
  const editableFields = ct.fields.filter((f) => !f.computed);

  if (mode === "end") {
    // prefill any not-yet-set datetime field (e.g. sleep's "ended_at") with now
    editableFields.forEach((f) => {
      if (f.type === "datetime" && !data[f.name]) data[f.name] = new Date().toISOString();
    });
  }

  // Entries-based types (feeding, pumping, ...) derive their own time from
  // the first checkpoint - showing a separate top-level "Time" here would
  // just be a second, independently-editable clock for the same moment.
  const hasEntries = editableFields.some((f) => f.type === "entries");
  let html = `<div class="field">
      <label for="f_person">${t("Person")}</label>
      <select id="f_person" name="person_id">
        <option value="">${t("Unassigned")}</option>
        ${state.people.map((p) => `<option value="${p.id}">${esc(p.name)}</option>`).join("")}
      </select>
    </div>`;
  if (event && ct.per_child && state.children.length > 1)
    html += `<div class="field"><label for="f_child">${t("Child")}</label><select id="f_child">${childOptions(event.child_id)}</select></div>`;
  html += hasEntries
    ? ""
    : `<div class="field">
      <label for="f_timestamp">${t("Time")}</label>
      <input type="datetime-local" id="f_timestamp" name="timestamp" required>
    </div>`;
  html += editableFields.map((f) => buildFieldHtml(f, event && ct.products ? data[f.name] ?? null : data[f.name])).join("");
  html += productsLinkHtml(ct);
  html += `<div class="form-actions">
      <button type="button" id="delete-btn" class="btn danger ${currentEventId ? "" : "hidden"}">${t("Delete")}</button>
      <span id="save-status" class="save-status"></span>
      <button type="button" id="save-btn" class="btn">${t("Save")}</button>
      <button type="button" id="close-modal-btn" class="btn secondary">${t("Close")}</button>
    </div>`;
  form.innerHTML = html;
  form.dataset.kind = ct.key;
  form.onsubmit = (e) => e.preventDefault(); // no submit button anymore, but Enter shouldn't reload the page

  amountUnit(form);

  const timestampInput = form.querySelector("#f_timestamp");
  if (timestampInput) timestampInput.value = toLocalInputValue(event ? event.timestamp : at || new Date());

  const personInput = form.querySelector("#f_person");
  const defaultPersonId = event ? event.person_id : currentPersonId(); // editing must not claim an unassigned entry
  if (personInput && defaultPersonId != null) personInput.value = String(defaultPersonId);

  const delBtn = document.getElementById("delete-btn");

  // Every field change (blur-after-edit for text/number/date, immediate for
  // checkboxes/selects) already saves on its own - create on the first
  // change, then update in place. The Save button just forces an immediate
  // flush (e.g. of a field that hasn't blurred yet) for reassurance; Close
  // just dismisses the modal since nothing is ever left unsaved.
  //
  // The form is read (buildEventData) synchronously, right when the change
  // happens - not inside the deferred flush below. #modal-form is reused
  // (only its innerHTML is swapped) across modal opens, so by the time a
  // debounced flush actually runs, the user may already have closed this
  // modal and opened a different one; reading the form lazily at flush time
  // would then read the *other* modal's fields under this one's chore type.
  // Resolves to true/false (never rejects) so callers - e.g. the Save
  // button, which should only close the modal once the save actually
  // succeeded - can tell a failed save apart from a completed one.
  const flushSave = (payload) => {
    autosaveChain = autosaveChain.then(async () => {
      setSaveStatus("Saving…");
      try {
        if (currentEventId) {
          await api(`/api/events/${currentEventId}`, { method: "PUT", body: JSON.stringify(payload) });
        } else {
          const created = await api("/api/events", {
            method: "POST",
            body: JSON.stringify({ chore_type: ct.key, ...payload }),
          });
          currentEventId = created.id;
          if (delBtn) delBtn.classList.remove("hidden");
        }
        setSaveStatus("Saved");
        refreshCurrentView();
        return true;
      } catch (err) {
        setSaveStatus("");
        toast("Error: " + err.message);
        return false;
      }
    });
    return autosaveChain;
  };
  const debouncedFlush = debounce(flushSave, 250);
  const saveNow = () => flushSave(buildEventData(ct, form));
  const debouncedSave = () => debouncedFlush(buildEventData(ct, form));

  editableFields
    .filter((f) => f.type === "number_list")
    .forEach((f) => attachNumberListHandlers(form, f, data[f.name], debouncedSave));

  editableFields
    .filter((f) => f.type === "entries")
    .forEach((f) => {
      let initial = data[f.name] || [];
      if (mode === "checkpoint") initial = [...initial, null]; // pre-append a blank checkpoint to fill in
      attachEntriesHandlers(form, f, initial, debouncedSave, at);
    });

  currentDebouncedSave = debouncedSave;

  document.getElementById("close-modal-btn").addEventListener("click", closeModal);
  document.getElementById("save-btn").addEventListener("click", async () => {
    const ok = await saveNow();
    const saved = currentEventId;
    if (ok) closeModal();
    if (ok && ct.key === "feeding") foodsLogged(saved);
  });
  if (delBtn) delBtn.addEventListener("click", () => deleteEvent(currentEventId));

  document.getElementById("modal-backdrop").classList.remove("hidden");
}

function closeModal() {
  document.getElementById("modal-backdrop").classList.add("hidden");
  state.currentEdit = null;
  currentDebouncedSave = null;
}

// No question first: it can be taken back.
async function deleteEvent(id, ev) {
  try {
    ev ||= await api(`/api/events/${id}`);
    if (ev.data.from_event) return openWhereItComesFrom(ev);
    await api(`/api/events/${id}`, { method: "DELETE" });
  } catch (err) {
    return toast("Error: " + err.message);
  }
  closeModal();
  refreshCurrentView();
  actionToast(t("Deleted"), t("Undo"), () => restoreEvent(ev));
}

async function restoreEvent(ev) {
  const waiting = typeof ev.id === "string"; // never reached the server (see offline.js)
  try {
    if (waiting) await api(`/api/events/${ev.id}/restore`, { method: "POST" });
    else
      await api("/api/events", {
        method: "POST",
        body: JSON.stringify({ chore_type: ev.chore_type, timestamp: ev.timestamp, data: ev.data, notes: ev.notes, person_id: ev.person_id, child_id: ev.child_id }),
      });
  } catch (err) {
    return toast("Error: " + err.message);
  }
  refreshCurrentView();
}

// After a one-tap entry: a mis-tap is taken back just as quickly.
function loggedToast(text, event, before) {
  actionToast(tSummary(text), t("Undo"), async () => {
    try {
      if (before) await api(`/api/events/${event.id}`, { method: "PUT", body: JSON.stringify({ data: before }) });
      else await api(`/api/events/${event.id}`, { method: "DELETE" });
    } catch (err) {
      return toast("Error: " + err.message);
    }
    refreshCurrentView();
  });
}

function refreshCurrentView() {
  // chore types carry the usage-ranked quick-action amounts (e.g. water)
  loadChoreTypes().then(loadDashboard).catch(() => {});
  refreshDaySheet();
  if (state.tab !== "settings" && state.tab !== "competition") loadTab(state.tab);
}

// ---------- history ----------
// The newest entries first; older ones follow while scrolling, each request
// continuing after the last entry shown, so it stays quick however long the
// diary is.

const HISTORY_PAGE = 80;
const hist = { events: [], more: false, busy: false, request: 0, type: "", person: "", q: "", date: "" };
const histEl = (id) => document.getElementById(`history-${id}`);

function historyPath(limit, after) {
  const p = new URLSearchParams({ limit });
  if (hist.type) p.set("chore_type", hist.type);
  if (hist.person) p.set("person_id", hist.person);
  if (hist.q) p.set("q", hist.q);
  if (hist.date) p.set("until", new Date(`${hist.date}T23:59:59.999`).toISOString());
  if (after) p.set("before_id", after);
  return `/api/events?${p}`;
}

// The first page, or after a change as much as was on screen.
async function loadHistory() {
  fillHistoryFilters();
  const request = ++hist.request;
  const limit = Math.min(1000, Math.max(HISTORY_PAGE, hist.events.length));
  const filtered = hist.type || hist.person || hist.q || hist.date;
  let events;
  try {
    events = await api(historyPath(limit), { keep: !filtered && limit === HISTORY_PAGE });
  } catch (err) {
    if (request === hist.request) toast("Error: " + err.message);
    return;
  }
  if (request !== hist.request) return; // the filter was changed meanwhile
  hist.busy = false;
  hist.more = events.length === limit;
  hist.events = events;
  renderHistory();
}

async function loadOlderHistory() {
  if (hist.busy || !hist.more) return;
  hist.busy = true;
  const request = hist.request;
  try {
    const older = await api(historyPath(HISTORY_PAGE, hist.events[hist.events.length - 1].id), { keep: false });
    if (request !== hist.request) return;
    hist.more = older.length === HISTORY_PAGE;
    hist.events.push(...older);
    renderHistory(hist.events.length - older.length);
  } catch (err) {
    if (request !== hist.request) return;
    hist.more = false; // not over and over; the button tries again
    histEl("list").querySelector(".history-more").innerHTML = `<button type="button" class="btn secondary" data-older>${t("Show older")}</button>`;
  } finally {
    if (request === hist.request) hist.busy = false;
  }
}

function fillHistoryFilters() {
  const types = trackedTypes().map((ct) => `<option value="${esc(ct.key)}">${esc(ct.icon)} ${esc(t(ct.label))}</option>`).join("");
  const people = state.people.map((p) => `<option value="${p.id}">${esc(p.name)}</option>`).join("");
  if (setHtml(histEl("filter"), `<option value="">${t("All types")}</option>${types}`)) histEl("filter").value = hist.type;
  if (setHtml(histEl("person"), `<option value="">${t("Everyone")}</option>${people}<option value="0">${t("Unassigned")}</option>`)) histEl("person").value = hist.person;
  histEl("clear").classList.toggle("hidden", !(hist.type || hist.person || hist.q || hist.date));
}

const historyDayKey = (iso) => new Date(iso).toDateString();

function historyRowHtml(ev) {
  const ct = choreType(ev.chore_type);
  const notes = [ev.notes, ev.data.notes].filter(Boolean).join(" · ");
  const marked = (text) => {
    const at = hist.q ? text.toLowerCase().indexOf(hist.q.toLowerCase()) : -1;
    return at < 0 ? esc(text) : `${esc(text.slice(0, at))}<mark>${esc(text.slice(at, at + hist.q.length))}</mark>${esc(text.slice(at + hist.q.length))}`;
  };
  const small = [ev.person_name && esc(ev.person_name), notes && marked(notes)].filter(Boolean).join(" · ");
  return `<div class="history-item" data-event="${ev.id}"><button type="button" class="history-main"><time>${fmtClockTime(ev.timestamp)}</time>${badgeHtml(ev.chore_type, ct?.icon || "•")}
    <span class="history-text">${esc(plainSummary(ev, ct?.icon))}${small ? `<small>${small}</small>` : ""}</span></button>
    ${ev.data.from_event ? "" : `<button type="button" class="icon-btn del-btn" title="${t("Delete")}" aria-label="${t("Delete")}">${icon("trash")}</button>`}</div>`;
}

function historyDayHtml(events) {
  const d = new Date(events[0].timestamp);
  const nice = d.toLocaleDateString(locale(), { weekday: "long", month: "long", day: "numeric", year: d.getFullYear() === new Date().getFullYear() ? undefined : "numeric" });
  const key = d.toDateString();
  const near = key === new Date().toDateString() ? "Today" : key === new Date(Date.now() - 86400000).toDateString() ? "Yesterday" : "";
  const counts = new Map();
  for (const ev of events) counts.set(ev.chore_type, (counts.get(ev.chore_type) || 0) + 1);
  return `<section class="history-day" data-day="${key}"><h3>${near ? `${t(near)} · ` : ""}${esc(nice)}<small>${[...counts].map(([k, n]) => `${esc(choreType(k)?.icon || "•")} ${n}`).join("&ensp;")}</small></h3>
    <div class="history-rows">${events.map(historyRowHtml).join("")}</div></section>`;
}

// Draws from entry `from` on: everything, or only what has just arrived.
function renderHistory(from = 0) {
  const list = histEl("list");
  // the last day on screen may go on in what arrived
  if (from) while (from > 0 && historyDayKey(hist.events[from - 1].timestamp) === historyDayKey(hist.events[from]?.timestamp)) from -= 1;
  const days = [];
  for (const ev of hist.events.slice(from)) {
    const key = historyDayKey(ev.timestamp);
    if (days.at(-1)?.key === key) days.at(-1).events.push(ev);
    else days.push({ key, events: [ev] });
  }
  const html = days.map((d) => historyDayHtml(d.events)).join("");
  const more = hist.more ? `<div class="history-more">${t("Loading…")}</div>` : "";
  if (!from) {
    list.innerHTML = (html || `<div class="empty"><p>${t(hist.type || hist.person || hist.q || hist.date ? "Nothing matches." : "No events yet.")}</p></div>`) + more;
  } else {
    list.querySelector(".history-more")?.remove();
    if (days[0]) [...list.children].filter((x) => x.dataset.day === days[0].key).forEach((x) => x.remove());
    list.insertAdjacentHTML("beforeend", html + more);
  }
  const end = list.querySelector(".history-more");
  historyWatch.disconnect();
  if (end) historyWatch.observe(end);
}

const historyWatch = new IntersectionObserver((seen) => seen.some((x) => x.isIntersecting) && loadOlderHistory(), { rootMargin: "1200px" });

function filterHistory(change) {
  Object.assign(hist, change, { events: [] });
  loadHistory();
}

histEl("filter").addEventListener("change", (e) => filterHistory({ type: e.target.value }));
histEl("person").addEventListener("change", (e) => filterHistory({ person: e.target.value }));
histEl("date").addEventListener("change", (e) => filterHistory({ date: e.target.value }));
histEl("search").addEventListener("input", debounce((e) => filterHistory({ q: histEl("search").value.trim() }), 250));
histEl("clear").addEventListener("click", () => {
  for (const id of ["filter", "person", "date", "search"]) histEl(id).value = "";
  filterHistory({ type: "", person: "", date: "", q: "" });
});
histEl("list").addEventListener("click", (e) => {
  if (e.target.closest("[data-older]")) {
    hist.more = true;
    return loadOlderHistory();
  }
  const id = e.target.closest("[data-event]")?.dataset.event;
  const ev = id && hist.events.find((x) => String(x.id) === id);
  if (!ev) return;
  if (e.target.closest(".del-btn")) deleteEvent(ev.id, ev);
  else if (choreType(ev.chore_type)) openForm(ev.chore_type, "edit", ev);
});

// ---------- stats: charts ----------
//
// One date-scaled line-chart engine for every metric. Charts are rendered at
// a fixed *native* pixel width - never squeezed to fit - so text stays legible
// however many days are plotted; a long period scrolls horizontally inside
// .chart-scroll, while the y-axis lives in its own SVG beside it so the
// scale stays visible while scrolling.
//
// Each point may carry the healthy range for that date (refMin/refMax/refMid),
// including days in the future, and a `forecast` series is drawn dashed.

const DAY_MS = 86400000;

function isoToMs(s) {
  return Date.parse(s + "T00:00:00Z");
}

function fmtShortDate(s) {
  return new Date(isoToMs(s)).toLocaleDateString(state.lang === "uk" ? "uk-UA" : undefined, {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
}

function round1(v) {
  return Math.round(v * 10) / 10;
}

// "ok" | "low" | "high" | null (no range to judge against)
function rangeStatus(v, min, max) {
  if (v == null || min == null || max == null) return null;
  if (v < min) return "low";
  if (v > max) return "high";
  return "ok";
}

function statusText(status) {
  return status === "ok" ? t("In range") : status === "low" ? t("Below range") : status === "high" ? t("Above range") : "";
}

// How one metric is labeled/formatted. `name` is a numeric field name, or
// "count" for events per day. Durations (minutes) chart in hours.
function metricMeta(ct, name) {
  if (name === "count") {
    const label = ct && ct.key === "feeding" ? t("Feeds per day") : t("Events per day");
    return {
      name, label, unit: "", scale: 1, zeroBased: true, last: false,
      fmt: (v) => `${round1(v)}`,
      axisFmt: (v) => `${round1(v)}`,
      range: (a, b) => `${round1(a)}–${round1(b)}`,
    };
  }
  const f = ct && ct.fields.find((x) => x.name === name);
  const label = esc(f ? t(f.label) : name.replace(/_/g, " ")); // goes into HTML everywhere
  const last = !!(f && f.stat_agg === "last");
  if (f && f.display === "duration") {
    return {
      name, label, unit: "h", scale: 60, zeroBased: true, last,
      fmt: (v) => fmtDurationMinutes(v),
      axisFmt: (v) => `${round1(v)}h`,
      range: (a, b) => `${fmtDurationMinutes(a)}–${fmtDurationMinutes(b)}`,
    };
  }
  const unit = esc((f && f.unit) || "");
  // whole numbers for ml/g - a decimal on "748.4ml" is false precision
  const n = unit === "ml" || unit === "g" ? Math.round : round1;
  return {
    name, label, unit, scale: 1, zeroBased: !last, last,
    fmt: (v) => `${n(v)}${unit}`,
    axisFmt: (v) => `${n(v)}`,
    range: (a, b) => `${n(a)}–${n(b)}${unit}`,
  };
}

// `hours` = the axis is in hours, where 1/2/3/4/6/12 read better than 2.5/5
function niceTicks(lo, hi, target = 4, hours = false) {
  const span = hi - lo || 1;
  const raw = span / target;
  let step;
  if (hours && raw >= 1) {
    step = [1, 2, 3, 4, 6, 12, 24].find((s) => s >= raw) || 24;
  } else {
    const mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const norm = raw / mag;
    step = (norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 2.5 ? 2.5 : norm <= 5 ? 5 : 10) * mag;
  }
  const ticks = [];
  for (let k = Math.ceil(lo / step); k * step <= hi + 1e-9; k++) ticks.push(+(k * step).toFixed(6));
  return ticks;
}

// cfg: {title, meta, points:[{date,value,refMin,refMax,refMid,partial,future,age_days}],
//       forecast:[{date,value}], today, refSource:{source_label,source_url}|null, forecastOn}
// Returns a .chart-block element (or null if there is nothing to draw).
function buildChart(cfg) {
  const { meta, points, today } = cfg;
  const forecast = cfg.forecast || [];
  if (!points.length) return null;

  const vals = [];
  points.forEach((p) => {
    [p.value, p.refMin, p.refMax].forEach((v) => v != null && vals.push(v));
  });
  forecast.forEach((p) => vals.push(p.value));
  if (!vals.length) return null;

  const h = 220, padTop = 22, padBottom = 30, padLeft = 8, padRight = 18, axisW = 46;
  const plotH = h - padTop - padBottom;
  const sc = (v) => v / meta.scale;

  const allMs = points.map((p) => isoToMs(p.date)).concat(forecast.map((p) => isoToMs(p.date)));
  const minMs = Math.min(...allMs);
  const maxMs = Math.max(...allMs);
  const spanDays = Math.max(1, Math.round((maxMs - minMs) / DAY_MS));
  const nDays = spanDays + 1;
  const pxPerDay = nDays <= 14 ? 34 : nDays <= 45 ? 18 : nDays <= 100 ? 11 : nDays <= 200 ? 7 : 4;
  const plotW = Math.max(300, spanDays * pxPerDay);
  const w = plotW + padLeft + padRight;
  const xFor = (ds) => padLeft + ((isoToMs(ds) - minMs) / DAY_MS / spanDays) * plotW;

  let lo = Math.min(...vals.map(sc));
  let hi = Math.max(...vals.map(sc));
  if (meta.zeroBased) lo = 0;
  const pad = (hi - lo) * 0.08 || 1;
  if (!meta.zeroBased) lo -= pad;
  hi += pad;
  const yS = (sv) => padTop + plotH - ((sv - lo) / (hi - lo)) * plotH;
  const yFor = (v) => yS(sc(v));
  const ticks = niceTicks(lo, hi, 4, meta.scale === 60);

  const P = (x, y) => `${x.toFixed(1)},${y.toFixed(1)}`;
  const linePath = (list, val) => list.map((p, i) => `${i ? "L" : "M"}${P(xFor(p.date), yFor(val(p)))}`).join(" ");

  // --- healthy band: contiguous runs of days that have a range ---
  const runs = [];
  let cur = [];
  points.forEach((p) => {
    if (p.refMin != null && p.refMax != null) cur.push(p);
    else if (cur.length) {
      runs.push(cur);
      cur = [];
    }
  });
  if (cur.length) runs.push(cur);
  let band = "";
  runs.forEach((run) => {
    if (run.length === 1) {
      const x = xFor(run[0].date);
      const y1 = yFor(run[0].refMax);
      band += `<rect x="${(x - 6).toFixed(1)}" y="${y1.toFixed(1)}" width="12" height="${(yFor(run[0].refMin) - y1).toFixed(1)}" fill="var(--ok)" opacity="0.2"></rect>`;
      return;
    }
    const top = linePath(run, (p) => p.refMax);
    const bottomPts = [...run].reverse();
    const bottom = linePath(bottomPts, (p) => p.refMin);
    band += `<path d="${top} L${bottom.slice(1)} Z" fill="var(--ok)" opacity="0.16"></path>`;
    band += `<path d="${top}" fill="none" stroke="var(--ok)" stroke-width="1" opacity="0.6"></path>`;
    band += `<path d="${bottom}" fill="none" stroke="var(--ok)" stroke-width="1" opacity="0.6"></path>`;
    const mids = run.filter((p) => p.refMid != null);
    if (mids.length > 1) {
      band += `<path d="${linePath(mids, (p) => p.refMid)}" fill="none" stroke="var(--ok)" stroke-width="1" stroke-dasharray="2 4" opacity="0.7"></path>`;
    }
  });

  // --- grid ---
  let grid = "";
  ticks.forEach((tv) => {
    grid += `<line x1="0" x2="${w}" y1="${yS(tv).toFixed(1)}" y2="${yS(tv).toFixed(1)}" stroke="currentColor" opacity="0.09"></line>`;
  });

  // --- future region + today marker ---
  const hasFuture = points.some((p) => p.future);
  const todayMs = today ? isoToMs(today) : null;
  const todayInRange = todayMs != null && todayMs >= minMs && todayMs <= maxMs;
  let marker = "";
  if (todayInRange) {
    const tx = xFor(today);
    if (hasFuture) {
      marker += `<rect x="${tx.toFixed(1)}" y="${padTop}" width="${(w - tx).toFixed(1)}" height="${plotH}" fill="currentColor" opacity="0.05"></rect>`;
      marker += `<text x="${(tx + 5).toFixed(1)}" y="${padTop - 8}" font-size="11" fill="currentColor" opacity="0.7">${t("Forecast")} →</text>`;
    }
    marker += `<line x1="${tx.toFixed(1)}" x2="${tx.toFixed(1)}" y1="${padTop}" y2="${h - padBottom}" stroke="currentColor" stroke-width="1" stroke-dasharray="2 3" opacity="0.4"></line>`;
    marker += `<text x="${(tx - 4).toFixed(1)}" y="${padTop - 8}" font-size="11" text-anchor="end" fill="currentColor" opacity="0.7">${t("today")}</text>`;
  }

  // --- actual values ---
  const actual = points.filter((p) => p.value != null && !p.partial && !p.future);
  const partial = points.filter((p) => p.value != null && p.partial);
  let actualSvg = "";
  if (actual.length) {
    actualSvg += `<path d="${linePath(actual, (p) => p.value)}" fill="none" stroke="var(--primary)" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"></path>`;
  }
  if (partial.length && actual.length) {
    actualSvg += `<path d="${linePath([actual[actual.length - 1], partial[0]], (p) => p.value)}" fill="none" stroke="var(--primary)" stroke-width="1.5" stroke-dasharray="3 3" opacity="0.7"></path>`;
  }
  let outliers = 0;
  const showDots = actual.length <= 60;
  // label every point only when there is room for the text; otherwise just
  // the ends (the readout below shows any day's exact value on hover/tap)
  const labelLen = actual.length ? meta.fmt(actual[0].value).length : 0;
  const labelAll = actual.length <= 8 || (labelLen <= 3 && pxPerDay >= 18 && actual.length <= 20);
  actual.forEach((p, i) => {
    const isEnd = i === 0 || i === actual.length - 1;
    const st = rangeStatus(p.value, p.refMin, p.refMax);
    const out = st === "low" || st === "high";
    if (out) outliers++;
    const x = xFor(p.date);
    const y = yFor(p.value);
    if (showDots || isEnd || out) {
      actualSvg += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="3.4" fill="${out ? "var(--warn)" : "var(--primary)"}" stroke="var(--surface)" stroke-width="1"></circle>`;
    }
    if (labelAll || isEnd) {
      const anchor = i === 0 && actual.length > 1 ? "start" : i === actual.length - 1 && actual.length > 1 ? "end" : "middle";
      actualSvg += `<text x="${x.toFixed(1)}" y="${(y - 9).toFixed(1)}" font-size="11" text-anchor="${anchor}" fill="currentColor" font-weight="${i === actual.length - 1 ? 600 : 400}">${meta.fmt(p.value)}</text>`;
    }
  });
  partial.forEach((p) => {
    actualSvg += `<circle cx="${xFor(p.date).toFixed(1)}" cy="${yFor(p.value).toFixed(1)}" r="3.6" fill="var(--surface)" stroke="var(--primary)" stroke-width="1.8"></circle>`;
  });

  // --- forecast ---
  let forecastSvg = "";
  if (forecast.length) {
    forecastSvg += `<path d="${linePath(forecast, (p) => p.value)}" fill="none" stroke="var(--primary)" stroke-width="2" stroke-dasharray="6 5" opacity="0.75" stroke-linecap="round"></path>`;
    const end = forecast[forecast.length - 1];
    const ex = xFor(end.date);
    const ey = yFor(end.value);
    forecastSvg += `<circle cx="${ex.toFixed(1)}" cy="${ey.toFixed(1)}" r="3.4" fill="var(--surface)" stroke="var(--primary)" stroke-width="1.6"></circle>`;
    forecastSvg += `<text x="${ex.toFixed(1)}" y="${(ey - 9).toFixed(1)}" font-size="11" text-anchor="end" fill="currentColor" opacity="0.85">${meta.fmt(end.value)}</text>`;
  }

  // --- x-axis labels ---
  const tickN = Math.max(2, Math.min(14, Math.floor(plotW / 78)));
  let xLabels = "";
  for (let i = 0; i <= tickN; i++) {
    const ds = new Date(minMs + Math.round((spanDays * i) / tickN) * DAY_MS).toISOString().slice(0, 10);
    const anchor = i === 0 ? "start" : i === tickN ? "end" : "middle";
    xLabels += `<text x="${xFor(ds).toFixed(1)}" y="${h - 9}" font-size="11" text-anchor="${anchor}" fill="currentColor" opacity="0.65">${fmtShortDate(ds)}</text>`;
  }

  // --- hit targets (hover on desktop, tap on phones) ---
  const half = Math.max(7, plotW / spanDays / 2);
  const hits = points
    .map((p, i) => `<rect class="hit" data-i="${i}" x="${(xFor(p.date) - half).toFixed(1)}" y="${padTop}" width="${(half * 2).toFixed(1)}" height="${plotH}" fill="transparent"></rect>`)
    .join("");

  const axisSvg = `<svg class="chart-axis" width="${axisW}" height="${h}" viewBox="0 0 ${axisW} ${h}">${ticks
    .map((tv) => `<text x="${axisW - 6}" y="${(yS(tv) + 3.5).toFixed(1)}" text-anchor="end" font-size="11" fill="currentColor" opacity="0.65">${meta.axisFmt(tv)}</text>`)
    .join("")}</svg>`;
  const plotSvg = `<svg class="chart-plot" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">${grid}${marker}${band}${forecastSvg}${actualSvg}${xLabels}<line class="cursor" y1="${padTop}" y2="${h - padBottom}" stroke="currentColor" stroke-width="1" opacity="0.5" style="display:none"></line>${hits}</svg>`;

  const legendBits = [`<span><i class="dot" style="background:var(--primary)"></i>${t("Actual")}</span>`];
  if (runs.length) legendBits.push(`<span><i class="dot band"></i>${t("Healthy range")}</span>`);
  if (forecast.length) legendBits.push(`<span><i class="dash"></i>${t("Forecast")}</span>`);
  if (partial.length) legendBits.push(`<span><i class="dot hollow"></i>${t("Today (so far)")}</span>`);
  if (outliers) legendBits.push(`<span><i class="dot" style="background:var(--warn)"></i>${t("Outside range")}</span>`);

  const src = cfg.refSource;
  const footer = src
    ? `<div class="chart-ref-note">${t("Healthy range")}: <a href="${src.source_url}" target="_blank" rel="noopener">${src.source_label}</a>. ${t("General guidance only, not medical advice.")}</div>`
    : "";

  const el = document.createElement("div");
  el.className = "chart-block";
  el.innerHTML = `
    <h3>${cfg.title || meta.label}${meta.unit ? ` <span class="chart-unit">${meta.unit}</span>` : ""}</h3>
    <div class="chart-wrap">${axisSvg}<div class="chart-scroll">${plotSvg}</div></div>
    <div class="chart-readout"></div>
    <div class="chart-legend">${legendBits.join("")}</div>
    ${footer}`;

  // --- interaction: a readout for the hovered/tapped day ---
  const readout = el.querySelector(".chart-readout");
  const cursor = el.querySelector(".cursor");
  const fcByDate = Object.fromEntries(forecast.map((p) => [p.date, p.value]));
  const show = (i) => {
    const p = points[i];
    const bits = [`<strong>${fmtShortDate(p.date)}</strong>`];
    if (p.age_days != null) bits.push(fmtAge(p.age_days));
    if (p.value != null) {
      const st = p.partial ? null : rangeStatus(p.value, p.refMin, p.refMax);
      bits.push(`<span class="ro-val ${st || ""}">${meta.fmt(p.value)}${p.partial ? ` (${t("so far")})` : ""}</span>`);
    } else if (fcByDate[p.date] != null) {
      const st = rangeStatus(fcByDate[p.date], p.refMin, p.refMax);
      bits.push(`${t("Forecast")}: <span class="ro-val ${st || ""}">${meta.fmt(fcByDate[p.date])}</span>`);
    } else if (!p.future) {
      bits.push(`<span class="muted">${t("no data")}</span>`);
    }
    if (p.refMin != null) bits.push(`${t("Healthy")}: ${meta.range(p.refMin, p.refMax)}`);
    readout.innerHTML = bits.join(" · ");
    const x = xFor(p.date);
    cursor.setAttribute("x1", x.toFixed(1));
    cursor.setAttribute("x2", x.toFixed(1));
    cursor.style.display = "";
  };
  el.querySelectorAll(".hit").forEach((r) => {
    r.addEventListener("mouseenter", () => show(Number(r.dataset.i)));
    r.addEventListener("click", () => show(Number(r.dataset.i)));
  });
  let initial = -1;
  points.forEach((p, i) => {
    if (p.value != null) initial = i;
  });
  if (initial >= 0) show(initial);
  else readout.innerHTML = `<span class="muted">${t("Tap a day for details")}</span>`;

  // start scrolled to the interesting part: recent data, or today with the
  // forecast stretching off to the right
  const scroller = el.querySelector(".chart-scroll");
  requestAnimationFrame(() => {
    if (hasFuture && todayInRange) scroller.scrollLeft = Math.max(0, xFor(today) - scroller.clientWidth * 0.5);
    else scroller.scrollLeft = scroller.scrollWidth;
  });
  return el;
}

// ---------- stats: at-a-glance overview ----------

// points: [{value, refMin, refMax}] in day order (evenly spaced)
function svgSparkline(points, color, zeroBased = true) {
  const actual = points.map((p) => p.value).filter((v) => v != null);
  if (!actual.length) return `<div class="sparkline-empty">${t("No data yet")}</div>`;
  const all = points.flatMap((p) => [p.value, p.refMin, p.refMax]).filter((v) => v != null);
  const w = 160;
  const h = 40;
  let min = Math.min(...all);
  const max = Math.max(...all, 1);
  if (zeroBased) min = Math.min(min, 0);
  const range = max - min || 1;
  const step = w / Math.max(1, points.length - 1);
  const yFor = (v) => h - ((v - min) / range) * (h - 6) - 3;

  const bandPts = points.map((p, i) => ({ x: i * step, lo: p.refMin, hi: p.refMax })).filter((b) => b.lo != null && b.hi != null);
  let band = "";
  if (bandPts.length > 1) {
    const top = bandPts.map((b, i) => `${i ? "L" : "M"}${b.x.toFixed(1)},${yFor(b.hi).toFixed(1)}`).join(" ");
    const bottom = [...bandPts].reverse().map((b) => `L${b.x.toFixed(1)},${yFor(b.lo).toFixed(1)}`).join(" ");
    band = `<path d="${top} ${bottom} Z" fill="var(--ok)" opacity="0.18"></path>`;
  }
  const coords = points.map((p, i) => ({ x: i * step, y: p.value == null ? null : yFor(p.value) })).filter((c) => c.y != null);
  const path = coords.map((c, i) => `${i ? "L" : "M"}${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(" ");
  const last = coords[coords.length - 1];
  return `<svg viewBox="0 0 ${w} ${h}" width="100%" height="${h}" preserveAspectRatio="none">
      ${band}
      <path d="${path}" fill="none" stroke="${color}" stroke-width="2" vector-effect="non-scaling-stroke" stroke-linejoin="round"></path>
      <circle cx="${last.x}" cy="${last.y}" r="2.5" fill="${color}"></circle>
    </svg>`;
}

// ---------- competition ----------
//
// Everyone who logs things is a competitor. A "board" is one ranking - entries
// logged for a chore type, or the total of one of its numeric fields (ml fed,
// wet diapers, ...). The server sends every board's scores for today / 7 days
// / 30 days / all time in one go; ranking, points and the leader tables are
// worked out here, so switching period or hiding a category is instant.

const COMP_PERIODS = [
  { v: "today", en: "Today", uk: "Сьогодні" },
  { v: "7", en: "7 days", uk: "7 днів" },
  { v: "30", en: "30 days", uk: "30 днів" },
  { v: "all", en: "All time", uk: "Весь час" },
];
// the "who leads what" table: the periods the leaders are compared across
const COMP_LEADER_PERIODS = ["today", "7", "30"];
const COMP_POINTS = [3, 2, 1]; // for 1st, 2nd, 3rd
const MEDALS = ["🥇", "🥈", "🥉"];
const PERSON_COLORS = ["#4f5f9e", "#b8863b", "#3c7a5c", "#a5463f", "#3f86b0", "#8c3f60", "#6f8340", "#b0653a"];
const UNASSIGNED_COLOR = "#9aa0aa";

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

function compPeriodLabel(v) {
  return chipLabel(COMP_PERIODS.find((p) => p.v === v));
}

function compPeriodTitle(v) {
  return v === "today" ? t("Today") : v === "7" ? t("Last 7 days") : v === "30" ? t("Last 30 days") : t("All time");
}

// who a score bucket belongs to
function compBucket(data, bucket) {
  if (bucket === "unassigned") return { name: t("Unassigned"), color: UNASSIGNED_COLOR, person: false };
  const idx = data.people.findIndex((p) => String(p.id) === String(bucket));
  const p = data.people[idx];
  if (!p) return { name: t("Unassigned"), color: UNASSIGNED_COLOR, person: false };
  return { name: p.name, color: p.color || PERSON_COLORS[idx % PERSON_COLORS.length], person: true };
}

function avatarHtml(info, big = false) {
  const initial = [...(info.name || "?")][0].toUpperCase();
  return `<span class="avatar ${big ? "big" : ""}" style="background:${info.color}">${esc(initial)}</span>`;
}

function fmtBoardValue(board, v) {
  if (board.display === "duration") return fmtDurationMinutes(v);
  const n = Number.isInteger(v) ? v : round1(v);
  return `${n}${board.unit || ""}`;
}

// boards flattened, with their chore type, minus the ones hidden on this device
function compBoards(data) {
  const out = [];
  data.chore_types.forEach((ct) =>
    ct.boards.forEach((b) => out.push({ ...b, ct, hidden: state.competition.hidden.has(b.id) }))
  );
  return out;
}

// One board in one period: people ranked (ties share a rank), the unassigned
// bucket kept apart - it isn't a competitor, so it never takes a place.
function rankBoard(data, boardId, period) {
  const by = (data.scores[period] && data.scores[period][boardId]) || {};
  const entries = Object.entries(by).map(([bucket, value]) => ({ bucket, value, ...compBucket(data, bucket) }));
  const people = entries.filter((e) => e.person).sort((a, b) => b.value - a.value);
  let rank = 0;
  let prev = null;
  people.forEach((e, i) => {
    if (e.value !== prev) {
      rank = i + 1;
      prev = e.value;
    }
    e.rank = rank;
  });
  const others = entries.filter((e) => !e.person);
  return {
    people,
    others,
    max: Math.max(0, ...entries.map((e) => e.value)),
    total: entries.reduce((s, e) => s + e.value, 0),
    // a win only means something if someone else was in the running
    contested: people.length >= 2,
    leaders: people.filter((e) => e.rank === 1),
  };
}

// Points table over the visible boards: 3 / 2 / 1 for 1st / 2nd / 3rd on
// every contested board.
// Ranks one set of {bucket: value} like rankBoard, but straight from values.
function rankValues(data, by) {
  const entries = Object.entries(by).map(([bucket, value]) => ({ bucket, value, ...compBucket(data, bucket) }));
  const people = entries.filter((e) => e.person).sort((a, b) => b.value - a.value);
  let rank = 0;
  let prev = null;
  people.forEach((e, i) => {
    if (e.value !== prev) {
      rank = i + 1;
      prev = e.value;
    }
    e.rank = rank;
  });
  return { people, contested: people.length >= 2 };
}

// Calendar days (YYYY-MM-DD) that belong to a period, newest = today.
function compPeriodDays(data, period) {
  const days = Object.keys(data.daily || {});
  if (period === "all") return days;
  const n = period === "today" ? 1 : Number(period);
  const [y, m, d] = data.today.split("-").map(Number);
  const first = new Date(Date.UTC(y, m - 1, d - (n - 1))).toISOString().slice(0, 10);
  return days.filter((x) => x >= first && x <= data.today);
}

function compStandings(data, period) {
  const table = {};
  data.people.forEach((p) => {
    table[p.id] = { id: p.id, ...compBucket(data, p.id), points: 0, medals: [0, 0, 0], led: 0 };
  });
  // every day is a round: placings are decided per day and the points are
  // added up over the window - so widening the window never loses points
  const boards = compBoards(data).filter((b) => !b.hidden);
  compPeriodDays(data, period).forEach((day) => {
    const dayScores = data.daily[day] || {};
    boards.forEach((b) => {
      const r = rankValues(data, dayScores[b.id] || {});
      if (!r.contested) return;
      r.people.forEach((e) => {
        const row = table[e.bucket];
        if (!row || e.rank > 3) return;
        row.points += COMP_POINTS[e.rank - 1] * (b.weight ?? 1);
        row.medals[e.rank - 1] += 1;
        if (e.rank === 1) row.led += 1;
      });
    });
  });
  Object.values(table).forEach((row) => (row.points = Math.round(row.points * 10) / 10));
  const rows = Object.values(table).sort(
    (a, b) => b.points - a.points || b.medals[0] - a.medals[0] || b.medals[1] - a.medals[1] || a.name.localeCompare(b.name)
  );
  let rank = 0;
  let prev = null;
  rows.forEach((row, i) => {
    const key = `${row.points}/${row.medals.join(",")}`;
    if (key !== prev) {
      rank = i + 1;
      prev = key;
    }
    row.rank = rank;
  });
  return rows;
}

// Which categories count is one household-wide rule, kept on the server so
// every device shows the same competition. The update is sent as "hide these,
// show those" (not the whole list), so two people editing at once don't undo
// each other; the reply is the authoritative list, incl. anyone else's edits.
async function updateCompHidden(hide, show) {
  const c = state.competition;
  const before = new Set(c.hidden);
  hide.forEach((id) => c.hidden.add(id));
  show.forEach((id) => c.hidden.delete(id));
  refreshCompetitionViews(); // optimistic: the UI answers instantly
  try {
    const res = await api("/api/competition/hidden", { method: "PUT", body: JSON.stringify({ hide, show }) });
    c.hidden = new Set(res.hidden);
  } catch (err) {
    c.hidden = before;
    toast(t("Error: ") + err.message);
  }
  refreshCompetitionViews();
}

async function fetchCompetitionData() {
  const data = await api("/api/competition");
  state.competition.data = data;
  state.competition.hidden = new Set(data.hidden || []);
}

async function loadCompetition() {
  const box = document.getElementById("competition-content");
  if (!state.competition.data) box.innerHTML = `<p class="muted-note">${t("Loading…")}</p>`;
  await fetchCompetitionData();
  renderCompetition();
}

// The category switches live in Settings (they are a household rule, not a
// view option), so Settings loads the data itself.
async function loadCompetitionConfig() {
  try {
    await fetchCompetitionData();
  } catch (err) {
    return; // Settings is still usable without it
  }
  renderCompetitionConfig();
}

// re-draw everything that shows which categories count
function refreshCompetitionViews() {
  if (!state.competition.data) return;
  renderCompetition();
  renderCompetitionConfig();
}

function renderCompetition() {
  const c = state.competition;
  const data = c.data;
  const box = document.getElementById("competition-content");

  const boards = compBoards(data);
  const hiddenCount = boards.filter((b) => b.hidden).length;
  const toolbar = document.getElementById("competition-period-chips");
  renderChips(toolbar, COMP_PERIODS, c.period, (v) => {
    c.period = v;
    setCookie("bm_competition_period", v);
    renderCompetition();
  });

  if (!data.people.length) {
    box.innerHTML = `<p class="muted-note">${t("Add people in Settings to compare stats.")}</p>`;
    return;
  }
  if (!data.chore_types.length) {
    box.innerHTML = `<p class="muted-note">${t("No data for this period.")}</p>`;
    return;
  }
  // which categories count is set under Settings -> Competition; say so here
  // so a missing category isn't a mystery, and make the way there one tap
  const note = hiddenCount
    ? `<button type="button" class="comp-hidden-note" id="comp-hidden-note">⚙ ${t("{n} categories switched off in the competition - change in Settings").replace("{n}", hiddenCount)}</button>`
    : "";
  if (boards.every((b) => b.hidden)) {
    box.innerHTML = `${note}<p class="muted-note">${t("Every category is switched off - turn some on in Settings → What we record.")}</p>`;
  } else {
    box.innerHTML = note + standingsHtml(data, c.period) + leadersTableHtml(data, c.period) + totalsTableHtml(data, c.period) + categoryCardsHtml(data, c.period);
  }
  const noteBtn = box.querySelector("#comp-hidden-note");
  if (noteBtn) {
    noteBtn.addEventListener("click", () => {
      document.querySelector('[data-tab="settings"]').click();
      setTimeout(() => document.getElementById("chore-types-manager").scrollIntoView({ behavior: "smooth", block: "start" }), 400);
    });
  }
}

// ----- standings + podium -----

function standingsHtml(data, period) {
  const rows = compStandings(data, period);
  const contested = rows.some((r) => r.points > 0);
  let podium = "";
  if (contested) {
    const top = rows.filter((r) => r.points > 0 && r.rank <= 3);
    // classic podium order: 2nd | 1st | 3rd (just 1st | 2nd when there are only two)
    const byRank = [1, 2, 3].map((k) => top.filter((r) => r.rank === k)).flat();
    let ordered = byRank;
    if (byRank.length >= 3 && byRank[0].rank === 1 && byRank[1].rank === 2) {
      ordered = [byRank[1], byRank[0], ...byRank.slice(2)];
    }
    podium = `<div class="podium">${ordered
      .map(
        (r) => `<div class="podium-col rank-${Math.min(r.rank, 3)}">
          ${r.rank === 1 ? '<div class="crown">👑</div>' : ""}
          ${avatarHtml(r, true)}
          <div class="podium-name">${esc(r.name)}</div>
          <div class="podium-pts">${r.points} ${t("pts")}</div>
          <div class="podium-block"><span>${MEDALS[Math.min(r.rank, 3) - 1]}</span></div>
        </div>`
      )
      .join("")}</div>`;
  }
  const list = rows
    .map(
      (r) => `<div class="standing-row ${r.rank === 1 && r.points > 0 ? "first" : ""}">
        <span class="standing-rank">${r.points > 0 && r.rank <= 3 ? MEDALS[r.rank - 1] : r.rank}</span>
        ${avatarHtml(r)}
        <span class="standing-name">${esc(r.name)}</span>
        <span class="standing-medals">${r.medals.map((n, i) => (n ? `<span>${MEDALS[i]}${n}</span>` : "")).join("")}</span>
        <span class="standing-pts">${r.points} ${t("pts")}</span>
      </div>`
    )
    .join("");
  return `<section class="comp-section comp-hero">
      <h2>🏆 ${t("Standings")} <small>${compPeriodTitle(period)}</small></h2>
      ${contested ? podium : `<p class="muted-note">${t("Nothing contested in this period yet - it takes two people logging the same thing.")}</p>`}
      <div class="standings">${list}</div>
      <div class="comp-note">${t("3 points for 1st, 2 for 2nd and 1 for 3rd in every category where at least two people are competing. Scores count who logged each entry.")} ${t("Points are won day by day and added up over the period, and multiplied by each category's difficulty (set in the list below, e.g. ×2 for a dirty diaper).")}</div>
    </section>`;
}

// ----- who leads what -----

function leaderChips(data, r, board) {
  if (!r.people.length) return `<span class="muted">–</span>`;
  return r.leaders
    .map(
      (e) => `<span class="lead-chip">${avatarHtml(e)}<span class="lead-name">${esc(e.name)}</span> <b>${fmtBoardValue(board, e.value)}</b></span>`
    )
    .join("");
}

// Points each person earned in each board (summed over the days of the period).
function compBoardPoints(data, period) {
  const out = {};
  const boards = compBoards(data).filter((b) => !b.hidden);
  compPeriodDays(data, period).forEach((day) => {
    const dayScores = data.daily[day] || {};
    boards.forEach((b) => {
      const r = rankValues(data, dayScores[b.id] || {});
      if (!r.contested) return;
      r.people.forEach((e) => {
        if (e.rank > 3) return;
        out[b.id] = out[b.id] || {};
        out[b.id][e.bucket] = (out[b.id][e.bucket] || 0) + COMP_POINTS[e.rank - 1] * (b.weight ?? 1);
      });
    });
  });
  return out;
}

// Rows = every category/board, columns = each person: the points they earned there.
function leadersTableHtml(data, period) {
  const people = data.people.map((p) => String(p.id));
  const pts = compBoardPoints(data, period);
  const fmt = (v) => (v ? String(Math.round(v * 10) / 10) : "–");
  const head = people
    .map((k) => `<th>${avatarHtml(compBucket(data, k))} ${esc(compBucket(data, k).name)}</th>`)
    .join("");
  const best = (by) => Math.max(0, ...people.map((k) => by[k] || 0));
  const cells = (by) => {
    const top = best(by);
    return people.map((k) => `<td class="${top && (by[k] || 0) === top ? "pts-top" : ""}">${fmt(by[k])}</td>`).join("");
  };

  const standings = compStandings(data, period);
  const byPerson = {};
  standings.forEach((r) => (byPerson[r.id] = r.points));
  let body = `<tr class="overall"><th>👑 ${t("Overall")}</th>${cells(byPerson)}</tr>`;

  data.chore_types.forEach((ct) => {
    const rows = ct.boards
      .filter((b) => !state.competition.hidden.has(b.id) && pts[b.id])
      .map(
        (b) =>
          `<tr><th class="metric">${esc(t(b.label))}${b.weight !== 1 ? ` <span class="muted">×${b.weight}</span>` : ""}</th>${cells(pts[b.id])}</tr>`
      )
      .join("");
    if (rows) body += `<tr class="cat"><th colspan="${people.length + 1}">${esc(ct.icon)} ${esc(t(ct.label))}</th></tr>${rows}`;
  });
  return `<section class="comp-section">
      <h2>🏅 ${t("Points by category")} <small>${compPeriodTitle(period)}</small></h2>
      <div class="leaders-wrap"><table class="leaders-table points-table"><thead><tr><th></th>${head}</tr></thead><tbody>${body}</tbody></table></div>
    </section>`;
}

// ----- per person + total -----

// Rows = every shown stat, columns = each person (and "Unassigned" if any
// entry has no person) plus the household total, for the selected period.
function totalsTableHtml(data, period) {
  const buckets = data.people.map((p) => String(p.id));
  const hasUnassigned = compBoards(data).some(
    (b) => !b.hidden && ((data.scores[period] || {})[b.id] || {}).unassigned
  );
  if (hasUnassigned) buckets.push("unassigned");
  const head = buckets.map((b) => `<th>${avatarHtml(compBucket(data, b))} ${esc(compBucket(data, b).name)}</th>`).join("");
  let body = "";
  data.chore_types.forEach((ct) => {
    const rows = ct.boards
      .filter((b) => !state.competition.hidden.has(b.id))
      .map((b) => {
        const by = (data.scores[period] || {})[b.id] || {};
        const total = Object.values(by).reduce((s, v) => s + v, 0);
        if (!total) return "";
        const cells = buckets.map((k) => `<td>${by[k] ? fmtBoardValue(b, by[k]) : "–"}</td>`).join("");
        return `<tr><th class="metric">${esc(t(b.label))}${b.unit && b.display !== "duration" ? ` <span class="muted">(${esc(b.unit)})</span>` : ""}</th>${cells}<td class="total"><b>${fmtBoardValue(b, total)}</b></td></tr>`;
      })
      .join("");
    if (rows) body += `<tr class="cat"><th colspan="${buckets.length + 2}">${esc(ct.icon)} ${esc(t(ct.label))}</th></tr>${rows}`;
  });
  if (!body) return "";
  return `<section class="comp-section">
      <h2>🧮 ${t("Per person and total")} <small>${compPeriodTitle(period)}</small></h2>
      <div class="leaders-wrap"><table class="leaders-table totals-table"><thead><tr><th></th>${head}<th>${t("Total")}</th></tr></thead><tbody>${body}</tbody></table></div>
    </section>`;
}

// ----- category cards -----

function categoryCardsHtml(data, period) {
  const cards = data.chore_types
    .map((ct) => {
      const boards = ct.boards.filter((b) => !state.competition.hidden.has(b.id));
      const metrics = boards
        .map((b) => ({ b, r: rankBoard(data, b.id, period) }))
        .filter((m) => m.r.people.length || m.r.others.length);
      if (!metrics.length) return "";
      const countBoard = metrics.find((m) => m.b.metric === "count");
      const entries = countBoard ? countBoard.r.total : null;
      const metricsHtml = metrics
        .map(({ b, r }) => {
          const rows = [...r.people, ...r.others]
            .map((e) => {
              const medal = e.person ? (r.contested && e.rank <= 3 ? MEDALS[e.rank - 1] : e.rank === 1 ? "•" : e.rank) : "·";
              const share = r.total ? Math.round((e.value / r.total) * 100) : 0;
              return `<div class="comp-row ${e.person && r.contested && e.rank === 1 ? "leader" : ""} ${e.person ? "" : "other"}">
                  <span class="comp-rank">${medal}</span>
                  ${avatarHtml(e)}
                  <span class="comp-name">${esc(e.name)}</span>
                  <div class="comp-bar-track"><div class="comp-bar" style="width:${r.max ? (e.value / r.max) * 100 : 0}%;background:${e.color}"></div></div>
                  <span class="comp-val">${fmtBoardValue(b, e.value)}</span>
                  <span class="comp-share">${share}%</span>
                </div>`;
            })
            .join("");
          const tie = r.contested && r.leaders.length > 1 ? `<span class="badge">${t("tie")}</span>` : "";
          return `<div class="comp-metric"><div class="comp-metric-label">${esc(t(b.label))} ${tie}</div>${rows}</div>`;
        })
        .join("");
      return `<div class="comp-card">
          <div class="comp-card-head">${esc(ct.icon)} ${esc(t(ct.label))}${entries != null ? `<span class="comp-card-total">${entries} ${t("total")}</span>` : ""}</div>
          ${metricsHtml}
        </div>`;
    })
    .join("");
  return `<section class="comp-section">
      <h2>📊 ${t("By category")} <small>${compPeriodTitle(period)}</small></h2>
      ${cards ? `<div class="comp-cards">${cards}</div>` : `<p class="muted-note">${t("Nothing logged in this period yet.")}</p>`}
    </section>`;
}

// ----- choose what's shown -----

// ---------- Settings: one card per chore type ----------
//
// Everything about a chore type lives in its card: whether it is shown and in
// what order, its reminder schedule and push, the "usually done about now"
// question, the session window, which competition categories count (and how
// hard they are), and renaming / fields / quick actions / deleting.

const openCards = new Set(); // keys of cards left expanded across re-renders

async function loadChoreTypesManager() {
  state.allTypes = await api("/api/chore-types?include_disabled=true");
  renderTypeCards();
}

function renderReminderRows() {
  renderTypeCards();
}

function cardSummary(ct) {
  if (!ct.enabled) return [ct.paused_until && fill("until {day}", { day: pauseDay(ct.paused_until) }), recordedSpan(ct)].filter(Boolean).join(" · ");
  const bits = [ct.reminder_enabled === false ? `🔕 ${t("Reminder off")}` : scheduleSummary(ct.schedule)];
  const c = state.competition && state.competition.data && state.competition.data.chore_types.find((x) => x.key === ct.key);
  if (c && c.boards.length) {
    const on = c.boards.filter((b) => !state.competition.hidden.has(b.id)).length;
    bits.push(`🏆 ${on}/${c.boards.length}`);
  }
  return bits.join(" · ");
}

function renderTypeCards() {
  const box = document.getElementById("chore-types-manager");
  if (!box) return;
  const on = (state.allTypes || []).filter((ct) => ct.enabled);
  const paused = (state.allTypes || []).filter((ct) => !ct.enabled && (ct.records || ct.paused_until || !ct.is_builtin));
  box.innerHTML = `<p class="field-help">${t("Choose what you write down at the moment. Pausing takes the card, its buttons and reminders away for the family; what was recorded stays in the history, the days and the statistics.")}</p><button type="button" class="btn secondary kind-sets" data-presets>${t("Choose a set for this time")}</button>`;
  const pushOn = !!(state.push && state.push.subscribed);
  const muted = new Set((state.push && state.push.muted_types) || []);

  [...on, ...paused].forEach((ct, i) => {
    if (i === on.length) box.insertAdjacentHTML("beforeend", `<h3 class="ct-group">${t("Paused")}</h3>`);
    const nudge = ct.nudge || { enabled: true, before_minutes: 45, after_minutes: 150 };
    const card = document.createElement("div");
    card.className = `ct-card ${ct.enabled ? "" : "disabled"} ${openCards.has(ct.key) ? "open" : ""}`;
    card.dataset.key = ct.key;
    card.innerHTML = `
      <div class="ct-card-head">
        <div class="ct-manage-order ${ct.enabled ? "" : "hidden"}">
          <button type="button" class="icon-btn" data-move="up" ${i === 0 ? "disabled" : ""} title="${t("Move up")}">▲</button>
          <button type="button" class="icon-btn" data-move="down" ${i === on.length - 1 ? "disabled" : ""} title="${t("Move down")}">▼</button>
        </div>
        <button type="button" class="ct-card-title">
          <span class="ct-name">${esc(ct.icon)} <strong>${esc(t(ct.label))}</strong>${ct.is_builtin ? "" : ` <span class="custom-pill">${t("custom")}</span>`}${state.children.length > 1 && !ct.per_child ? ` <span class="custom-pill">${t("shared by all children")}</span>` : ""}</span>
          <span class="ct-sum muted">${esc(cardSummary(ct))}</span>
        </button>
        <label class="switch" title="${t("Recorded now")}"><input aria-label="${esc(`${t("Recorded now")}: ${t(ct.label)}`)}" type="checkbox" class="ct-enabled-toggle" ${ct.enabled ? "checked" : ""}><span class="slider"></span></label>
        <span class="ct-caret">▾</span>
      </div>
      ${ct.enabled ? "" : untilHtml(ct)}
      <div class="ct-card-body">
        <section class="ct-sec">
          <h4>⏰ ${t("Reminder")}</h4>
          <label class="switch-label"><input type="checkbox" class="reminder-toggle" ${ct.reminder_enabled ? "checked" : ""}> ${t("Reminder on")}</label>
          <div class="reminder-controls ${ct.reminder_enabled ? "" : "dimmed"}">
            <div class="sched-wrap">${scheduleEditorHtml()}</div>
            <label>${t("Notify")} <input type="number" min="0" max="1440" class="lead-input" style="width:72px" value="${ct.push_lead_minutes || 0}"> ${t("min before due")}</label>
            ${pushOn ? `<label class="switch-label push-toggle"><input type="checkbox" ${muted.has(ct.key) ? "" : "checked"}> 🔔 ${t("Push to this device")}</label>` : ""}
            ${pushOn ? `<div class="push-sched" data-key="${ct.key}">${pushScheduleText(ct)}</div>` : ""}
          </div>
        </section>
        <section class="ct-sec ct-nudge">
          <h4>💬 ${t("Ask when logging something else around the usual time")}</h4>
          <div class="muted ct-hint">${t("For items done once a day: when you log anything else near the time it is usually done and it is not logged yet today, ask about it.")}</div>
          <label class="switch-label"><input type="checkbox" class="nudge-on" ${nudge.enabled ? "checked" : ""}> ${t("Ask")}</label>
          <div class="row nudge-win">
            <label><input type="number" min="0" max="720" class="nudge-before" style="width:72px" value="${nudge.before_minutes}"> ${t("min before")}</label>
            <label><input type="number" min="0" max="720" class="nudge-after" style="width:72px" value="${nudge.after_minutes}"> ${t("min after the usual time")}</label>
          </div>
        </section>
        ${
          ct.session_window_configurable
            ? `<section class="ct-sec"><h4>🕒 ${t("Session window")}</h4>
                <div class="muted ct-hint">${t("How long after the last checkpoint new ones still join the same entry.")}</div>
                <label><input type="number" min="0" class="session-window-input" style="width:92px" value="${ct.session_window_minutes ?? ""}"> ${t("min")}</label></section>`
            : ""
        }
        ${ct.products ? `<section class="ct-sec"><h4>${t("Products and amounts")}</h4><button type="button" class="btn secondary" data-products="${esc(ct.key)}">${ct.products.length ? esc(ct.products.filter((p) => p.in_use).map((p) => p.name).join(", ") || t("Products and amounts")) : t("+ Add a product")}</button></section>` : ""}
        ${buttonsSectionHtml(ct)}
        <div class="ct-save-row"><button type="button" class="btn save-settings-btn">${t("Save")}</button></div>
        <section class="ct-sec ct-comp"></section>
        <section class="ct-sec">
          <h4>${t("Name, fields and quick actions")}</h4>
          <div class="row">
            <button type="button" class="btn secondary ct-edit-btn">${t("Edit")}</button>
            ${ct.is_builtin ? "" : `<button type="button" class="btn secondary" data-merge-kind="${esc(ct.key)}">${t("Merge into another kind")}</button><button type="button" class="btn danger ct-delete-btn">${t("Delete")}</button>`}
          </div>
        </section>
      </div>`;

    // open / close
    card.querySelector(".ct-card-title").addEventListener("click", () => {
      card.classList.toggle("open");
      if (card.classList.contains("open")) openCards.add(ct.key);
      else openCards.delete(ct.key);
    });
    card.querySelector(".ct-caret").addEventListener("click", () => card.querySelector(".ct-card-title").click());
    // order
    card.querySelector('[data-move="up"]').addEventListener("click", () => moveChoreType(on, i, -1));
    card.querySelector('[data-move="down"]').addEventListener("click", () => moveChoreType(on, i, 1));
    // shown on the dashboard
    card.querySelector(".ct-enabled-toggle").addEventListener("change", (e) => setRecorded(ct.key, e.target.checked));

    // reminder
    const editor = mountScheduleEditor(card.querySelector(".sched-wrap"), ct.schedule);
    // only meaningful for items done once a day: follow the schedule being edited
    const nudgeSec = card.querySelector(".ct-nudge");
    const syncNudge = () => {
      const sch = editor.get();
      const onceADay = !!sch && (sch.mode === "calendar_day" || (sch.mode === "times" && sch.every_days === 1 && sch.times.length === 1));
      nudgeSec.style.display = onceADay ? "" : "none";
    };
    const schedWrap = card.querySelector(".sched-wrap");
    ["change", "input", "click"].forEach((ev) => schedWrap.addEventListener(ev, syncNudge));
    syncNudge();
    const reminderToggle = card.querySelector(".reminder-toggle");
    reminderToggle.addEventListener("change", async () => {
      try {
        await api(`/api/chore-types/${ct.key}/settings`, { method: "PUT", body: JSON.stringify({ reminder_enabled: reminderToggle.checked }) });
      } catch (err) {
        reminderToggle.checked = !reminderToggle.checked;
        toast(t("Error: ") + err.message);
        return;
      }
      card.querySelector(".reminder-controls").classList.toggle("dimmed", !reminderToggle.checked);
      toast("Saved");
      ct.reminder_enabled = reminderToggle.checked;
      card.querySelector(".ct-sum").textContent = cardSummary(ct);
      await loadChoreTypes();
      loadDashboard();
      refreshPushStatus();
    });

    // one Save for schedule + push lead + nudge + session window
    card.querySelector(".save-settings-btn").addEventListener("click", async () => {
      const schedule = editor.get();
      if (!schedule) {
        toast(t("Error: ") + t("Fill in the interval or add at least one time"));
        return;
      }
      const sessionInput = card.querySelector(".session-window-input");
      const leadInput = card.querySelector(".lead-input");
      const body = { push_lead_minutes: leadInput.value !== "" ? Math.max(0, Number(leadInput.value)) : 0 };
      if (sessionInput) body.session_window_minutes = sessionInput.value !== "" ? Number(sessionInput.value) : null;
      const num = (el, d) => (el.value === "" ? d : Math.max(0, Math.min(720, Number(el.value))));
      try {
        await api(`/api/chore-types/${ct.key}/schedule`, { method: "PUT", body: JSON.stringify(schedule) });
        await api(`/api/chore-types/${ct.key}/settings`, { method: "PUT", body: JSON.stringify(body) });
        await api(`/api/chore-types/${ct.key}/nudge`, {
          method: "PUT",
          body: JSON.stringify({
            enabled: card.querySelector(".nudge-on").checked,
            before_minutes: num(card.querySelector(".nudge-before"), 45),
            after_minutes: num(card.querySelector(".nudge-after"), 150),
          }),
        });
      } catch (err) {
        toast(t("Error: ") + err.message);
        return;
      }
      toast("Saved");
      await loadChoreTypes();
      await loadChoreTypesManager();
      loadDashboard();
      refreshPushStatus();
    });

    // push for this device
    const pushToggle = card.querySelector(".push-toggle input");
    if (pushToggle) {
      pushToggle.addEventListener("change", async () => {
        const next = new Set((state.push && state.push.muted_types) || []);
        if (pushToggle.checked) next.delete(ct.key);
        else next.add(ct.key);
        try {
          await savePushMuted([...next]);
          updatePushScheduleTexts();
        } catch (err) {
          pushToggle.checked = !pushToggle.checked;
          toast(t("Error: ") + err.message);
        }
      });
    }

    // name / fields / quick actions / delete
    card.querySelector(".ct-edit-btn").addEventListener("click", () => openChoreTypeBuilder(ct));
    const delBtn = card.querySelector(".ct-delete-btn");
    if (delBtn) {
      delBtn.addEventListener("click", async () => {
        if (!confirm(`${t("Delete")} "${t(ct.label)}"? ${t("This also deletes all of its logged events.")}`)) return;
        await api(`/api/chore-types/${ct.key}`, { method: "DELETE" });
        toast("Deleted");
        openCards.delete(ct.key);
        await loadChoreTypes();
        await loadChoreTypesManager();
        loadDashboard();
      });
    }
    box.appendChild(card);
  });
  box.insertAdjacentHTML("beforeend", catalogHtml());
  renderCompetitionConfig();
}

// Competition section inside each card: which categories count and how hard
// they are. A household-wide rule, kept on the server (see updateCompHidden).
function renderCompetitionConfig() {
  const c = state.competition;
  const data = c.data;
  if (!data) return;
  document.querySelectorAll("#chore-types-manager .ct-card").forEach((card) => {
    const el = card.querySelector(".ct-comp");
    const ct = data.chore_types.find((x) => x.key === card.dataset.key);
    if (!el) return;
    if (!ct || !ct.boards.length) {
      el.innerHTML = "";
      return;
    }
    el.innerHTML = `
      <h4>🏆 ${t("Competition")}</h4>
      <div class="muted ct-hint">${t("Which categories count, and how hard each is (points multiplier). Applies to everyone, on every device.")}</div>
      <div class="cfg-boards">${ct.boards
        .map(
          (b) => `<span class="cfg-board-wrap"><label class="cfg-board"><input type="checkbox" data-board="${b.id}" ${c.hidden.has(b.id) ? "" : "checked"}> ${esc(t(b.label))}${b.unit && b.display !== "duration" ? ` <span class="muted">(${esc(b.unit)})</span>` : ""}</label><label class="cfg-weight" title="${t("Difficulty (points multiplier)")}">×<input type="number" min="0" max="20" step="0.5" inputmode="decimal" data-weight="${b.id}" data-default="${b.default_weight}" value="${b.weight}"></label></span>`
        )
        .join("")}</div>`;
    el.querySelectorAll("[data-board]").forEach((box) => {
      box.addEventListener("change", () => {
        if (box.checked) updateCompHidden([], [box.dataset.board]);
        else updateCompHidden([box.dataset.board], []);
      });
    });
    el.querySelectorAll("[data-weight]").forEach((inp) => {
      inp.addEventListener("change", async () => {
        const raw = inp.value.trim();
        const w = raw === "" ? null : Math.max(0, Number(raw));
        try {
          await api("/api/competition/weights", {
            method: "PUT",
            body: JSON.stringify({ weights: { [inp.dataset.weight]: w === Number(inp.dataset.default) ? null : w } }),
          });
          await fetchCompetitionData();
          refreshCompetitionViews();
        } catch (err) {
          toast(t("Error: ") + err.message);
        }
      });
    });
    const sum = card.querySelector(".ct-sum");
    const typeInfo = (state.allTypes || []).find((x) => x.key === card.dataset.key);
    if (sum && typeInfo) sum.textContent = cardSummary(typeInfo);
  });
}

// ---------- stats: overview + detail ----------

// Period / forecast choices. Short chip text is language-specific inline (not
// in the I18N dictionary) so these tiny abbreviations can't collide with the
// substring-based summary translation.
const STATS_PERIODS = [
  { v: "1", en: "24h", uk: "24 год" },
  { v: "7", en: "7d", uk: "7 д" },
  { v: "14", en: "14d", uk: "14 д" },
  { v: "30", en: "30d", uk: "30 д" },
  { v: "90", en: "90d", uk: "90 д" },
  { v: "365", en: "1y", uk: "1 р" },
  { v: "all", en: "All", uk: "Все" },
];
const STATS_FORECASTS = [
  { v: "0", en: "Off", uk: "Вимк" },
  { v: "7", en: "+1w", uk: "+1 тиж" },
  { v: "14", en: "+2w", uk: "+2 тиж" },
  { v: "30", en: "+1m", uk: "+1 міс" },
  { v: "90", en: "+3m", uk: "+3 міс" },
  { v: "180", en: "+6m", uk: "+6 міс" },
  { v: "365", en: "+1y", uk: "+1 р" },
];

function chipLabel(chip) {
  return state.lang === "uk" ? chip.uk : chip.en;
}

function renderChips(container, chips, current, onPick) {
  container.innerHTML = chips
    .map((c) => `<button type="button" class="chip ${String(c.v) === String(current) ? "active" : ""}" data-v="${c.v}">${c.html || chipLabel(c)}</button>`)
    .join("");
  container.querySelectorAll(".chip").forEach((b) => b.addEventListener("click", () => onPick(b.dataset.v)));
}

// What the overview cards and the "at a glance" block need to know about one
// metric: for per-day metrics the last full day and the recent average, for
// point-in-time readings (weight/height) the latest reading - each judged
// against the healthy range for that date.
function metricSummary(data, name, meta) {
  const days = data.days;
  const refOf = (d) =>
    d && d[`${name}_ref_min`] != null
      ? { min: d[`${name}_ref_min`], max: d[`${name}_ref_max`], mid: d[`${name}_ref_mid`] }
      : null;

  if (meta.last) {
    const latest = data.latest && data.latest[name];
    if (!latest) return null;
    const ref = refOf(days.find((d) => d.date === latest.date));
    return {
      kind: "last",
      value: latest.value,
      date: latest.date,
      ref,
      status: ref ? rangeStatus(latest.value, ref.min, ref.max) : null,
      percentile: latest.percentile,
    };
  }

  // only full days from the first logged event on - today is unfinished and
  // days before tracking began aren't "zero", they're just not recorded
  const done = days.filter((d) => !d.future && !d.partial);
  const firstIdx = done.findIndex((d) => d.count > 0);
  const seen = firstIdx < 0 ? [] : done.slice(firstIdx);
  // quiet days count as 0 - skipping them would make "last 7 days" reach back
  // to old data when nothing was logged recently
  const valued = seen;
  if (!valued.length || !seen.some((d) => name === "count" || d[name] != null)) return null;
  const value = (d) => (name === "count" ? d.count : d[name] ?? 0);

  const recent = valued.slice(-7);
  const avg = recent.reduce((s, d) => s + value(d), 0) / recent.length;
  const lastDay = valued[valued.length - 1];
  const ref = refOf(lastDay);
  const withRef = recent.filter((d) => refOf(d));
  const inRange = withRef.filter((d) => {
    const r = refOf(d);
    return rangeStatus(value(d), r.min, r.max) === "ok";
  }).length;
  return {
    kind: "avg",
    avg,
    n: recent.length,
    lastDay: { date: lastDay.date, value: value(lastDay) },
    ref,
    status: ref ? rangeStatus(avg, ref.min, ref.max) : null,
    dayStatus: ref ? rangeStatus(value(lastDay), ref.min, ref.max) : null,
    inRange,
    of: withRef.length,
  };
}

function metricNames(ct, data) {
  const hasLast = data.numeric_fields.some((n) => metricMeta(ct, n).last);
  // "events per day" is noise for a weigh-in / measurement log
  return hasLast ? [...data.numeric_fields] : ["count", ...data.numeric_fields];
}

function hasRef(data, name) {
  return data.days.some((d) => d[`${name}_ref_min`] != null);
}

function flagGlyph(status) {
  return status === "ok" ? "✓" : status === "low" ? "▼" : status === "high" ? "▲" : "";
}

// ----- overview -----

async function showStatsOverview() {
  state.statsOf = null;
  went();
  document.getElementById("stats-overview").classList.remove("hidden");
  document.getElementById("week-box").classList.remove("hidden");
  document.getElementById("totals-box").classList.remove("hidden");
  document.getElementById("stats-detail").classList.add("hidden");
  await loadStatsOverview();
}

function showStatsDetail(key) {
  state.statsOf = key;
  went();
  document.getElementById("stats-overview").classList.add("hidden");
  document.getElementById("week-box").classList.add("hidden");
  document.getElementById("totals-box").classList.add("hidden");
  document.getElementById("stats-detail").classList.remove("hidden");
  loadStats(key);
}

async function loadStatsOverview() {
  const box = document.getElementById("stats-overview");
  loadWeek();
  loadTotals();
  if (!box.querySelector(".overview-grid")) box.innerHTML = `<p class="muted-note">${t("Loading…")}</p>`; // else what was there stays until the answer
  const types = trackedTypes();
  const results = await Promise.all(
    types.map((ct) => {
      // weigh-ins are sparse, so show their whole history; everything else, the last month
      const hasLast = ct.fields.some((f) => f.numeric_stat && f.stat_agg === "last");
      return api(`/api/stats/${ct.key}?${hasLast ? "all_time=true" : "days=30"}`).catch(() => null);
    })
  );
  if (!types.length) {
    box.innerHTML = `<p class="muted-note">${t("No chore types yet.")}</p>`;
    return;
  }

  let html = "";
  if (results.some((d) => d && d.has_guidance && d.age_days == null)) {
    html += `<div class="stats-notice">${t("Set the baby's birth date in Settings to compare with healthy ranges and see forecasts.")}</div>`;
  }
  box.innerHTML = `${html}<div class="overview-grid"></div>`;
  let grid = box.querySelector(".overview-grid");

  types.forEach((ct, i) => {
    if (!ct.enabled && !box.querySelector(".past-kinds")) {
      box.insertAdjacentHTML("beforeend", `<h3 class="past-kinds">${t("Recorded earlier")}</h3><div class="overview-grid"></div>`);
      grid = box.lastElementChild;
    }
    const data = results[i];
    const card = document.createElement("div");
    card.className = "overview-card";
    let body = `<div class="sparkline-empty">${t("No data yet")}</div>`;
    let badge = "";

    if (data && data.total_events > 0) {
      // metrics that have a healthy range come first; fall back to the first metric
      const names = metricNames(ct, data);
      const candidates = names.filter((n) => hasRef(data, n));
      const chosen = (candidates.length ? candidates : names.slice(0, 1))
        .map((n) => ({ name: n, meta: metricMeta(ct, n) }))
        .map((m) => ({ ...m, sum: metricSummary(data, m.name, m.meta) }))
        .filter((m) => m.sum)
        .slice(0, 3);

      if (chosen.length) {
        const first = chosen[0];
        const points = data.days
          // today is unfinished, so it would draw a misleading dip - except for
          // point-in-time readings, which aren't cumulative
          .filter((d) => !d.future && (first.meta.last || !d.partial))
          .map((d) => ({
            value: first.name === "count" ? d.count : d[first.name],
            refMin: d[`${first.name}_ref_min`],
            refMax: d[`${first.name}_ref_max`],
          }));
        const spark = svgSparkline(points, "var(--primary)", first.meta.zeroBased);
        const rows = chosen
          .map((m) => {
            const s = m.sum;
            const status = s.kind === "last" ? s.status : s.dayStatus;
            const val = s.kind === "last" ? s.value : s.lastDay.value;
            const when =
              s.kind === "last"
                ? fmtShortDate(s.date)
                : s.lastDay.date === addDaysIso(data.today, -1)
                  ? t("Yesterday")
                  : fmtShortDate(s.lastDay.date);
            const pct = s.kind === "last" && s.percentile != null ? ` <span class="ov-pct">P${Math.round(s.percentile)}</span>` : "";
            return `<div class="ov-row">
                <span class="ov-label">${m.meta.label}<span class="ov-when">${when}</span></span>
                <span class="ov-val">${m.meta.fmt(val)}${pct}</span>
                <span class="ov-flag ${status || ""}" title="${status ? statusText(status) : ""}">${flagGlyph(status)}</span>
              </div>
              ${s.ref ? `<div class="ov-range">${t("Healthy")}: ${m.meta.range(s.ref.min, s.ref.max)}</div>` : ""}`;
          })
          .join("");
        const statuses = chosen.map((m) => (m.sum.kind === "last" ? m.sum.status : m.sum.dayStatus)).filter(Boolean);
        if (statuses.length) {
          const bad = statuses.some((s) => s !== "ok");
          badge = `<span class="badge ${bad ? "warn" : "ok"}">${bad ? "⚠" : "✓"}</span>`;
        }
        body = `<div class="overview-spark">${spark}</div>${rows}`;
      } else {
        body = `<div class="sparkline-empty">${t("No data yet")}</div>`;
      }
    }
    card.innerHTML = `
      <div class="overview-card-head">
        <span class="overview-icon">${esc(ct.icon)}</span>
        <span class="overview-label">${esc(t(ct.label))}${ct.enabled ? "" : `<small>${esc(recordedSpan(ct))}</small>`}</span>
        ${ct.enabled ? badge : ""}
      </div>
      ${body}`;
    card.addEventListener("click", () => showStatsDetail(ct.key));
    grid.appendChild(card);
  });
}

function addDaysIso(ds, n) {
  return new Date(isoToMs(ds) + n * DAY_MS).toISOString().slice(0, 10);
}

// ----- detail -----

function renderStatsControls() {
  const s = state.stats;
  renderChips(
    document.getElementById("stats-type-chips"),
    trackedTypes().map((ct) => ({ v: ct.key, html: esc(`${ct.icon} ${t(ct.label)}`) })),
    s.key,
    (v) => loadStats(v)
  );
  renderChips(document.getElementById("stats-period-chips"), STATS_PERIODS, s.days, (v) => {
    s.days = v;
    setCookie("bm_stats_days", v);
    loadStats();
  });
  renderChips(document.getElementById("stats-forecast-chips"), STATS_FORECASTS, s.forecast, (v) => {
    s.forecast = v;
    setCookie("bm_stats_forecast", v);
    loadStats();
  });
}

function insightCardHtml(m) {
  const s = m.sum;
  const status = s.status;
  let value;
  let sub;
  if (s.kind === "last") {
    value = m.meta.fmt(s.value);
    sub = `${t("as of")} ${fmtShortDate(s.date)}`;
  } else {
    value = m.meta.fmt(s.avg);
    sub = t("avg per day, last {n} days").replace("{n}", s.n);
  }
  const extra = [];
  if (s.ref) extra.push(`${t("Healthy")}: <strong>${m.meta.range(s.ref.min, s.ref.max)}</strong>`);
  if (s.kind === "last" && s.percentile != null) extra.push(`${t("WHO percentile")}: <strong>${Math.round(s.percentile)}</strong>`);
  if (s.kind === "avg" && s.of) extra.push(t("{k} of {m} days in range").replace("{k}", s.inRange).replace("{m}", s.of));
  return `<div class="insight ${status || ""}">
      <div class="insight-top"><span class="insight-label">${m.meta.label}</span>${status ? `<span class="badge ${status}">${flagGlyph(status)} ${statusText(status)}</span>` : ""}</div>
      <div class="insight-value">${value}</div>
      <div class="insight-sub">${sub}</div>
      ${extra.map((x) => `<div class="insight-extra">${x}</div>`).join("")}
    </div>`;
}

// Healthy ranges at a few dates ahead, next to where the forecast expects you to be
function aheadTableHtml(data, ct, metrics) {
  const fut = data.days.filter((d) => d.future);
  const todayEntry = data.days.find((d) => d.date === data.today);
  if (!fut.length || !todayEntry) return "";
  const horizon = fut.length;
  const offsets = [...new Set([Math.ceil(horizon / 4), Math.ceil(horizon / 2), Math.ceil((horizon * 3) / 4), horizon])].filter((k) => k >= 1);
  const cols = [{ head: t("Today"), entry: todayEntry }].concat(
    offsets.map((k) => ({
      head: k < 14 ? `+${k}${state.lang === "uk" ? " д" : "d"}` : k <= 56 ? `+${Math.round(k / 7)}${state.lang === "uk" ? " тиж" : "w"}` : `+${Math.round(k / 30.44)}${state.lang === "uk" ? " міс" : "mo"}`,
      entry: fut[k - 1],
    }))
  );
  const rows = metrics
    .filter((m) => cols.some((c) => c.entry[`${m.name}_ref_min`] != null))
    .map((m) => {
      const fc = Object.fromEntries(((data.forecast && data.forecast[m.name]) || []).map((p) => [p.date, p.value]));
      const cells = cols
        .map((c) => {
          const lo = c.entry[`${m.name}_ref_min`];
          const hi = c.entry[`${m.name}_ref_max`];
          if (lo == null) return `<td class="muted">–</td>`;
          const fv = fc[c.entry.date];
          const st = rangeStatus(fv, lo, hi);
          return `<td><div class="ah-range">${m.meta.range(lo, hi)}</div>${fv != null ? `<div class="ah-fc ${st || ""}">${t("Forecast")}: ${m.meta.fmt(fv)}</div>` : ""}</td>`;
        })
        .join("");
      return `<tr><th>${m.meta.label}</th>${cells}</tr>`;
    })
    .join("");
  if (!rows) return "";
  const head = cols
    .map((c) => `<th><div>${c.head}</div><div class="ah-date">${fmtShortDate(c.entry.date)}${c.entry.age_days != null ? ` · ${fmtAge(c.entry.age_days)}` : ""}</div></th>`)
    .join("");
  return `<div class="chart-block ahead">
      <h3>${t("Healthy ranges ahead")}</h3>
      <div class="ahead-wrap"><table class="ahead-table"><thead><tr><th></th>${head}</tr></thead><tbody>${rows}</tbody></table></div>
      <div class="chart-ref-note">${t("Forecast: per-day metrics assume the last 7 days continue; weight and height keep tracking the same WHO growth percentile. Healthy ranges are the guidance for the baby's age on each date.")}</div>
    </div>`;
}

// ---------- sleep analysis (stats page for sleep) ----------

const clock = (min) => `${String(Math.floor((min % 1440) / 60)).padStart(2, "0")}:${String(Math.round(min % 60)).padStart(2, "0")}`;

// Plain date-scaled line chart at native pixel size. points: [{ts, y, label?}];
// band: [lo, hi] shaded reference; yFmt formats the axis; yRange fixes the axis.
function simpleLineChart(points, { color = "var(--primary)", band = null, yFmt = (v) => v, yRange = null, h = 190, zero = false } = {}) {
  if (!points.length) return "";
  const padL = 46;
  const padR = 14;
  const padT = 14;
  const padB = 26;
  const xs = points.map((p) => p.ts);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs, minX + 86400000);
  const spanDays = (maxX - minX) / 86400000;
  const w = Math.max(340, Math.round(spanDays * (spanDays <= 30 ? 26 : 10)) + padL + padR);
  const ys = points.map((p) => p.y).concat(band || []);
  let lo = yRange ? yRange[0] : Math.min(...ys);
  let hi = yRange ? yRange[1] : Math.max(...ys);
  if (hi - lo < 1) hi = lo + 1;
  if (!yRange) {
    const pad = (hi - lo) * 0.12;
    lo = zero ? 0 : lo - pad;
    hi += pad;
  }
  const x = (ts) => padL + ((ts - minX) / (maxX - minX)) * (w - padL - padR);
  const y = (v) => padT + (1 - (v - lo) / (hi - lo)) * (h - padT - padB);
  let svg = "";
  for (let i = 0; i <= 4; i++) {
    const v = lo + ((hi - lo) * i) / 4;
    svg += `<line x1="${padL}" x2="${w - padR}" y1="${y(v)}" y2="${y(v)}" stroke="currentColor" opacity="0.12"></line>`;
    svg += `<text x="${padL - 6}" y="${y(v) + 3}" font-size="10" text-anchor="end" fill="currentColor" opacity="0.65">${yFmt(v)}</text>`;
  }
  if (band) svg += `<rect x="${padL}" width="${w - padL - padR}" y="${y(band[1])}" height="${Math.max(0, y(band[0]) - y(band[1]))}" fill="var(--ok)" opacity="0.14"></rect>`;
  svg += `<path d="${points.map((p, i) => `${i ? "L" : "M"}${x(p.ts).toFixed(1)},${y(p.y).toFixed(1)}`).join(" ")}" fill="none" stroke="${color}" stroke-width="2"></path>`;
  const dots = points.length <= 120;
  points.forEach((p) => {
    if (dots) svg += `<circle cx="${x(p.ts).toFixed(1)}" cy="${y(p.y).toFixed(1)}" r="2.8" fill="${color}"><title>${p.label || ""} ${yFmt(p.y)}</title></circle>`;
  });
  const ticks = Math.min(6, Math.max(1, Math.round(spanDays / 3)));
  for (let i = 0; i <= ticks; i++) {
    const ts = minX + ((maxX - minX) * i) / ticks;
    svg += `<text x="${x(ts).toFixed(1)}" y="${h - 8}" font-size="10" text-anchor="middle" fill="currentColor" opacity="0.6">${fmtShortDate(new Date(ts).toISOString().slice(0, 10))}</text>`;
  }
  return `<svg viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" style="color:inherit">${svg}</svg>`;
}

function chartBlock(title, inner, note = "") {
  const el = document.createElement("div");
  el.className = "chart-block";
  el.innerHTML = `<h3>${title}</h3>${inner}${note ? `<div class="chart-ref-note">${note}</div>` : ""}`;
  return el;
}

// 14-day sleep diary: one row per day, the 24 hours across, sleep as bars.
function sleepDiarySvg(timeline) {
  const rowH = 20;
  const padL = 58;
  const w = padL + 24 * 28 + 10;
  const h = 18 + timeline.length * rowH + 6;
  const x = (min) => padL + (min / 1440) * (w - padL - 10);
  let svg = "";
  for (let hr = 0; hr <= 24; hr += 3) {
    svg += `<line x1="${x(hr * 60)}" x2="${x(hr * 60)}" y1="14" y2="${h - 4}" stroke="currentColor" opacity="0.14"></line>`;
    svg += `<text x="${x(hr * 60)}" y="10" font-size="10" text-anchor="middle" fill="currentColor" opacity="0.6">${String(hr).padStart(2, "0")}</text>`;
  }
  timeline.forEach((d, i) => {
    const top = 18 + i * rowH;
    svg += `<text x="${padL - 6}" y="${top + 13}" font-size="10" text-anchor="end" fill="currentColor" opacity="0.7">${fmtShortDate(d.date)}</text>`;
    svg += `<rect x="${padL}" y="${top + 2}" width="${w - padL - 10}" height="${rowH - 5}" rx="3" fill="currentColor" opacity="0.05"></rect>`;
    d.segs.forEach(([a, b]) => {
      svg += `<rect x="${x(a).toFixed(1)}" y="${top + 2}" width="${Math.max(2, x(b) - x(a)).toFixed(1)}" height="${rowH - 5}" rx="3" fill="var(--primary)" opacity="0.85"><title>${clock(a)}-${clock(b % 1440 || 1440)}</title></rect>`;
    });
  });
  return `<svg viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" style="color:inherit">${svg}</svg>`;
}

function hourProfileSvg(profile) {
  const padL = 34;
  const w = padL + 24 * 26 + 10;
  const h = 150;
  const x = (hr) => padL + (hr / 24) * (w - padL - 10);
  const y = (v) => 14 + (1 - v / 100) * (h - 14 - 24);
  let svg = "";
  [0, 50, 100].forEach((v) => {
    svg += `<line x1="${padL}" x2="${w - 10}" y1="${y(v)}" y2="${y(v)}" stroke="currentColor" opacity="0.14"></line>`;
    svg += `<text x="${padL - 5}" y="${y(v) + 3}" font-size="10" text-anchor="end" fill="currentColor" opacity="0.65">${v}%</text>`;
  });
  const pts = profile.map((v, hr) => `${x(hr + 0.5).toFixed(1)},${y(v).toFixed(1)}`);
  svg += `<path d="M${x(0).toFixed(1)},${y(0)} L${pts.join(" L")} L${x(24).toFixed(1)},${y(0)} Z" fill="var(--primary)" opacity="0.2"></path>`;
  svg += `<path d="M${pts.join(" L")}" fill="none" stroke="var(--primary)" stroke-width="2"></path>`;
  for (let hr = 0; hr <= 24; hr += 3) svg += `<text x="${x(hr)}" y="${h - 8}" font-size="10" text-anchor="middle" fill="currentColor" opacity="0.6">${String(hr).padStart(2, "0")}</text>`;
  return `<svg viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" style="color:inherit">${svg}</svg>`;
}

function sleepAnalysisBlocks(data) {
  const a = data.sleep_analysis;
  if (!a) return [];
  const d = fmtDurationMinutes;
  const out = [];
  const ref = a.ref;
  const status = (v, lo, hi) => (v == null || lo == null ? "" : v < lo ? "low" : v > hi ? "high" : "ok");
  const kpi = (label, value, sub = "", cls = "") =>
    `<div class="kpi ${cls}"><div class="kpi-label">${label}</div><div class="kpi-value">${value}</div>${sub ? `<div class="kpi-sub">${sub}</div>` : ""}</div>`;
  const hrs = (m) => `${Math.round((m / 60) * 10) / 10}${state.lang === "uk" ? " год" : "h"}`;

  const kpis = [];
  if (a.avg_total_per_day_minutes != null)
    kpis.push(kpi(t("Sleep per day"), hrs(a.avg_total_per_day_minutes), ref ? `${t("typical")} ${ref.total_min_h}-${ref.total_max_h}${state.lang === "uk" ? " год" : "h"}` : "", status(a.avg_total_per_day_minutes / 60, ref && ref.total_min_h, ref && ref.total_max_h)));
  if (a.avg_awake_minutes != null)
    kpis.push(kpi(t("Average awake window"), d(a.avg_awake_minutes), ref ? `${t("typical")} ${d(ref.awake_min)}-${d(ref.awake_max)}` : "", status(a.avg_awake_minutes, ref && ref.awake_min, ref && ref.awake_max)));
  if (a.awake_in_range_pct != null) kpis.push(kpi(t("Awake windows in the typical range"), `${a.awake_in_range_pct}%`));
  if (a.avg_naps_per_day != null) kpis.push(kpi(t("Naps per day"), a.avg_naps_per_day));
  kpis.push(kpi(t("Average sleep"), d(a.avg_sleep_minutes), `${t("longest")} ${d(a.longest_sleep_minutes)}`));
  if (a.longest_awake_minutes != null) kpis.push(kpi(t("Longest awake window"), d(a.longest_awake_minutes)));
  if (a.bedtime) kpis.push(kpi(t("Usual bedtime"), clock(a.bedtime.mean_min), `± ${a.bedtime.sd_min} ${t("min")}`));
  if (a.wake) kpis.push(kpi(t("Usual wake-up"), clock(a.wake.mean_min), `± ${a.wake.sd_min} ${t("min")}`));
  if (a.regularity != null) kpis.push(kpi(t("Regularity"), `${a.regularity}/100`, t("how steady bedtime and wake-up are"), a.regularity >= 70 ? "ok" : a.regularity >= 40 ? "" : "low"));
  if (a.avg_wakeups_per_night != null) kpis.push(kpi(t("Night wake-ups"), a.avg_wakeups_per_night, t("per night")));
  const grid = document.createElement("div");
  grid.className = "kpi-grid";
  grid.innerHTML = kpis.join("");
  out.push(grid);

  if (a.timeline && a.timeline.length) out.push(chartBlock(t("Sleep diary (last days)"), `<div class="scroll-x">${sleepDiarySvg(a.timeline)}</div>`, t("Each row is a day, the bar is when the baby slept.")));
  out.push(chartBlock(t("Typical day"), `<div class="scroll-x">${hourProfileSvg(a.hour_profile)}</div>`, t("Share of each clock hour the baby is usually asleep.")));

  // the first day of the window is usually cut off mid-day, and today isn't over: leave both out
  const full = a.per_day.filter((x) => x.total_min > 0 && x.date !== data.today).slice(1);
  if (full.length > 1) {
    out.push(
      chartBlock(
        t("Total sleep per day"),
        `<div class="scroll-x">${simpleLineChart(full.map((x) => ({ ts: Date.parse(x.date), y: x.total_min / 60, label: fmtShortDate(x.date) })), { zero: true, band: ref ? [ref.total_min_h, ref.total_max_h] : null, yFmt: (v) => `${Math.round(v * 10) / 10}${state.lang === "uk" ? "г" : "h"}` })}</div>`,
        ref ? t("Shaded band: typical total for the baby's age. General guidance only, not medical advice.") : ""
      )
    );
  }
  if (a.awake_windows.length > 1) {
    out.push(
      chartBlock(
        t("Awake windows"),
        `<div class="scroll-x">${simpleLineChart(a.awake_windows.map((x) => ({ ts: Date.parse(x.start), y: x.minutes, label: `${fmtShortDate(x.start.slice(0, 10))} ${clock(x.tod)}` })), { zero: true, color: "var(--ok)", band: ref ? [ref.awake_min, ref.awake_max] : null, yFmt: (v) => d(Math.round(v)) })}</div>`,
        t("Time awake between two sleeps. Shaded band: typical for the baby's age; too long a window tends to mean an overtired baby.")
      )
    );
  }
  const nights = a.nights || [];
  if (nights.length > 1) {
    const bed = nights.map((n) => ({ ts: Date.parse(n.date), y: n.bedtime_min < 720 ? n.bedtime_min + 1440 : n.bedtime_min, label: fmtShortDate(n.date) }));
    const wake = nights.map((n) => ({ ts: Date.parse(n.date) + 86400000, y: n.wake_min, label: fmtShortDate(n.date) }));
    out.push(chartBlock(t("Bedtime"), `<div class="scroll-x">${simpleLineChart(bed, { color: "var(--primary)", yFmt: (v) => clock(v) })}</div>`, t("The flatter the line, the more regular the evening routine.")));
    out.push(chartBlock(t("Wake-up time"), `<div class="scroll-x">${simpleLineChart(wake, { color: "var(--warn, #e8a33d)", yFmt: (v) => clock(v) })}</div>`));
  }
  return out;
}

// Weight, height and head WHO percentiles over time on one chart (shown on each page).
function percentileChartEl(data) {
  const gp = data.growth_percentiles || {};
  const series = [
    { key: "weight_g", label: t("Weight"), color: "var(--primary)" },
    { key: "height_cm", label: t("Height"), color: "var(--ok)" },
    { key: "head_cm", label: t("Head circumference"), color: "var(--warn)" },
  ].filter((s) => gp[s.key] && gp[s.key].length);
  if (!series.length) return null;

  const all = series.flatMap((s) => gp[s.key]);
  const dayMs = 86400000;
  const minT = Math.min(...all.map((p) => new Date(p.date).getTime()));
  const maxT = Math.max(...all.map((p) => new Date(p.date).getTime()), minT + dayMs);
  const spanDays = (maxT - minT) / dayMs;
  const h = 220;
  const padL = 34;
  const padR = 14;
  const padT = 14;
  const padB = 28;
  const w = Math.max(360, Math.round(spanDays * (spanDays <= 60 ? 12 : 5)) + padL + padR);
  const plotW = w - padL - padR;
  const plotH = h - padT - padB;
  const x = (iso) => padL + ((new Date(iso).getTime() - minT) / (maxT - minT)) * plotW;
  const y = (p) => padT + plotH - (Math.max(0, Math.min(100, p)) / 100) * plotH;

  let svg = "";
  [3, 15, 50, 85, 97].forEach((p) => {
    const mid = p === 50;
    svg += `<line x1="${padL}" x2="${w - padR}" y1="${y(p)}" y2="${y(p)}" stroke="currentColor" stroke-width="1" ${mid ? "" : 'stroke-dasharray="3 4"'} opacity="${mid ? 0.35 : 0.2}"></line>`;
    svg += `<text x="${padL - 5}" y="${y(p) + 3}" font-size="10" text-anchor="end" fill="currentColor" opacity="0.65">P${p}</text>`;
  });
  svg += `<rect x="${padL}" y="${y(85)}" width="${plotW}" height="${y(15) - y(85)}" fill="var(--ok)" opacity="0.08"></rect>`;
  series.forEach((s) => {
    const pts = gp[s.key];
    svg += `<path d="${pts.map((p, i) => `${i ? "L" : "M"}${x(p.date).toFixed(1)},${y(p.percentile).toFixed(1)}`).join(" ")}" fill="none" stroke="${s.color}" stroke-width="2.2"></path>`;
    pts.forEach((p, i) => {
      svg += `<circle cx="${x(p.date).toFixed(1)}" cy="${y(p.percentile).toFixed(1)}" r="3.2" fill="${s.color}"><title>${s.label} ${fmtShortDate(p.date)}: P${Math.round(p.percentile)}</title></circle>`;
      if (i === pts.length - 1) {
        svg += `<text x="${Math.min(x(p.date), w - padR - 14).toFixed(1)}" y="${(y(p.percentile) - 8).toFixed(1)}" font-size="10" font-weight="600" text-anchor="middle" fill="${s.color}">P${Math.round(p.percentile)}</text>`;
      }
    });
  });
  const ticks = Math.min(6, Math.max(1, Math.round(spanDays / 7)));
  for (let i = 0; i <= ticks; i++) {
    const tm = new Date(minT + ((maxT - minT) * i) / ticks);
    const iso = tm.toISOString().slice(0, 10);
    svg += `<text x="${x(iso).toFixed(1)}" y="${h - 8}" font-size="10" text-anchor="middle" fill="currentColor" opacity="0.6">${fmtShortDate(iso)}</text>`;
  }

  const el = document.createElement("div");
  el.className = "chart-block";
  el.innerHTML = `<h3>${t("Growth percentile (WHO)")}</h3>
    <div class="chart-legend">${series.map((s) => `<span><i class="dot" style="background:${s.color}"></i>${s.label}</span>`).join("")}</div>
    <svg viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" style="color:inherit">${svg}</svg>
    <div class="chart-ref-note">${t("Where the baby sits among peers of the same age and sex; P50 is average, the shaded band is P15-P85.")}</div>`;
  return el;
}

async function loadStats(explicitKey) {
  const s = state.stats;
  if (explicitKey) s.key = explicitKey;
  if (!s.key || !choreType(s.key)) s.key = state.choreTypes[0]?.key;
  if (!s.key) return;
  renderStatsControls();

  const ct = choreType(s.key);
  const query = `${s.days === "all" ? "all_time=true" : `days=${s.days}`}&forecast_days=${s.forecast}`;
  const requestToken = (state.statsRequestToken = (state.statsRequestToken || 0) + 1);
  const notice = document.getElementById("stats-notice");
  const insights = document.getElementById("stats-insights");
  const ahead = document.getElementById("stats-ahead");
  const charts = document.getElementById("stats-charts");
  charts.innerHTML = `<p class="muted-note">${t("Loading…")}</p>`;
  $("food-box").innerHTML = "";

  const data = await api(`/api/stats/${s.key}?${query}`);
  if (requestToken !== state.statsRequestToken) return; // a newer request superseded this one

  // --- notices: what would unlock more information ---
  const notes = [];
  if (data.has_guidance && data.age_days == null) {
    notes.push(t("Set the baby's birth date in Settings to see healthy ranges and forecasts."));
  } else if (!data.sex && Object.keys(data.latest || {}).some((n) => hasRef(data, n))) {
    notes.push(t("Set the baby's sex in Settings for a tighter growth range and the exact WHO percentile."));
  }
  if (data.paused_since) notes.push(fill("Paused. The period shown ends with the last entry, on {day}.", { day: fmtShortDate(data.paused_since) }));
  notice.innerHTML = notes.map((n) => `<div class="stats-notice">${n}</div>`).join("");

  const names = metricNames(ct, data);
  const metrics = names
    .map((n) => ({ name: n, meta: metricMeta(ct, n) }))
    .map((m) => ({ ...m, sum: metricSummary(data, m.name, m.meta), ref: hasRef(data, m.name) }));
  // metrics with a healthy range first - they're the informative ones
  metrics.sort((a, b) => Number(b.ref) - Number(a.ref));

  // --- at a glance ---
  const cards = metrics.filter((m) => m.sum && (m.ref || m.sum.kind === "avg")).map(insightCardHtml);
  const evLine = `<div class="insight-summary">${data.total_events} ${t("events")}${data.avg_interval_minutes ? ` · ${t("avg interval")} ${(data.avg_interval_minutes / 60).toFixed(1)}h` : ""}</div>`;
  insights.innerHTML = `${evLine}${cards.length ? `<div class="insight-grid">${cards.join("")}</div>` : ""}`;

  // --- healthy ranges ahead ---
  ahead.innerHTML = Number(s.forecast) > 0 ? aheadTableHtml(data, ct, metrics) : "";

  // --- charts ---
  charts.innerHTML = "";
  let drawn = 0;
  metrics.forEach((m) => {
    const points = data.days.map((d) => ({
      date: d.date,
      value: m.name === "count" ? d.count : d[m.name],
      refMin: d[`${m.name}_ref_min`],
      refMax: d[`${m.name}_ref_max`],
      refMid: d[`${m.name}_ref_mid`],
      partial: d.partial,
      future: d.future,
      age_days: d.age_days,
    }));
    const forecast = (data.forecast && data.forecast[m.name]) || [];
    // skip metrics with nothing to show (e.g. an all-empty optional field)
    // ("events per day" is all zeros when nothing was logged - not worth a chart)
    const hasValues = m.name === "count" ? data.total_events > 0 : points.some((p) => p.value != null);
    if (!hasValues && !points.some((p) => p.refMin != null) && !forecast.length) return;
    if (!hasValues && data.total_events === 0 && m.name === "count") return;
    const el = buildChart({
      meta: m.meta,
      points,
      forecast,
      today: data.today,
      refSource: data.references && data.references[m.name],
    });
    if (el) {
      charts.appendChild(el);
      drawn++;
    }
  });

  if (s.key === "sleep") {
    sleepAnalysisBlocks(data).forEach((el) => {
      charts.appendChild(el);
      drawn++;
    });
  }

  const pctChart = percentileChartEl(data);
  if (pctChart) {
    charts.insertBefore(pctChart, charts.firstChild);
    drawn++;
  }

  if (data.growth_rate && data.growth_rate.length) {
    const points = data.growth_rate.map((r) => ({ date: r.date, value: r.g_per_day, refMin: r.ref_min, refMax: r.ref_max }));
    const src = data.growth_rate.find((r) => r.ref_source_label);
    const meta = {
      name: "g_per_day", label: t("Weight gain (g/day, between weigh-ins)"), unit: "", scale: 1, zeroBased: false, last: false,
      fmt: (v) => `${round1(v)} g/day`,
      axisFmt: (v) => `${round1(v)}`,
      range: (a, b) => `${round1(a)}–${round1(b)} g/day`,
    };
    const el = buildChart({
      title: meta.label,
      meta,
      points,
      today: data.today,
      refSource: src ? { source_label: src.ref_source_label, source_url: src.ref_source_url } : null,
    });
    if (el) {
      charts.appendChild(el);
      drawn++;
    }
  }
  if (!drawn) charts.innerHTML = `<p class="muted-note">${t("No data for this period.")}</p>`;

  const calc = document.getElementById("calculator-box");
  if (s.key === "feeding") {
    showFoodStats(() => requestToken === state.statsRequestToken);
    loadFeedingCalculator();
    calc.classList.remove("hidden");
  } else {
    calc.classList.add("hidden");
  }
}

// ---------- feeding calculator ----------

async function loadFeedingCalculator(overrides = {}) {
  const box = document.getElementById("calculator-box");
  const params = new URLSearchParams();
  if (overrides.age_days != null && overrides.age_days !== "") params.set("age_days", overrides.age_days);
  if (overrides.weight_g != null && overrides.weight_g !== "") params.set("weight_g", overrides.weight_g);

  let data;
  try {
    data = await api(`/api/calculators/feeding${params.toString() ? "?" + params.toString() : ""}`);
  } catch (err) {
    box.innerHTML = `<div class="chart-block"><h3>🍽️ ${t("Feeding calculator")}</h3><p style="color:var(--muted)">${t("Set a birth date in Settings to use the calculator, or enter an age below.")}</p>
      <div class="row"><label>${t("Age (days)")} <input type="number" min="0" id="calc-age" style="width:80px"></label>
      <button class="btn secondary" id="calc-recalc">${t("Calculate")}</button></div></div>`;
    document.getElementById("calc-recalc").addEventListener("click", () => {
      loadFeedingCalculator({ age_days: document.getElementById("calc-age").value });
    });
    return;
  }

  const formula = data.formula_weight_based;
  box.innerHTML = `
    <div class="chart-block">
      <h3>🍽️ ${t("Feeding calculator")}</h3>
      <div class="row calc-inputs">
        <label>${t("Age (days)")} <input type="number" min="0" id="calc-age" value="${data.age_days ?? ""}" style="width:80px"></label>
        <label>${t("Weight (g)")} <input type="number" min="0" id="calc-weight" value="${data.weight_g ?? ""}" style="width:90px"></label>
        <button class="btn secondary" id="calc-recalc">${t("Recalculate")}</button>
      </div>
      <div class="stats-summary">
        <div class="stat-box"><div class="num">${data.per_feed_ml.min}–${data.per_feed_ml.max}<span class="unit">ml</span></div><div class="lbl">${t("per feed")}</div></div>
        <div class="stat-box"><div class="num">${data.per_day_ml.min}–${data.per_day_ml.max}<span class="unit">ml</span></div><div class="lbl">${t("per day")}</div></div>
        <div class="stat-box"><div class="num">${data.feeds_per_day.min}–${data.feeds_per_day.max}</div><div class="lbl">${t("feeds/day")}</div></div>
        <div class="stat-box"><div class="num">${data.interval_hours.min}–${data.interval_hours.max}h</div><div class="lbl">${t("suggested interval")}</div></div>
      </div>
      ${
        formula
          ? `<div class="chart-ref-note">${t("Formula (weight-based rule)")}: ~${formula.per_day_ml}ml/${t("day")} (~${formula.per_feed_ml}ml/${t("feed")}) &middot; ${formula.basis}</div>`
          : ""
      }
      ${data.note ? `<div class="chart-ref-note">${data.note}</div>` : ""}
      <div class="chart-ref-note">${t("Sources:")} ${data.sources.map((s) => `<a href="${s.url}" target="_blank" rel="noopener">${s.label}</a>`).join(" &middot; ")}. ${t("General guidance only, not medical advice - every baby is different.")}</div>
    </div>`;
  document.getElementById("calc-recalc").addEventListener("click", () => {
    loadFeedingCalculator({
      age_days: document.getElementById("calc-age").value,
      weight_g: document.getElementById("calc-weight").value,
    });
  });
}

// ---------- children ----------

Object.assign(I18N.uk, {
  "Child": "Дитина",
  "Unnamed child": "Дитина без імені",
  "+ Add another child": "+ Додати ще одну дитину",
  "Remove": "Прибрати",
  "Each child has their own diary, milestones, health records and reminders. Pumping, people and logins are shared.":
    "У кожної дитини свій щоденник, досягнення, записи про здоров'я й нагадування. Зціджування, люди та входи – спільні.",
  "shared by all children": "спільне для всіх дітей",
  "This child already has records, so it can't be removed": "У цієї дитини вже є записи, тож її не можна прибрати",
  "💊 Medicines with a reminder": "💊 Ліки з нагадуванням",
  "💉 Vaccinations, the evening before": "💉 Щеплення, ввечері напередодні",
  "🩺 Doctor's visits, the evening before and 2 hours ahead": "🩺 Візити до лікаря, ввечері напередодні та за 2 години",
  "💭 A memory from this day in earlier years": "💭 Спогад про цей день у минулі роки",
  "🎄 First holidays and your traditions, a week ahead": "🎄 Перші свята й ваші традиції, за тиждень",
  "📊 The week in numbers, Mondays at 9:00": "📊 Тиждень у цифрах, щопонеділка о 9:00",
  "The time is in the future": "Час у майбутньому",
  "The end is before the start": "Кінець раніше за початок",
});

const CHILD_KEY = "mc_child";

// Which child: named in the link (a notification), else the last one chosen
// on this device, else the first.
async function loadChildren() {
  state.children = await api("/api/children");
  const url = new URL(location.href);
  const find = (id) => state.children.find((c) => String(c.id) === id);
  state.child = find(url.searchParams.get("child")) || find(localStorage.getItem(CHILD_KEY)) || state.children[0];
  localStorage.setItem(CHILD_KEY, state.child.id);
  if (url.searchParams.has("child")) {
    url.searchParams.delete("child");
    history.replaceState(null, "", url);
  }
  renderChildSwitch();
  showChildPhoto();
}

// A fresh page for the other child: nothing on it can belong to the first.
function switchChild(id, hash = location.hash) {
  if (typeof draft !== "undefined" && draft?.dirty && !confirm(t("Discard what you wrote?"))) return;
  if (typeof draft !== "undefined") closeDraftUploads();
  localStorage.setItem(CHILD_KEY, id);
  location.hash = hash;
  location.reload();
}

const childName = (c) => c.name || t("Unnamed child");
const childOptions = (current) => state.children.map((c) => `<option value="${c.id}" ${c.id === current ? "selected" : ""}>${esc(childName(c))}</option>`).join("");

function renderChildSwitch() {
  const sel = document.getElementById("child-switch");
  sel.classList.toggle("hidden", state.children.length < 2);
  sel.setAttribute("aria-label", t("Child"));
  sel.innerHTML = childOptions(state.child.id);
  sel.onchange = () => {
    switchChild(sel.value);
    sel.value = state.child.id; // stays if the switch was called off
  };
}

// A notification was tapped while the app is open (see sw.js).
navigator.serviceWorker?.addEventListener("message", (e) => {
  if (e.data?.type !== "open" || !state.child) return;
  const url = new URL(e.data.url, location.origin);
  const id = url.searchParams.get("child");
  if (id && id !== String(state.child.id)) switchChild(id, url.hash);
  else showTab(url.hash.slice(1) || "dashboard");
});

async function addChild() {
  const form = document.getElementById("add-child-form");
  const f = form.elements;
  try {
    const c = await api("/api/children", {
      method: "POST",
      body: JSON.stringify({ name: f.name.value, birth_date: f.birth_date.value || null, sex: f.sex.value || null, country: state.child.country }),
    });
    switchChild(c.id);
  } catch (err) {
    toast("Error: " + err.message);
  }
}

async function removeChild() {
  if (!confirm(`${t("Remove")} "${childName(state.child)}"?`)) return;
  try {
    await api(`/api/children/${state.child.id}`, { method: "DELETE" });
    switchChild(state.children.find((c) => c.id !== state.child.id).id);
  } catch (err) {
    toast("Error: " + err.message);
  }
}

// ---------- profile ----------

function detectedTimezone() {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  } catch (err) {
    return "UTC";
  }
}

// Silently keep the profile's timezone in sync with the browser/device -
// no manual entry needed. Safe to call often; it's a no-op once they match.
async function syncTimezone(profile) {
  const detected = detectedTimezone();
  // a grandparent abroad must not move the day boundaries
  if (!canEdit() || !detected || detected === profile.timezone) return profile;
  try {
    return await api("/api/profile", {
      method: "PUT",
      body: JSON.stringify({ timezone: detected }),
    });
  } catch (err) {
    return profile;
  }
}

async function loadProfile() {
  let p = await api("/api/profile");
  p = await syncTimezone(p);
  state.profile = p;
  const box = document.getElementById("profile-box");
  box.innerHTML = `
    <div class="settings-row profile-row">
      <div><strong>👶 ${state.children.length > 1 ? esc(childName(state.child)) : t("Baby profile")}</strong>${p.age_days != null ? ` <span class="age-pill">${p.age_days} ${t("days old")}</span>` : ""}</div>
      <div class="row">
        <label>${t("Name")} <input type="text" id="profile-name" style="width:120px" value="${esc(p.name || "")}"></label>
        <label>${t("Birth date")} <input type="date" id="profile-birthdate" value="${p.birth_date || ""}"></label>
        <label>${t("Hour of birth")} <input type="time" id="profile-birthtime" value="${p.birth_time || ""}"></label>
        <label>${t("Birth weight (g)")} <input type="number" min="0" id="profile-birthweight" style="width:100px" value="${p.birth_weight_g ?? ""}"></label>
        <label>${t("Length at birth (cm)")} <input type="number" min="0" max="100" step="0.1" id="profile-birthlength" style="width:100px" value="${p.birth_length_cm ?? ""}"></label>
        <label title="${t("Picks the exact WHO growth curves; if not set, the healthy range spans both.")}">${t("Sex")}
          <select id="profile-sex" style="width:130px">
            <option value="">${t("Not specified")}</option>
            <option value="girl" ${p.sex === "girl" ? "selected" : ""}>${t("Girl")}</option>
            <option value="boy" ${p.sex === "boy" ? "selected" : ""}>${t("Boy")}</option>
          </select>
        </label>
        <label>${t("Timezone")} <span class="readonly-value" title="${t("Auto-detected from your device")}">${esc(p.timezone)} 🌐</span></label>
        <button class="btn secondary" id="save-profile-btn">${t("Save")}</button>
        ${state.children.length > 1 ? `<button type="button" class="link-btn" id="remove-child-btn">${t("Remove")}</button>` : ""}
      </div>
    </div>
    <details class="add-child"><summary>${t("+ Add another child")}</summary>
      <form id="add-child-form" class="account-form">
        <label>${t("Name")} <input type="text" name="name" maxlength="64" required></label>
        <label>${t("Birth date")} <input type="date" name="birth_date"></label>
        <label>${t("Sex")} <select name="sex"><option value="">${t("Not specified")}</option><option value="girl">${t("Girl")}</option><option value="boy">${t("Boy")}</option></select></label>
        <button type="submit" class="btn">${t("Add")}</button>
      </form>
      <div class="push-note">${t("Each child has their own diary, milestones, health records and reminders. Pumping, people and logins are shared.")}</div>
    </details>`;
  document.getElementById("add-child-form").onsubmit = (e) => {
    e.preventDefault();
    addChild();
  };
  document.getElementById("remove-child-btn")?.addEventListener("click", removeChild);
  document.getElementById("save-profile-btn").addEventListener("click", async () => {
    try {
      const bw = document.getElementById("profile-birthweight").value;
      await api("/api/profile", {
        method: "PUT",
        body: JSON.stringify({
          name: document.getElementById("profile-name").value || null,
          birth_date: document.getElementById("profile-birthdate").value || null,
          birth_time: document.getElementById("profile-birthtime").value || null,
          birth_weight_g: bw === "" ? null : Number(bw),
          birth_length_cm: Number(document.getElementById("profile-birthlength").value) || null,
          sex: document.getElementById("profile-sex").value || null,
        }),
      });
      toast("Saved");
      await loadChildren();
      await loadProfile();
      loadHealth(); // the calendar follows the birth date
      fetchMoments();
    } catch (err) {
      toast("Error: " + err.message);
    }
  });
}

// ---------- chore type manager (add/edit/delete/reorder/enable) ----------

const FIELD_TYPES = ["text", "number", "boolean", "select", "textarea"];

async function moveChoreType(types, index, dir) {
  const newIndex = index + dir;
  if (newIndex < 0 || newIndex >= types.length) return;
  const keys = types.map((t) => t.key);
  [keys[index], keys[newIndex]] = [keys[newIndex], keys[index]];
  keys.push(...state.allTypes.map((ct) => ct.key).filter((k) => !keys.includes(k))); // the paused ones after them
  await api("/api/chore-types/reorder", { method: "POST", body: JSON.stringify({ keys }) });
  await loadChoreTypes();
  loadChoreTypesManager();
  loadDashboard();
}

function fieldBuilderRowHtml(f) {
  const field = f || { name: "", label: "", type: "number", unit: "", numeric_stat: false, options: [] };
  const optionsStr = (field.options || []).map((o) => `${o.value}:${o.label}`).join(", ");
  return `<div class="field-builder-row">
    <input type="text" class="cf-name" placeholder="field_name" value="${esc(field.name)}">
    <input type="text" class="cf-label" placeholder="Label" value="${esc(field.label)}">
    <select class="cf-type">
      ${FIELD_TYPES.map((t) => `<option value="${t}" ${t === field.type ? "selected" : ""}>${t}</option>`).join("")}
    </select>
    <input type="text" class="cf-unit" placeholder="unit" value="${esc(field.unit || "")}" style="width:70px">
    <label class="cf-numeric"><input type="checkbox" class="cf-numeric-input" ${field.numeric_stat ? "checked" : ""}> track in stats</label>
    <input type="text" class="cf-options" placeholder="options: value:Label, value2:Label2" value="${esc(optionsStr)}">
    <button type="button" class="icon-btn cf-remove">${icon("close")}</button>
  </div>`;
}

function openChoreTypeBuilder(existing) {
  const isCustomEdit = existing && !existing.is_builtin;
  const isBuiltinEdit = existing && existing.is_builtin;
  document.getElementById("ct-modal-title").textContent = existing ? `Edit ${existing.label}` : "Add chore type";
  const form = document.getElementById("ct-modal-form");

  if (isBuiltinEdit) {
    // built-ins only allow renaming/re-iconing from here; their fields and
    // behavior are code-defined
    const entriesField = existing.fields.find((f) => f.type === "entries");
    form.innerHTML = `
      <div class="field"><label>Label</label><input type="text" id="ct-label" value="${esc(existing.label)}" required></div>
      <div class="field"><label>Icon (emoji)</label><input type="text" id="ct-icon" value="${esc(existing.icon)}" required></div>
      ${entriesField ? `<div class="field"><label>Quick actions</label><div id="qa-section"></div></div>` : ""}
      <div class="form-actions">
        <button type="button" id="ct-cancel-btn" class="btn secondary">Cancel</button>
        <button type="submit" class="btn">Save</button>
      </div>`;
    if (entriesField) renderQuickActionsSection(existing, entriesField);
    form.onsubmit = async (e) => {
      e.preventDefault();
      await api(`/api/chore-types/${existing.key}/meta`, {
        method: "PUT",
        body: JSON.stringify({
          label_override: document.getElementById("ct-label").value,
          icon_override: document.getElementById("ct-icon").value,
        }),
      });
      toast("Saved");
      closeChoreTypeModal();
      await loadChoreTypes();
      loadChoreTypesManager();
      loadDashboard();
    };
  } else {
    const fieldsRowsHtml = (existing ? existing.fields.filter((f) => !f.computed && FIELD_TYPES.includes(f.type)) : [null]).map(fieldBuilderRowHtml).join("");
    form.innerHTML = `
      <div class="field"><label>Label</label><input type="text" id="ct-label" value="${esc(existing ? existing.label : "")}" required></div>
      <div class="field"><label>Icon (emoji)</label><input type="text" id="ct-icon" value="${esc(existing ? existing.icon : "🍼")}" required></div>
      ${!isCustomEdit ? `<div class="field"><label>Key (no spaces, used internally)</label><input type="text" id="ct-key" placeholder="e.g. tummy_time" required></div>` : ""}
      <div class="field"><label>${t("Reminder schedule")}</label><div id="ct-sched">${scheduleEditorHtml()}</div></div>
      <div class="field"><label class="switch-label"><input type="checkbox" id="ct-startend" ${existing && existing.has_start_end ? "checked" : ""}> ${t("Has a start and an end (tracks duration, like sleep)")}</label></div>
      <div class="field">
        <label>Fields</label>
        <div id="ct-fields-rows">${fieldsRowsHtml}</div>
        <button type="button" class="btn secondary" id="ct-add-field-btn">+ Add field</button>
      </div>
      <div class="form-actions">
        <button type="button" id="ct-cancel-btn" class="btn secondary">Cancel</button>
        <button type="submit" class="btn">Save</button>
      </div>`;

    const rowsBox = document.getElementById("ct-fields-rows");
    function attachRemove(rowEl) {
      rowEl.querySelector(".cf-remove").addEventListener("click", () => rowEl.remove());
    }
    rowsBox.querySelectorAll(".field-builder-row").forEach(attachRemove);
    const schedEditor = mountScheduleEditor(document.getElementById("ct-sched"), existing ? existing.schedule : { mode: "off" });

    // start from one of the built-in types: copies its simple fields, icon and schedule
    if (!existing) {
      const presetBox = document.createElement("div");
      presetBox.className = "field";
      presetBox.innerHTML = `<label>${t("Start from a preset")}</label>
        <select id="ct-preset"><option value="">${t("Blank")}</option>${state.choreTypes
          .filter((c) => c.is_builtin)
          .map((c) => `<option value="${c.key}">${c.icon} ${t(c.label)}</option>`)
          .join("")}</select>`;
      form.insertBefore(presetBox, form.firstChild);
      presetBox.querySelector("select").addEventListener("change", (e) => {
        const p = choreType(e.target.value);
        if (!p) return;
        document.getElementById("ct-label").value = t(p.label);
        document.getElementById("ct-icon").value = p.icon;
        document.getElementById("ct-key").value = `${p.key}_copy`;
        document.getElementById("ct-startend").checked = !!p.has_start_end;
        rowsBox.innerHTML = p.fields
          .filter((f) => !f.computed && FIELD_TYPES.includes(f.type))
          .map((f) => fieldBuilderRowHtml(f))
          .join("");
        rowsBox.querySelectorAll(".field-builder-row").forEach(attachRemove);
        document.getElementById("ct-sched").innerHTML = scheduleEditorHtml();
        Object.assign(schedEditor, mountScheduleEditor(document.getElementById("ct-sched"), p.schedule));
      });
    }
    document.getElementById("ct-add-field-btn").addEventListener("click", () => {
      const wrapper = document.createElement("div");
      wrapper.innerHTML = fieldBuilderRowHtml(null);
      const rowEl = wrapper.firstElementChild;
      rowsBox.appendChild(rowEl);
      attachRemove(rowEl);
    });

    form.onsubmit = async (e) => {
      e.preventDefault();
      const fields = Array.from(rowsBox.querySelectorAll(".field-builder-row"))
        .map((row) => {
          const name = row.querySelector(".cf-name").value.trim();
          if (!name) return null;
          const type = row.querySelector(".cf-type").value;
          const optionsStr = row.querySelector(".cf-options").value.trim();
          const options =
            type === "select" && optionsStr
              ? optionsStr.split(",").map((pair) => {
                  const [value, label] = pair.split(":").map((s) => s.trim());
                  return { value, label: label || value };
                })
              : null;
          return {
            name,
            label: row.querySelector(".cf-label").value.trim() || name,
            type,
            unit: row.querySelector(".cf-unit").value.trim() || null,
            numeric_stat: row.querySelector(".cf-numeric-input").checked,
            options,
          };
        })
        .filter(Boolean);

      const schedule = schedEditor.get();
      if (!schedule) {
        toast(t("Error: ") + t("Fill in the interval or add at least one time"));
        return;
      }
      const body = {
        label: document.getElementById("ct-label").value,
        icon: document.getElementById("ct-icon").value,
        fields,
        interval_minutes: schedule.mode === "interval" ? schedule.interval_minutes : null,
        has_start_end: document.getElementById("ct-startend").checked,
      };

      try {
        let savedKey;
        if (isCustomEdit) {
          savedKey = existing.key;
          await api(`/api/chore-types/${existing.key}/definition`, { method: "PUT", body: JSON.stringify(body) });
        } else {
          savedKey = document.getElementById("ct-key").value.trim().toLowerCase().replace(/[^a-z0-9_]/g, "_");
          await api("/api/chore-types", { method: "POST", body: JSON.stringify({ key: savedKey, ...body }) });
        }
        await api(`/api/chore-types/${savedKey}/schedule`, { method: "PUT", body: JSON.stringify(schedule) });
        toast("Saved");
        closeChoreTypeModal();
        await loadChoreTypes();
        loadChoreTypesManager();
        loadDashboard();
      } catch (err) {
        toast("Error: " + err.message);
      }
    };
  }

  document.getElementById("ct-cancel-btn").addEventListener("click", closeChoreTypeModal);
  document.getElementById("ct-modal-backdrop").classList.remove("hidden");
}

function closeChoreTypeModal() {
  document.getElementById("ct-modal-backdrop").classList.add("hidden");
}

// Manage configured (DB-backed) quick actions for an entries-based chore
// type, e.g. "Formula +10ml" - increments/sets a field on the last
// matching entry of the open session, or starts one. Lives inside the
// chore-type edit modal, saves immediately per-action (not tied to the
// modal's own Save button).
async function renderQuickActionsSection(ct, entriesField) {
  const box = document.getElementById("qa-section");
  if (!box) return;
  const matchField = entriesField.entry_fields.find((f) => f.type === "select");
  const numericFields = entriesField.entry_fields.filter((f) => f.type === "number");
  const configured = (ct.quick_actions || []).filter((qa) => qa.id != null);

  const listHtml = configured.length
    ? configured
        .map(
          (qa) => `<div class="qa-row" data-id="${qa.id}">
            <span class="qa-label">${esc(qa.label)}</span>
            <button type="button" class="icon-btn qa-delete-btn" data-id="${qa.id}">${icon("trash")}</button>
          </div>`
        )
        .join("")
    : '<p class="muted-note">No quick actions yet.</p>';

  box.innerHTML = `
    <div class="qa-list">${listHtml}</div>
    ${
      matchField && numericFields.length
        ? `<button type="button" class="btn secondary" id="qa-add-toggle-btn">+ Add quick action</button>
           <div id="qa-add-form" class="qa-add-form hidden">
             <input type="text" id="qa-new-label" placeholder="Label, e.g. Formula +10ml">
             <select id="qa-new-match">
               ${matchField.options.map((o) => `<option value="${esc(o.value)}">${esc(o.label)}</option>`).join("")}
             </select>
             <select id="qa-new-target">
               ${numericFields.map((f) => `<option value="${f.name}">${f.label}${f.unit ? ` (${f.unit})` : ""}</option>`).join("")}
             </select>
             <select id="qa-new-mode">
               <option value="increment">Increment by</option>
               <option value="absolute">Set to</option>
             </select>
             <input type="number" id="qa-new-value" placeholder="Value" step="any">
             <button type="button" class="btn" id="qa-new-save-btn">Add</button>
           </div>`
        : ""
    }
  `;

  box.querySelectorAll(".qa-delete-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await api(`/api/chore-types/${ct.key}/quick-actions/${btn.dataset.id}`, { method: "DELETE" });
      await loadChoreTypes();
      const refreshed = choreType(ct.key);
      renderQuickActionsSection(refreshed, entriesField);
      loadDashboard();
    });
  });

  const toggleBtn = document.getElementById("qa-add-toggle-btn");
  if (toggleBtn) {
    toggleBtn.addEventListener("click", () => {
      document.getElementById("qa-add-form").classList.toggle("hidden");
    });
    document.getElementById("qa-new-save-btn").addEventListener("click", async () => {
      const label = document.getElementById("qa-new-label").value.trim();
      const value = document.getElementById("qa-new-value").value;
      if (!label || value === "") {
        toast("Label and value are required");
        return;
      }
      try {
        await api(`/api/chore-types/${ct.key}/quick-actions`, {
          method: "POST",
          body: JSON.stringify({
            label,
            mode: document.getElementById("qa-new-mode").value,
            match_field: matchField.name,
            match_value: document.getElementById("qa-new-match").value,
            target_field: document.getElementById("qa-new-target").value,
            value: Number(value),
          }),
        });
        toast("Quick action added");
        await loadChoreTypes();
        const refreshed = choreType(ct.key);
        renderQuickActionsSection(refreshed, entriesField);
        loadDashboard();
      } catch (err) {
        toast("Error: " + err.message);
      }
    });
  }
}

document.getElementById("add-chore-type-btn").addEventListener("click", () => openChoreTypeBuilder(null));
document.getElementById("ct-modal-close").addEventListener("click", closeChoreTypeModal);
document.getElementById("ct-modal-backdrop").addEventListener("click", (e) => {
  if (e.target.id === "ct-modal-backdrop") closeChoreTypeModal();
});

// ---------- push notifications ----------
//
// Subscription is per device/browser; the server keeps which chore types
// each device has muted. `state.push` mirrors the server's record for this
// device: {subscribed, muted_types, endpoint} (null until loaded).

function pushSupported() {
  return "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
}

// Why push can't work here, as a user-facing hint (null if it can).
function pushUnsupportedReason() {
  if (pushSupported()) return null;
  if (!window.isSecureContext) return "Push notifications need HTTPS (or localhost).";
  if (/iphone|ipad|ipod/i.test(navigator.userAgent)) {
    return "On iPhone/iPad, add this app to your Home Screen first, then open it from there.";
  }
  return "This browser doesn't support push notifications.";
}

function urlB64ToBytes(b64) {
  const pad = "=".repeat((4 - (b64.length % 4)) % 4);
  const raw = atob((b64 + pad).replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from(raw, (c) => c.charCodeAt(0));
}

function sameBytes(a, b) {
  if (!a || a.byteLength !== b.byteLength) return false;
  const x = new Uint8Array(a);
  return x.every((v, i) => v === b[i]);
}

async function browserPushSubscription() {
  const reg = await navigator.serviceWorker.ready;
  return reg.pushManager.getSubscription();
}

async function registerPushWithServer(sub) {
  const json = sub.toJSON();
  const res = await api("/api/push/subscribe", {
    method: "POST",
    body: JSON.stringify({ endpoint: json.endpoint, keys: json.keys, lang: state.lang }),
  });
  state.push = { ...res, endpoint: json.endpoint };
}

// Reads this device's push status. If the browser is still subscribed but
// the server has forgotten it (e.g. the DB was reset), quietly re-register.
async function loadPushState() {
  state.push = null;
  if (!pushSupported() || Notification.permission !== "granted") return;
  try {
    const sub = await browserPushSubscription();
    if (!sub) return;
    const res = await api("/api/push/state", { method: "POST", body: JSON.stringify({ endpoint: sub.endpoint }) });
    if (res.subscribed) state.push = { ...res, endpoint: sub.endpoint };
    else await registerPushWithServer(sub);
  } catch (err) {
    state.push = null;
  }
}

async function enablePush() {
  const permission = await Notification.requestPermission();
  if (permission !== "granted") {
    toast(t("Notifications were not allowed"));
    return;
  }
  const { public_key } = await api("/api/push/config");
  const key = urlB64ToBytes(public_key);
  const reg = await navigator.serviceWorker.ready;
  let sub = await reg.pushManager.getSubscription();
  // a subscription made against a different server key (fresh database)
  // can't be reused - the browser refuses a mismatched key
  if (sub && !sameBytes(sub.options.applicationServerKey, key)) {
    await sub.unsubscribe();
    sub = null;
  }
  if (!sub) sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key });
  await registerPushWithServer(sub);
}

async function disablePush() {
  const sub = await browserPushSubscription();
  if (sub) {
    await api("/api/push/unsubscribe", { method: "POST", body: JSON.stringify({ endpoint: sub.endpoint }) });
    await sub.unsubscribe();
  }
  state.push = null;
}

// Keep the notification text language in step with the UI language.
function syncPushLang() {
  if (!state.push || !state.push.subscribed) return;
  api("/api/push/preferences", {
    method: "PUT",
    body: JSON.stringify({ endpoint: state.push.endpoint, lang: state.lang }),
  }).catch(() => {});
}

// What the server says about delivery: is the checker alive, what's scheduled
// and when, and the latest sends/receipts. Best-effort - Settings works
// without it.
async function loadPushStatus() {
  try {
    state.pushStatus = await api("/api/push/status");
  } catch (err) {
    state.pushStatus = null;
  }
}

// English has no dictionary (the source strings *are* English), so these
// prefixed Ukrainian keys need their English text spelled out here.
const PUSH_LOG_EN = {
  sent: "sent",
  resend: "re-sent (no receipt yet)",
  retry: "retried",
  received: "received on device",
  error: "failed",
  gone: "device removed",
  test: "test sent",
  "test-scheduled": "test scheduled",
  resubscribed: "subscription renewed",
};

function tp(key, en) {
  return state.lang === "uk" ? t(key) : en;
}

function pushLogLine(e) {
  const ct = e.key && choreType(e.key);
  const what = ct ? `${esc(ct.icon)} ` : e.key && e.key.startsWith("health") ? "🩺 " : { memories: "💭 ", weekly_summary: "📊 ", monthly_summary: "📅 ", special_days: "🎄 ", "on:likely_sleep": "😴 ", "on:likely_feeding": "🍼 ", likely_sleep: "😴 ", likely_feeding: "🍼 " }[e.key] || "";
  const kind = tp(`push log: ${e.kind}`, PUSH_LOG_EN[e.kind] || e.kind);
  const detail = e.detail && !/^due /.test(e.detail) ? ` (${esc(e.detail)})` : "";
  return `<div class="push-log-row ${e.kind === "error" || e.kind === "gone" ? "bad" : e.kind === "received" ? "good" : ""}">
      <span class="push-log-time">${fmtClockTime(e.t)}</span> ${what}${kind}${detail}</div>`;
}

// what the health section sends, apart from the chores below
const HEALTH_PUSH = [
  ["health_medicine", "💊 Medicines with a reminder"],
  ["health_vaccine", "💉 Vaccinations, the evening before"],
  ["health_appointment", "🩺 Doctor's visits, the evening before and 2 hours ahead"],
  ["memories", "💭 A memory from this day in earlier years"],
  ["special_days", "🎄 First holidays and your traditions, a week ahead"],
  ["weekly_summary", "📊 The week in numbers, Mondays at 9:00"],
  ["monthly_summary", "📅 The month: what was new, totals and the best photos, on the 1st at 9:30"],
];

// off until asked for; kept in the same list as "on:<name>"
const WANTED_PUSH = [
  ["on:likely_sleep", "😴 Likely next sleep, 15 minutes before"],
  ["on:likely_feeding", "🍼 Likely next feeding, 15 minutes before"],
];

async function savePushMuted(keys) {
  const res = await api("/api/push/preferences", {
    method: "PUT",
    body: JSON.stringify({ endpoint: state.push.endpoint, muted_types: keys }),
  });
  state.push = { ...res, endpoint: state.push.endpoint };
  toast("Saved");
}

function renderPushBox() {
  const box = document.getElementById("push-box");
  // the box is rebuilt on every status refresh - don't collapse a log being read
  const logWasOpen = !!(box.querySelector(".push-log") && box.querySelector(".push-log").open);
  const reason = pushUnsupportedReason();
  let inner;
  if (reason) {
    inner = `<div class="push-note">${t(reason)}</div>`;
  } else if (Notification.permission === "denied") {
    inner = `<div class="push-note">${t("Notifications are blocked for this site - allow them in your browser's site settings.")}</div>`;
  } else if (state.push && state.push.subscribed) {
    const ps = state.pushStatus;
    let health = "";
    if (ps) {
      health = ps.loop.running
        ? `<div class="push-health ok">✅ ${t("Server checks every {n} s - last check {s} s ago").replace("{n}", ps.loop.check_every_seconds).replace("{s}", ps.loop.seconds_since_check ?? "?")}</div>`
        : `<div class="push-health bad">⚠ ${t("Server check is not running - see the server log")}${ps.loop.last_error ? `: ${esc(ps.loop.last_error)}` : ""}</div>`;
    }
    const log = ps && ps.recent.length
      ? `<details class="push-log"><summary>${t("Delivery log")}</summary>${ps.recent.slice(0, 8).map(pushLogLine).join("")}</details>`
      : "";
    inner = `
      <div class="push-status">✅ ${t("Enabled on this device")}</div>
      ${health}
      <div class="row">
        <button type="button" class="btn secondary" id="push-test-btn">${t("Send test")}</button>
        <button type="button" class="btn secondary" id="push-test-later-btn">${t("Test in 1 min")}</button>
        <button type="button" class="btn secondary" id="push-disable-btn">${t("Disable")}</button>
      </div>
      <div class="push-note">${t("Test in 1 min: lock your phone right after tapping it - if it arrives, reminders will reach you while it sleeps.")}</div>
      ${log}
      ${HEALTH_PUSH.map(([key, label]) => `<label class="switch-label"><input type="checkbox" data-push-health="${key}" ${(state.push.muted_types || []).includes(key) ? "" : "checked"}> ${t(label)}</label>`).join("")}
      ${WANTED_PUSH.map(([key, label]) => `<label class="switch-label"><input type="checkbox" data-push-wanted="${key}" ${(state.push.muted_types || []).includes(key) ? "checked" : ""}> ${t(label)}</label>`).join("")}
      <div class="push-note">${t("By the usual times of the last two weeks, between 7:00 and 22:00 and not while your child sleeps.")}</div>
      <label class="switch-label"><input type="checkbox" id="push-photo" ${localStorage.getItem("mc_push_photo") ? "checked" : ""}> ${t("🖼️ Show the child's photo instead of the app's icon")}</label>
      <div class="push-note">${t("Choose which chores notify this device in the list below.")}</div>
      <div class="push-note">${t("Not arriving while the phone is locked? On Android, set battery usage for the browser (or installed app) to Unrestricted. On iPhone, the app must be added to the Home Screen.")}</div>`;
  } else {
    inner = `
      <div class="push-note">${t("Get a notification on this device when a reminder is due.")}</div>
      <button type="button" class="btn" id="push-enable-btn">${t("Enable on this device")}</button>`;
  }
  box.innerHTML = inner;
  if (logWasOpen && box.querySelector(".push-log")) box.querySelector(".push-log").open = true;

  const guard = (fn) => async () => {
    try {
      await fn();
    } catch (err) {
      toast(t("Error: ") + err.message);
    }
    await loadPushStatus();
    renderPushBox();
    renderReminderRows();
  };
  box.querySelector("#push-photo")?.addEventListener("change", (e) => {
    if (e.target.checked) localStorage.setItem("mc_push_photo", "1");
    else localStorage.removeItem("mc_push_photo");
    keepPushLook().then(() => toast("Saved"));
  });
  box.querySelectorAll("[data-push-health], [data-push-wanted]").forEach((inp) =>
    inp.addEventListener("change", async () => {
      const key = inp.dataset.pushHealth || inp.dataset.pushWanted;
      const listed = (state.push.muted_types || []).filter((k) => k !== key);
      try {
        await savePushMuted(inp.checked === !!inp.dataset.pushWanted ? [...listed, key] : listed);
      } catch (err) {
        inp.checked = !inp.checked;
        toast(t("Error: ") + err.message);
      }
    })
  );
  const enableBtn = box.querySelector("#push-enable-btn");
  if (enableBtn) enableBtn.addEventListener("click", guard(enablePush));
  const disableBtn = box.querySelector("#push-disable-btn");
  if (disableBtn) disableBtn.addEventListener("click", guard(disablePush));
  const sendTest = (delay) => async () => {
    try {
      await api("/api/push/test", { method: "POST", body: JSON.stringify({ endpoint: state.push.endpoint, delay_seconds: delay }) });
      toast(delay ? "Test scheduled - lock your phone now" : "Test notification sent");
    } catch (err) {
      toast(t("Error: ") + err.message);
    }
    setTimeout(refreshPushStatus, 1500);
  };
  const testBtn = box.querySelector("#push-test-btn");
  if (testBtn) testBtn.addEventListener("click", sendTest(0));
  const laterBtn = box.querySelector("#push-test-later-btn");
  if (laterBtn) laterBtn.addEventListener("click", sendTest(60));
}

// One line under each reminder: when its push goes out, or what happened to it.
// ---------- schedule editor (shared by Settings and the chore-type builder) ----------

function scheduleEditorHtml() {
  return `<div class="sched-editor">
    <select class="sched-mode">
      <option value="off">${t("No reminder")}</option>
      <option value="interval">${t("Every N hours after the last one")}</option>
      <option value="times">${t("At aimed times of the day")}</option>
      <option value="calendar_day">${t("Once per calendar day")}</option>
    </select>
    <div class="sched-pane" data-mode="interval">
      <label>${t("Every")} <input type="number" class="sched-int" min="0.1" step="any" style="width:80px">
        <select class="sched-unit"><option value="60">${t("hours")}</option><option value="1">${t("min")}</option></select></label>
    </div>
    <div class="sched-pane" data-mode="times">
      <div class="sched-times"></div>
      <div class="row">
        <input type="time" class="sched-time-new" style="width:130px">
        <button type="button" class="btn secondary sched-time-add">${t("+ Add time")}</button>
      </div>
      <label class="sched-every-row">${t("Repeat every")} <input type="number" class="sched-every" min="1" max="30" value="1" style="width:64px"> ${t("days")}</label>
    </div>
    <div class="sched-pane muted" data-mode="calendar_day">${t("Due again after midnight, whatever time of day it was given.")}</div>
  </div>`;
}

// Fills `root` (containing scheduleEditorHtml()) from a schedule and returns
// {get()} giving the schedule body to PUT, or null if it's incomplete.
function mountScheduleEditor(root, schedule) {
  schedule = schedule || { mode: "off" };
  const modeSel = root.querySelector(".sched-mode");
  const intInp = root.querySelector(".sched-int");
  const unitSel = root.querySelector(".sched-unit");
  const timesBox = root.querySelector(".sched-times");
  const everyInp = root.querySelector(".sched-every");
  let times = [...(schedule.times || [])];

  const showMode = () => root.querySelectorAll(".sched-pane").forEach((p) => p.classList.toggle("hidden", p.dataset.mode !== modeSel.value));
  const drawTimes = () => {
    times = [...new Set(times)].sort();
    timesBox.innerHTML = times.length
      ? times.map((x) => `<span class="time-chip">${x}<button type="button" data-t="${x}" aria-label="remove">✕</button></span>`).join("")
      : `<span class="muted">${t("No aimed times yet")}</span>`;
    timesBox.querySelectorAll("button").forEach((b) =>
      b.addEventListener("click", () => {
        times = times.filter((x) => x !== b.dataset.t);
        drawTimes();
      })
    );
  };

  modeSel.value = schedule.mode || "off";
  if (schedule.mode === "interval" && schedule.interval_minutes) {
    const m = schedule.interval_minutes;
    if (m % 60 === 0) {
      unitSel.value = "60";
      intInp.value = m / 60;
    } else {
      unitSel.value = "1";
      intInp.value = m;
    }
  } else {
    intInp.value = 3;
  }
  everyInp.value = schedule.every_days || 1;
  modeSel.addEventListener("change", showMode);
  root.querySelector(".sched-time-add").addEventListener("click", () => {
    const inp = root.querySelector(".sched-time-new");
    if (inp.value) times.push(inp.value);
    inp.value = "";
    drawTimes();
  });
  showMode();
  drawTimes();

  return {
    get() {
      const mode = modeSel.value;
      if (mode === "interval") {
        const minutes = Math.round(Number(intInp.value) * Number(unitSel.value));
        return minutes > 0 ? { mode, interval_minutes: minutes } : null;
      }
      if (mode === "times") {
        const pending = root.querySelector(".sched-time-new").value;
        const all = pending ? [...times, pending] : times;
        return all.length ? { mode, times: all, every_days: Math.max(1, Number(everyInp.value) || 1) } : null;
      }
      return { mode };
    },
  };
}

function scheduleSummary(schedule) {
  if (!schedule || schedule.mode === "off") return t("No reminder");
  if (schedule.mode === "interval") {
    const m = schedule.interval_minutes;
    if (m % 1440 === 0) return `${t("Every")} ${m / 1440}${state.lang === "uk" ? " дн" : "d"}`;
    return `${t("Every")} ${m % 60 === 0 ? `${m / 60}${state.lang === "uk" ? " год" : "h"}` : `${m}${t("min")}`}`;
  }
  if (schedule.mode === "calendar_day") return t("Once per calendar day");
  const every = schedule.every_days > 1 ? ` · ${t("every")} ${schedule.every_days} ${t("days")}` : "";
  return `${schedule.times.join(", ")}${every}`;
}

function pushScheduleText(ct) {
  const st = state.pushStatus && state.pushStatus.schedule.find((e) => e.key === ct.key);
  if (!st || !ct.reminder_enabled) return "";
  if ((state.push && state.push.muted_types || []).includes(ct.key)) return "";
  if (st.state === "scheduled") {
    const at = new Date(st.notify_at);
    return at > new Date()
      ? `${t("Push at")} ${fmtClockTime(at)} (${fmtRelative(st.notify_at, "in", true)})`
      : t("Push due now");
  }
  if (st.state === "sent") {
    return `${t("Push sent")} ${fmtClockTime(st.sent_at)} · ${st.received ? `✓ ${tp("push: received on device", "received on device")}` : tp("push: not confirmed yet", "not confirmed yet")}`;
  }
  if (st.state === "missed") return t("Already overdue - no push for this one");
  return "";
}

function updatePushScheduleTexts() {
  document.querySelectorAll(".push-sched").forEach((el) => {
    const ct = choreType(el.dataset.key);
    el.textContent = ct ? pushScheduleText(ct) : "";
  });
}

// While Settings is open: keep the delivery status fresh (the log and "push at"
// lines) without rebuilding the rows, which would eat anything being typed.
async function refreshPushStatus() {
  if (!(state.push && state.push.subscribed)) return;
  const onSettings = document.getElementById("tab-settings").classList.contains("active");
  if (!onSettings) return;
  await loadPushStatus();
  renderPushBox();
  updatePushScheduleTexts();
}

// ---------- settings ----------

async function loadSettings() {
  loadAccountSettings();
  if (canEdit()) {
    await loadProfile();
    await loadPeople();
    loadPeopleSettings();
    await Promise.all([loadChoreTypesManager(), loadCompetitionConfig(), loadDataSettings(), loadImmichSettings()]);
  }
  await loadPushState();
  if (state.push && state.push.subscribed) await loadPushStatus();
  renderPushBox();
  if (canEdit()) renderTypeCards();
}

// One row per chore type: master reminder on/off, the interval, how many
// minutes early to push, the session window (where it applies), and whether
// *this device* gets pushes for it.

// ---------- init ----------

document.getElementById("modal-close").addEventListener("click", closeModal);
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  const open = (id) => !document.getElementById(id).classList.contains("hidden");
  if (open("due-modal-backdrop")) closeDueModal();
  else if (open("ct-modal-backdrop")) closeChoreTypeModal();
  else if (open("modal-backdrop")) closeModal();
  else return;
  e.preventDefault(); // what lies under it stays open
});
document.getElementById("modal-backdrop").addEventListener("click", (e) => {
  if (e.target.id === "modal-backdrop") closeModal();
});
document.getElementById("stats-back-btn").addEventListener("click", showStatsOverview);

const langSwitcher = document.getElementById("lang-switcher");
langSwitcher.value = state.lang;
document.documentElement.lang = state.lang;
langSwitcher.addEventListener("change", (e) => setLang(e.target.value));
applyStaticTranslations();

// stats period (days) persists across visits, same as language
// stats period/forecast come from cookies (see state.stats); fall back if a stale value is stored
if (!STATS_PERIODS.some((c) => c.v === state.stats.days)) state.stats.days = "90";
if (!STATS_FORECASTS.some((c) => c.v === state.stats.forecast)) state.stats.forecast = "0";

if (!COMP_PERIODS.some((p) => p.v === state.competition.period)) state.competition.period = "7";
setCookie("bm_comp_hidden", "", -1); // superseded by the shared, server-side list
async function loadPeople() {
  state.people = await api("/api/people");
}

initTabs();

// Called by account.js once someone is signed in.
async function startApp() {
  // The child this device showed last is almost always the right one, so what
  // it needs is asked for at once, and what is remembered is shown meanwhile.
  const guess = Number(new URL(location.href).searchParams.get("child") || localStorage.getItem(CHILD_KEY)) || null;
  if (guess) state.child = { id: guess };
  const people = loadPeople();
  people.catch(() => {}); // waited for below
  const types = guess ? loadChoreTypes().then(() => true, () => false) : false;
  await paintRemembered().catch(() => {});
  await loadChildren();
  if (!(await types) || state.child.id !== guess) await loadChoreTypes();
  await people;
  await loadDashboard();
  loadHomeExtras();
  loadHealth();
  const refresh = () => document.hidden || state.tab !== "dashboard" || loadDashboard().catch(() => {}); // offline for a moment: the next try will do
  setInterval(refresh, 30000);
  document.addEventListener("visibilitychange", refresh); // back on screen: not half a minute of old numbers
  // If this browser is subscribed but the server has lost it (database reset,
  // subscription rotated), quietly register it again - otherwise reminders
  // stop without any sign of it until Settings is next opened.
  loadPushState();
  setInterval(refreshPushStatus, 15000);
}

async function paintRemembered() {
  if (!state.child) return;
  const [types, statuses, profile, people, children] = await Promise.all(["/api/chore-types?include_disabled=true", "/api/status", "/api/profile", "/api/people", "/api/children"].map((p) => recall(p)));
  if (!types || !statuses || !profile || state.statuses) return;
  state.knownTypes = types.value;
  state.choreTypes = state.knownTypes.filter((c) => c.enabled);
  state.people = people?.value || [];
  state.child = children?.value.find((c) => c.id === state.child.id) || state.child;
  showChildPhoto();
  renderDashboard(statuses.value, profile.value);
}

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  });
}
