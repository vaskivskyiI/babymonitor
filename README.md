# MyChild

Self-hosted app to record a child's life: everyday tracking (diapers,
feedings, sleep, pumping, ...) with statistics, and the things worth looking
back on - milestones, photos, videos, stories, funny quotes. Built to run in
Podman on a home server, with a web UI made for both phone and PC and a JSON API
for Home Assistant.

It is the continuation of **Baby Monitor**. The container, database file, data
folder and Home Assistant integration keep the `babymonitor` name on purpose,
so updating in place keeps working - see [Upgrading](#upgrading-from-baby-monitor).

## Finding your way around

- **On a phone** the pages are in a bar at the bottom: Today, Tracking, Story and
  *More* (Milestones, Health, Competition, Settings). **On a PC** they are in a
  sidebar, and the Today page uses the extra room for what is coming up.
- **＋ Add** records anything from any page: every chore type with its one-tap
  buttons, a moment, a milestone, a temperature or a medicine.
- **The day on one line** at the top of Today: sleep as bands, everything else as
  marks, with the day's totals. The arrows go to earlier days; tap the line to
  see that day's entries.
- **Your child's photo** at the top: tap the circle on Today, choose a photo from
  the device or from a moment, and move it until the face fits. It is part of
  backups.
- **Tap a card** on Today to open the statistics of its kind; the pencil beside
  the time corrects the last entry. The statistics begin with **All together**:
  all diapers, pees, poops, liters of milk and hours asleep since the start, or
  for this month, last month, the last 30 days, this year or any year of life,
  each compared with the same length of time before it. **Month by month**
  below shows one of them as columns, two years (or years of life) side by side.
- **On a phone, pull a card to the left** to edit or delete its last entry
  (deleting can be undone).
- **Arrange this page** (below the cards on Today): drag the cards into your
  order and switch off the ones you don't need. Everybody does this for
  themselves, per device and per child; reminders still come.
- **Illnesses, medicines and visits** on Today are one short line each that opens
  with a tap. When a medicine was last given, or from when it may be given
  again, is always on its line, with the button to give it. A visit stands out
  the day before and on the day.
- **Vaccinations** on Today are one line that opens with a tap. It stands out
  when an appointment is at most 3 days away or was missed, or when the time
  for a dose of the calendar is about to end.
- **Days** (under Tracking, or *Compare days* on Today): 1, 2 or 4 weeks as
  strips one under the other, with the kinds you choose. Tap two days to compare
  their totals; if one of them is today, both are counted until this hour.
- **A typical day** on the same page: at what times sleep, feeds and the rest
  usually happen in the weeks shown, and how much a day (today is not counted).
  *Compare with* puts the weeks before, or those 4 weeks earlier, underneath,
  and says above the strip what changed: "bedtime 30min earlier, 1 nap less".
- **Over the months**, further down: when the child falls asleep for the night
  and wakes up, sleep at night and in 24 hours, naps, night wake-ups and feeds,
  month by month for a year or everything.
- **Likely next** under the line on Today: about when the next feed and sleep
  are to be expected, from the usual times of the last two weeks. Reminders
  go by their own intervals. A device can also ask for a notification 15 minutes
  before (Settings → Push notifications; off until you switch it on). It comes
  between 7:00 and 22:00, and not while the child sleeps or was just fed.
- **The entries of a day**: tap the line on Today, or the arrow beside a day on
  *Days*, to correct, delete or add something there. Tap an entry on the line to open
  it, or an empty spot to add something at that time.
- **Back** in the browser (or the gesture or button of a phone) always goes one
  step back: it closes what is open on top, then returns to the view and the
  page before, where you had scrolled to.
- **Undo** instead of "Are you sure?": after a one-tap entry or deleting one, the
  message at the bottom takes it back.
- **Light or dark**: follows the device unless you choose otherwise (the moon at
  the top, or Settings → Appearance). Each device remembers its own choice.
- **Colours**: navy, forest, plum or graphite, in Settings; also per device, and
  each in light and dark. The app's icon and start screen follow (an app that is
  already installed may need to be installed again).
- **Keyboard**: `N` add, `M` moment, `/` search the history, `1`–`7` pages, `?`
  the list.

### With years of entries

It stays quick however much is recorded: pages open with what the device already
knows and are refreshed from the server, long lists are drawn and fetched only as
far as you scroll, and answers are compressed. On a new device the story shows its
first moments while the rest is still loading. To see for yourself, fill an empty
folder with made-up years: `python scripts/demo_data.py demo` (see the top of
[the script](scripts/demo_data.py)).

## Milestones, photos and the story

- **Milestones**: almost 190 typical ones, newborn to school age, in seven
  categories. The list shows what is typical *around now*, what is coming up
  and what may have been missed while filling in the past. Seasonal ones go by
  today's date instead of the age: the first New Year, Easter or Halloween
  once, in the child's first year; snowmen, berries or autumn leaves every year
  in season (northern hemisphere) until recorded. "Record" → Today /
  Yesterday takes two taps; anything else opens the full form. Don't remember
  when it was? Choose *I don't remember*, or tick several past ones at once:
  they count as reached, show "date unknown" and can get a date later. Ones that don't
  apply can be hidden, and you can add your own.
- **Our traditions** (at the end of the Milestones page): your own yearly days,
  such as a name day or the day you moved in, for one child or the whole family.
  The day can be a fixed date, a weekday ("second Sunday in May"), counted from
  Easter (Western or Orthodox), or the child's birthday.
  Each is suggested from 3 days before until 10 days after, every year, until
  that year's is recorded.
- **Yearly photo**: a tradition with a photo idea ("on the blue chair"). When you
  add the next one, the last one is shown as a guide, and the *Yearly* view lines
  them up as a series. Only moments recorded for it count, not others of that day.
- **Notifications a week ahead** (11:00) for the child's first holidays and for
  traditions; they can be muted per device.
- **Age chart**: the typical age window of each milestone as a bar, with your
  child's own age as a dot. Ranges come from the WHO motor study and the CDC
  checklists ([app/milestones.py](app/milestones.py)); they are approximate
  and not medical advice.
- **Moments**: memories, quotes, celebrations, trips, creations, health notes
  and letters, each with a date (exact day, just month / year, or unknown), time,
  place, author, a favorite mark, and any number of photos, videos and PDFs.
  The date is taken from the photo when it has one.
- **Story** page with these views: a **timeline** in chapters per month of
  age, **photos**, and a **calendar** where each day shows its moments and its
  diary entries. Filter by kind, favorites or text. Diary data becomes part of
  it: monthly totals, firsts, the longest sleep, birth weight doubled, ...
- **Import photos** (on the Story page): choose many old photos and videos at
  once. They are sorted into days by the date they were taken (from the picture
  or video itself, else from the file name), and each day becomes one moment.
  Check the dates, add titles and leave things out before anything is uploaded;
  doubtful dates are marked and come first. After an interruption press
  *Continue*, or choose the same files again: what is here already is skipped
  (recognized by file name and size).
- **Siblings** (with two or more children): pick an age and see everybody's
  photos, weight, height and head size at that age side by side, the growth
  curves by age, and when each did something for the first time.
- **Yearly** (on the Story page): the birthday, New Year, Christmas, Easter,
  other holidays and your traditions, each year next to the others. Moments
  dated on those days appear by themselves (Christmas and Easter by both church
  calendars). For a party on another day choose the *Yearly occasion* in the
  moment, under *More details*.
- **Electronic book** (📖 on the Story page): the whole story to scroll through
  on any screen, one volume per year of life: a cover, chapters by age, photos,
  quotes, letters and your own words. Videos play silently while they are in
  view; tap one for sound, or start the slideshow. Health notes are left out.
- **Share with a link** (in the electronic book and on the Month page): see
  [Private links](#private-links).
- **Photo book** (📕 on the Story page), for paper: a year of life or a calendar year as
  pages to look through, print or save as PDF: cover, the day of birth, the
  year in numbers, what was new, and the months with photos in changing
  layouts, quotes and letters. A tall favorite now and then fills a page. Choose only
  favorites, another cover photo, and whether the same occasions of earlier
  years are compared at the end. On a phone it is one column to scroll.
  No photo is cropped: the layouts follow the shapes of the photos. Videos are
  left out. **Look** chooses the color of the paper, the font, and A4 or square
  (21 × 21 cm) pages.
  **Arrange the book** leaves out single photos or whole moments and changes
  their order within a month by dragging (on a phone hold a photo first; ⠿ moves
  a moment). Tap *Caption…* below a photo to write under it in the book or to
  give it a page of its own, and write a dedication for the first page. It is
  saved for everybody.
- **Month** (on the Story page): the best photos, what was new, the foods tasted
  for the first time and the totals beside the month before. Write a few words
  about it and choose the photos yourself; the words appear in the electronic
  book too. On the 1st at 9:30 a push brings it, unless it is switched off in
  Settings. *Year of life* shows the same for a whole year, and a push brings it
  on the birthday at 9:15.
- **The day of birth**: the line "Born" in the story shows the hour, weight and
  length (Settings → Baby profile), and adds photos to that day.
- **Look back** on the Today page: this day one/three/six months or any number
  of years ago. A push at 10:00 brings a photo from this day in earlier years.
- Deleted moments can be restored for 30 days (Settings → Your data).

Originals are stored untouched in `data/media`, next to the database. Uploads
go up to 4 GB each (`MAX_UPLOAD_MB`). Video previews are made by the browser
that uploads the video; a format it can't play is stored without a preview.

## Photos from Immich

If you keep your photos in [Immich](https://immich.app), pick them from there
instead of uploading them a second time. The originals stay in Immich;
MyChild stores a small preview of each (so the story and the photo book keep
working when Immich is off) and fetches the original when somebody opens it.

1. An admin enters the address in Settings → Immich, as you open it in the
   browser, e.g. `http://192.168.1.10:2283`. MyChild runs in a container, so
   `localhost` means the container itself: use the server's network address, or
   `http://host.containers.internal:2283` when Immich runs on the same host.
   A self-signed certificate (`https://…`) works too: MyChild shows its SHA-256
   fingerprint, and once you confirm it, accepts that certificate and no other.
   After renewing it, press Save there again and confirm the new one.
   If your certificates come from your own authority (Caddy, mkcert, step-ca, …),
   choose its root certificate under *Own certificate authority* instead
   (Caddy: `pki/authorities/local/root.crt` in its data folder; mkcert:
   `rootCA.pem`). Whatever it issues for that address is then accepted, renewed
   ones included. It applies to Immich only.
2. Everybody who wants to add photos creates an API key in Immich (Account
   settings → API keys) with the permissions `asset.read`, `asset.view`,
   `asset.download`, `album.read` and `person.read`, and enters it in the same
   place. Without the last three, opening originals, filtering by album or
   filtering by person is missing.

Then there is **From Immich** next to "Add photos" in moments and health
records, and **Import from Immich** on the Story page, which makes one moment
per day out of everything you select. Photos that are already in a moment are
marked.

In the picker, filter by album, person, dates, and photos or videos. Press and
hold a preview (or right-click it) to see it large or play the video before
choosing; nothing is stored here until you add it.

**Suggestions from Immich** (on the Story and Milestones pages) finds what is
missing:

- *Moments without a photo*: what was taken on the day of each moment or
  milestone that has none. Tap the ones to add, or *No photo needed* to stop
  the suggestion. Moments without an exact day are left out.
- *Days without a moment*: photos since the birth from days for which nothing is
  recorded. What you select becomes one moment per day.
- *Special days*: birthdays, holidays, traditions and yearly photos of which
  nothing is recorded in some year. What you select becomes one moment per
  occasion, and the first time of a holiday becomes its milestone. *Not needed*
  stops a suggestion.

Choose your child in the list of people to see only photos they are in; a
person in Immich with the same name is chosen by itself. Nothing is added
without you selecting it.

Good to know:

- Everyone browses only their own library. What is added to a moment can be
  opened by the whole family, viewers included; the original is fetched with
  the key of whoever added it.
- Delete a photo in Immich and its preview remains here, but not the original.
- Backups contain the previews and the links, not the originals, the address or
  the keys. Back up Immich separately, and connect it again after restoring.
- Changing the address removes all keys, so that they are never sent to another
  server.
- Picking photos needs a connection to both servers.

## Health

- **Vaccines**: what was given (dose number, product, batch, place) and what is
  planned. Planned ones show on the Today page from two weeks before.
- **Official calendar**: the doses your country recommends, with dates worked
  out from the birth date. Tap one to record it, plan a date, or cross it out
  for this child. Slovenia (2026, from
  [NIJZ](https://nijz.si/nalezljive-bolezni/cepljenje/koledar-cepljenja-predsolskih-in-solskih-otrok-v-sloveniji/))
  is included; another country is one more file in
  [app/vaccine_schedules](app/vaccine_schedules/__init__.py). When
  vaccinations you typed in yourself look like doses of the calendar (same
  diseases, fitting date), the app suggests linking them and you confirm. It is
  a guide; your doctor decides.
- **Illnesses**: start and end, symptoms, doctor's notes, temperature readings
  and the medicines taken.
- **Fever chart**: two or more temperatures of an illness are drawn as a curve,
  with a mark for every dose given meanwhile.
- **Visits**: doctor's appointments with a list of questions to ask; add one
  whenever it comes to mind. Reminders come at 18:00 the day before and 2 hours
  ahead. Afterwards, write down what the doctor said.
- **Food and allergies**: each new food with how it went down and any reaction,
  which of the common allergens have been tried, and allergies with severity
  and what to do. A food with a reaction can be turned into an allergy in one tap.
- **Medicines**: one tap records a dose. Enter the minimum hours between doses
  and / or the maximum in 24 hours from the label, and the app shows when the
  next one is allowed and asks before recording one that comes too early - also
  when somebody else gave the last one from another phone. It never suggests a
  dose itself.
- **Push reminders**: switch on *Remind me* on a medicine to be told when its
  next dose may be given. A planned vaccination is announced at 18:00 the day
  before. Each can be muted per device under Settings → Push notifications.
- **Your phone's calendar**: 📆 on a planned vaccination or visit adds that one.
  For all of them, kept up to date, together with birthdays, the months of the
  first year, first holidays and your traditions, create a link under Settings → My account →
  Calendar on your phone and subscribe to it. The calendar app has to reach this
  server; Google Calendar does so from the internet. Whoever has the link sees
  what, when, where, birthdays and the doctor's name, but not your questions and notes;
  revoke it in the same place. Tick *Only vaccinations and visits* to leave out
  the special days, or add `&only=health` to a link you already use.
- **Photos and PDFs** can be added to vaccinations, illnesses, medicines, visits,
  foods and allergies.
- **Summary for the doctor** (🖨️): allergies, questions for the next visit, past visits,
  growth with WHO curves, illnesses with their fever charts, medicines, food
  reactions, vaccinations and teeth on one page to print or save as PDF, for the period you choose.
- **Teeth**: a chart of the 20 baby and 32 permanent teeth with the dates they
  came in and fell out. Typical ages are from the
  [Cleveland Clinic](https://my.clevelandclinic.org/health/articles/11179-teething-teething-syndrome)
  tables ([app/health.py](app/health.py)).

Deleted records can be restored for 30 days, and everything is part of the
backup.

## Several children

Add one under Settings → *Add another child*; a switcher then appears at the
top. Each child has their own diary, milestones, story, health records,
reminder schedules and choice of tracked items. People, logins, the time zone,
the competition and pumping are shared. An entry made for the wrong child can
be moved: edit it and change *Child*. A child can only be removed while nothing
is recorded for them. Importing a backup matches children by name and birth
date and adds the ones that are new.

## Logins

Nothing but the sign-in page opens without a login. On the first visit after
installing or updating you create the first account, so **do that right away**:
until then, whoever opens the page first can. Use the name you already log
entries under and the account is linked to them.

The rest of the family is added in Settings → People → *Add login*:

| | Look | Record & edit, settings | Logins, backup, import |
|---|---|---|---|
| **Admin** | ✓ | ✓ | ✓ |
| **Member** | ✓ | ✓ | |
| **Viewer** (grandparents) | ✓ | | |

- New entries are attributed to whoever is signed in.
- Under *My account* everyone can change their password, see and sign out their
  devices, and create API keys. A device stays signed in until it hasn't been
  used for 180 days; signing it out also ends its notifications.
- Forgotten password: an admin sets a new one. If the only admin forgot theirs:
  `podman exec -it babymonitor python -m app.auth <username>`.
- Passwords are stored as scrypt hashes, sessions and keys as SHA-256 hashes.
  Repeated wrong passwords are slowed down.

### Private links

For grandparents who don't want a login: *Share* in the electronic book makes a
link to a month, a year or the whole story (then also what is added later).
Whoever has the link can look at and download the photos and videos shown there,
and nothing else: no health notes, no tracking, no changes. What you left out of
the photo book is left out here as well, unless you untick it.

- Links end after a month, a year or never, and can be switched off at any time.
  The list shows when each was last opened.
- Treat a link like a key: it also works for anyone it is forwarded to.
- It only works where the app can be reached. For a link that opens outside your
  home, make it while the app is open at its public HTTPS address.
- Members and admins can make links, viewers can't. They are not in backups.

On plain `http://` passwords and photos travel unencrypted. That is acceptable
inside a home network; to reach the app from outside use HTTPS (a reverse proxy
that sets `X-Forwarded-Proto`) or a VPN. Push notifications need HTTPS anyway.

## Backup and import

Settings → **Your data**:

- **Download everything** gives one zip with the database and all photos and
  videos. *Include logins, devices and keys* adds the accounts, API keys, push
  registrations and Immich connections, to move a whole server; keep such a
  file private. Without it they are left out.
- **Every night** the server makes a backup by itself (at 3:00, the last 7 are
  kept; both can be changed, and *Back up now* makes one at once). Each is a
  copy of the whole database, logins included, checked before it counts; photos
  and videos are stored only once for all of them. If one fails, admins see it
  on the Today page and get a push. *Kept backups → Restore…* goes back to one.
  They are in `data/backups`, on the same disk: that helps after a mistake, not
  when the disk breaks. To put them on another disk, set `BACKUP_DIR` in
  `babymonitor.env` (a folder on that disk), or with compose uncomment the two
  lines in `podman-compose.yml`. If that disk is missing, the backup fails and
  says so instead of filling the first one.
- **Restore from a backup** puts everything back exactly as it is in the file (a
  zip, or a plain `babymonitor.db` from any version). The file is first unpacked
  and every checksum compared, and you see what is in it beside what is here;
  nothing changes until you confirm. What was here is kept for 30 days under
  *Before the restore*, where you can go back to it or delete it; it takes up
  space only for files that are no longer in use. Logins stay those of this
  server, unless the backup contains some. If anything goes wrong on the way,
  the server returns to the state before.
- **Add from a backup** only adds what is missing: existing entries are never
  overwritten and doing it twice is harmless. The current database is first
  copied to `babymonitor.db.pre-import-<time>.bak`.

Not in a backup: the originals of photos that live in Immich (their previews and
links are), and what a browser keeps for itself, such as colors and the
arrangement of the Today page. A proxy in front of the server must allow uploads
as large as the backup.

## Upgrading from Baby Monitor

Update as usual (`./babymonitor.sh update`). Same data folder, same database:
every entry, person, setting and custom type is there on first start. Before
adding its new tables the app saves a copy as `babymonitor.db.pre-mychild.bak`
(and `.pre-children.bak` before the change to several children).

To move to a *new* server instead, start MyChild there and restore the old
`babymonitor.db`. Push notifications then need to be enabled again on each
device.

Home Assistant needs an API key from now on: update the integration to 2.0 and
it asks for one, or add the header shown below to your own `rest` sensors.

## Without a connection

If the server can't be reached, the app keeps showing what it last knew and
says so at the top. Diary entries, changes to them, medicine doses,
temperatures and new moments with their photos and videos are kept on the phone
and sent by themselves once the server answers again, never twice. Waiting
moments can be edited or deleted like any other. *Show* in the bar lists what is
waiting. Anything else (changing older moments, other health records, settings)
needs the connection. Keep the originals on the phone until they are sent:
clearing the browser's data also clears what is waiting. Before giving a medicine,
remember that doses others gave meanwhile aren't shown.

Opening the app while offline works only over **HTTPS** (or on localhost),
because browsers allow it nowhere else. Over plain http on the home network an
already open page still keeps and sends entries. Signing out clears what the
phone remembered.

## Tracking features

- **The week** on the Stats page: sleep, feeding, diapers and growth against the
  week before, averaged over the days that were logged; a push brings the same
  every Monday at 9:00.
- **Head circumference**, with the WHO curves, next to weight and height.
- **Diaper changes**: mark pee / poop / both, plus separate flags for
  "peed during the change" / "pooped during the change".
- **What we record** (Settings): each kind of entry is *recorded now* or
  *paused*. Pausing takes its card, buttons and reminders away for that child;
  everything recorded stays in the history, on the days, in the statistics
  (under "Recorded earlier"), the week and the competition. Turn it on again any
  time - nothing is overdue because of the pause. A single entry of something
  paused can still be added under **＋ Add → Something else**.
- **A pause can have an end**: give a paused kind the day on which it comes back
  by itself, e.g. after a holiday.
- **Sets for a stage of life** (Settings → What we record → Choose a set): newborn,
  starting solids, toddler, potty training, preschool, school, and holiday (only
  the essentials until a day you choose). Each shows first what it would start and
  pause; untick what you don't want. It can be undone.
- **Kinds for every age**, started when you want them: vitamin D, tummy time,
  crying, nails, outdoors, brushing teeth, reading, potty, nights without a
  diaper, mood, shoe size, screen time, sport, practice, helping at home and
  homework, next to the ones below. The list shows first what fits the child's
  age. A child added with a birth date starts with what is usual at that age.
- **Suggestions on Today**: something usual at this age that you don't record
  yet, or something not recorded for weeks that could be paused. Nothing changes
  until you tap; "Not now" and "Keep" are remembered. When the child reaches a
  new stage, its set is offered there too, once.
- **Feeding, from milk to family meals**: besides breast, pumped milk and formula
  there are milk (cow's or other), purée or porridge, meal and snack. For food
  the app asks what it was and how much was eaten - both can be skipped, and
  foods used before are offered. The form shows only what fits the chosen type.
- **Foods you have written down** in a feeding show up in Health → Food by
  themselves. After a food eaten for the first time (up to two years of age) the
  app offers to note how it went or a reaction; it says so if the food has an
  allergy or an earlier reaction noted. A common allergen is only guessed from the
  name, shown with "?", until you confirm it.
- **Food on the feeding statistics**: different foods per week, favourites, what is
  often left, what is new, and how milk gives way to meals month by month.
  **Worth trying again** lists what was liked but not eaten for three weeks, and
  what was left but offered fewer than ten times. Foods with a reaction or an
  allergy are never in it.
- **One food, several names**: "carrot" and "carrots", or English and Ukrainian
  names, can be counted as one (Health → Food). Likely pairs are suggested;
  nothing is merged by itself, entries stay as written, and it can be undone.
- **Meal plan**: breakfast, lunch, dinner and a snack for the days ahead, with
  foods to tap and last week to copy. Today's planned meals are on the feeding
  card; "Eaten" records one. A plan with a food your child is allergic to says so.
- **Buttons that follow use**: of the feeding buttons only those in use are shown.
  One not used for three weeks disappears; choose that type once in the form and
  it is back. First foods, meals and milk appear when their age comes. Each can
  also be always shown or never, in Settings → What we record → Feeding.
- **A feeding** is a *session* you build up as it happens. Add as
  many timestamped checkpoints as you like (breast - either side or
  unspecified -, previously pumped milk given from a bottle, or formula)
  while the feeding is in progress - switching breasts, topping up with
  formula, etc. Weigh before and after a breast sub-step (the reading
  doesn't need to be the baby's real weight - dressed weight on a
  kitchen/bathroom scale is fine, only the difference matters) and the
  amount is calculated automatically, with the next sub-step's "weight
  before" pre-filled from this one's "weight after" - or skip weighing
  entirely and type the amount directly, e.g. a bottle of previously
  pumped milk (its own "Pumped milk (bottle)" checkpoint type, counted
  toward the breast-milk total the same as direct nursing). Each
  sub-step contributes its own amount (weighed or typed) to the total,
  so a session can freely mix all three. Formula amount is summed
  separately. The session's own time is always
  the *first* checkpoint's time - there's one clock, not a separate
  "event time" and "first checkpoint time" to keep in sync. The
  dashboard offers quick actions and "+ New" while a feeding is still
  open (within a configurable session window, default 45 min since the
  last checkpoint) to start a separate feeding anyway; adding a fuller
  checkpoint to the open session happens by editing it (tap the previous
  entry, or ✏️).
- **Sleep**: tap "Start Sleep" / "End Sleep" - duration is calculated
  automatically from the two timestamps, no manual entry, and displayed
  as "2h 15m" rather than raw minutes once it's over 90 min. A nap that
  crosses midnight is split proportionally between both days in Stats
  and in "today's" total (e.g. 22:30-01:15 counts 90 min on the first
  day and 75 min on the second) - everything else (diaper, feeding,
  ...) is simply attributed to the day it started, since those are
  discrete events rather than spans.
- **Bath**: one-tap "🛁 Bath" or "🧼 Bath with soap" on the dashboard (or the form, with a "With soap" checkbox); counts toward Competition like any other chore.
- **Water**: log how much water the baby was given (ml), with one-tap 10/30/50/100 ml buttons; totals show up on the dashboard and in Competition.
- **Time since last pee / poop** on the diaper card counts a pee or poop *during the change* the same as a regular one.
- **Competition** also has a "Per person and total" table: every stat (diapers changed, wet-or-dirty diapers, pee / poop incl. during the change, feedings, ml, ...) per person plus the household total, for the selected period.
- **Feeding follow-up questions**: right after a page reload (or 10 min after logging, if the page stays open) with no amount on the last feeding, a popup asks how much (30-150 ml or custom); if skipped it asks again when the next feeding is started. Starting a new feeding also asks whether the probiotic was given if it has been more than 24 h, and, between 20:00 and 24:00, whether the baby had a bath if none is logged today ("no" is not repeated for 3 h).
- **Smart presets**: preset buttons are chosen by what was actually used in the last 5 days - the water amount buttons, the amounts offered in the "how much did the baby eat?" popup and the reminder-interval presets ("Remind me in") show the most commonly used values (smallest to largest), topped up with the defaults when there is little history. Configurable quick actions you defined yourself keep their fixed values.
- **Duplicate guard**: recording a new event of a type whose last event is under 10 minutes old asks first - add anyway, edit the previous one, or cancel.
- **Sleep guard**: logging anything else (diaper, feeding, bath, ...) while the baby is asleep asks whether to end the sleep first (end it / keep sleeping / cancel).
- **Weighted competition**: placings in the Competition are decided per day (each day is a round) and earn 3/2/1 points, summed over the selected period - so a wider period never has fewer points - *times the board's difficulty* - e.g. poop x2, pooped during the change x3, bath x3, feeding x2, breastfeedings x3, breast milk ml x2, water x0.5, others x1. The household can change any multiplier in the competition settings (shared on all devices).
- **Diaper check on feeding**: starting a feeding when no diaper change was logged for 2+ hours asks whether it was changed (wet / dirty / both / dry) and logs it.
- **Growth percentile chart**: the Weight and Height stats pages both start with one chart of the WHO percentile of weight, height and head circumference over time (needs the baby's sex and birth date in Settings).
- **One place per chore type**: Settings → What we record shows one expandable card per type holding everything about it - recorded now or paused, its order, its buttons, reminder schedule and push, the "usually done about now" question (on/off and the window before/after the usual time), the session window, which competition categories count and their difficulty, and renaming / fields / quick actions / deleting.
- **Configurable schedules (Settings → Reminders)**: every chore type, built-in or your own, has a schedule you set in the app, no config files: no reminder; every N minutes/hours after the last one; **aimed times of the day** (e.g. feeds at 06:30, 09:30, 13:00 ...; an aimed time counts as done by an event up to an hour before it; the card lists today's slots with ✓ / missed and still shows when the last one actually was); the same times **every N days** (once in 24 h / 48 h); or once per calendar day. Existing intervals and the probiotic "once a day" were carried over unchanged.
- **"Usually done about now" nudges**: for items done once a day (schedule "once per calendar day", or a single aimed time every day - e.g. probiotic, bath), the app learns the usual time from the last two weeks. When you log anything else around that time (45 min before to 2.5 h after) and the item isn't logged today, it asks "Probiotic is usually done around 09:15 - log it now?" ("Not yet" silences it for 2 h). Needs at least 3 days of history.
- **Your own event types**: Settings → What we record → Our own. Start from a preset (copies a built-in type's fields and schedule) or blank; add any text / number / yes-no / choice fields, optionally "has a start and an end" to track durations like sleep, and a schedule.
- **Sleep in detail**: the sleep card shows how long the baby has been asleep or awake, the length of the last sleep and the awake window before it; a reminder can be set for the next sleep ("N hours after waking"). The sleep stats page adds: sleep per day vs. typical for the age, awake windows vs. typical, naps per day, usual bedtime and wake-up with their spread, a regularity score, night wake-ups, a 14-day sleep diary, a typical-day profile, and charts of awake windows, bedtime and wake-up over time.
- **Upgrade safety**: nothing is migrated destructively - all events, people and settings stay as they are; on the first start of this version the database file is also copied once to `<db>.pre-schedules.bak`.
- **Weight** and **Height**: quick weigh-in / measurement log.
- **Pumping**: also a checkpoint-based log, one sub-step per side/session
  (amount + duration each), so a left-then-right pump adds up correctly.
- **Products and amounts** for probiotic and vitamin D (Settings, or the link in an
  entry's form): each product with its usual amount (drops, ml, tablets...). The one
  you give now is on the button; after a switch the old one stays in the history.
  "Mark past entries" says afterwards which one it was, from one day to another.
- **What a product contains**: a probiotic with vitamin D counts as vitamin D too,
  shown as "from Probiotic: ..." and changed or deleted with the probiotic's entry.
  Ticking it later counts past entries as well. In the competition it is one thing done.
- **Merging kinds** (Settings → your own kind → Merge into another kind): its entries,
  and its reminder if the other has no entries yet, move to a built-in kind or another of yours; what doesn't fit there
  is kept in the notes. Old backups and phones that were offline are understood too.
- **Probiotic** (or any once-a-day supplement): a single tap logs it
  given. It's due once per *calendar day*, not "24 hours since last
  dose" - so giving it early one day doesn't push tomorrow's reminder
  later; it resets at local midnight and the dashboard flags it overdue
  automatically, same as any other reminder. The dashboard shows a plain
  "Tomorrow" once it's done for the day rather than a countdown to
  midnight, and while it's still due today shows how overdue relative to
  ~24h after the last dose (a more intuitive reference than "since
  midnight").
- **One-tap quick actions**: diaper (wet/dirty/both) and probiotic log
  instantly from the dashboard with a single tap - no form, no typing.
  Number fields elsewhere (weight, amounts) use large +/- steppers sized
  per field, so most logging never needs the keyboard at all.
- **Configurable quick actions** for feeding/pumping-style (checkpoint-
  based) chore types: from a type's Edit screen in Settings, add buttons
  like "Formula +10ml" (increments the matching checkpoint's amount each
  tap) or "Formula 100ml" (sets it outright). They apply to the
  currently-open session if there is one - repeated taps build up the
  same checkpoint - or start a new one otherwise.
- **Fast edit of the previous entry**: every dashboard card's last-event
  line - tap it to jump straight to editing that entry, e.g.
  log "started pumping" with just a side selected, then tap it later to
  fill in the amount, no need to go through History. New entries are
  only created via the explicit action buttons, never by tapping the
  card itself.
- **Set an alarm for the next feed** (or any reminder): tap the bell next
  to a "Next due" time to download a calendar event with an alarm at
  that moment - works on any phone via its own Calendar app, no push
  infrastructure or HTTPS required.
- **Push notifications** when a reminder comes due: Settings → Push
  notifications → "Enable on this device". Each device chooses which
  chores it gets pushes for (a per-chore "🔔 Push" checkbox under
  Reminders), so e.g. one phone can be feeding-only. The server checks
  every 30 seconds and sends one notification per due time, in the
  language the device is set to (EN/UK). A due time that passed more than
  30 minutes ago is skipped, so turning reminders on or restarting the
  server never dumps a pile of old alerts - and a reminder that was
  *already overdue* when you switched push on doesn't get one either (the
  dashboard already shows it as overdue; the Settings line under it says
  "Already overdue - no push for this one"). **Requires HTTPS** (browsers
  only allow push on `https://` or `localhost` - e.g. put the app behind a
  reverse proxy or Tailscale HTTPS), and on iPhone/iPad the app must be
  added to the Home Screen first (iOS 16.4+). The server's VAPID keys are
  generated on first start and stored in the database; if a push service
  rejects the placeholder contact address, set `VAPID_SUBJECT`
  (see `babymonitor.env`).
- **Their picture** is the icon in the colours chosen on that device or, if you
  like, the photo of the child it is about (Settings → Push notifications).
- **Push a few minutes early**: each reminder has a "Notify [ ] min before
  due" field (Settings → Reminders; 0 = at the due time) and the
  notification then reads "Due in 10 min". A lead longer than the wait
  itself is capped at halfway - a reminder you set for 6 minutes from now
  with a 10-minute lead pings after ~3, not the instant you set it.
- **Built to arrive while the phone sleeps**: pushes go out with
  `Urgency: high` (Android wakes the device for those even in Doze) and a
  TTL that lasts until the reminder stops being useful, so a push service
  holds one for a phone that is briefly unreachable. A send that fails is
  retried every minute (up to 6 times). The service worker confirms every
  push it receives; if no confirmation comes within 4 minutes the server
  sends it once more - quietly replacing, never doubling, the first if
  that one was just late. If the browser rotates the subscription on its
  own, the device re-registers itself and keeps its chore choices.
- **See what happened**: with push enabled, Settings shows whether the
  server's checker is alive, a "Push at 14:20 (in 2h 5m)" line under each
  reminder (later "Push sent 14:20 · ✓ received on device"), and a
  delivery log of the latest sends, retries and receipts. **Test in 1 min**
  sends a test push after a delay - tap it, lock the phone, and wait: if it
  arrives, reminders will too. Everything is also in the server log
  (`podman logs babymonitor`).
  If it never arrives while the phone is locked, it's the phone, not the
  server: on Android set the browser's (or the installed app's) battery
  usage to **Unrestricted** and don't let it be force-stopped; some
  vendors (Xiaomi, Huawei, OnePlus, Samsung "deep sleep") kill background
  browsers aggressively and need it whitelisted.
- **Reminders on/off and per-cycle timing**: every chore's reminder has
  an on/off switch in Settings → Reminders (turning it off keeps the
  interval, and hides the "Next" time and stops the pushes). On the
  dashboard, the clock next to the "Next" time lets you change *this one* due
  time - "in 30 min / 1 h / 2 h / 3 h / 4 h / 5 h / 6 h" from now, or at a specific
  clock time - e.g. a longer gap after a night feed. It's marked ✎ and
  reverts to the normal interval as soon as the next event is logged (or
  if you change that chore's interval). Probiotic's due time is local
  midnight, so its push arrives then; switch it off or move it with the clock if
  that's unwelcome.
- **Baby info bar**: the Dashboard leads with the baby's name, current
  age, latest weight and latest height at a glance.
- **Add your own chore types from the app** - no code required. Settings
  → What we record → "+ Our own": give it a label, icon, an optional reminder
  interval, and a few fields (text/number/boolean/select/textarea, with
  "track in stats" for anything that should show up in Today/Stats). All
  chore types - built-in or custom - can be renamed, re-ordered
  (▲/▼), and paused without losing their history; only custom ones can
  be deleted outright.
- **Feeding calculator**: at the bottom of the Feeding stats, suggested
  amount per feed/day, feeds per day, and interval between feeds for the
  baby's current age (and a weight-based formula estimate if a recent
  weight is on record) - editable to try other ages/weights.
- **Installable as an app (PWA)**: add it to your phone's home screen
  (Safari: Share → Add to Home Screen; Chrome: menu → Install app) for a
  full-screen, app-like experience with an icon - no app store needed.
- **Works on phone and desktop**: on phones the tabs become an icon tab bar
  that always shows all five (English and Ukrainian, down to 320px wide),
  touch screens get 44px tap targets, dialogs keep Save/Close pinned in
  view, and every checkpoint field is labelled. On wide screens the header
  lines up with the content, Settings splits into two columns, Stats charts
  sit side by side, and history is a readable width with a heading per day.
  Esc closes dialogs, keyboard focus is visible, and pinch-zoom is allowed.
- **Home Assistant custom integration**, installable via HACS as a
  custom repository: sensors for every chore type's status/today totals,
  buttons for every quick action, and services to log/edit/delete events
  or run a quick action from an automation. See
  [Home Assistant custom integration](#home-assistant-custom-integration-hacs)
  below.
- **Baby profile**: set a birth date (+ name, hour of birth, weight and length at birth, and sex) in
  Settings. Once set, the dashboard shows the baby's age, and everything on
  the Stats tab is compared against the healthy range for the baby's age on
  each date. Sex only sharpens the WHO growth curves (boy/girl are
  different) and enables an exact percentile; leave it unset and the band
  simply spans both. Timezone is detected automatically from the
  browser/device (no manual entry) and kept in sync, driving "today"
  totals and day-bucketing.
- **Healthy ranges on every chart**: each Stats chart shades the
  commonly-cited healthy range for the baby's age, day by day, with a source
  link: **weight** and **height** against the WHO growth standards
  (-2 to +2 SD, roughly the 3rd-97th percentile), **food per day** and
  **feeds per day**, **sleep per day**, **wet/poopy diapers per day**, and
  **weight gain** between weigh-ins. Points outside their range are
  highlighted, and the Stats page says how many of the last 7 days were in
  range. This is general guidance only, not medical advice - see
  [Reference ranges used](#reference-ranges-used) below.
- Every event's timestamp defaults to "now" but is fully editable.
- Dashboard shows time since last event, time until the next one is due
  alongside the actual clock time it's due at (e.g. "Next
  14:30 · in 2h 15m") - per chore type, based on a configurable interval - and
  today's totals (e.g. wet/poopy diaper counts, ml fed, latest weight).
- History view to browse/edit/delete past events, always sorted
  chronologically by event time regardless of the order they were
  entered in (so backdating one doesn't leave it out of place). Older entries
  load while you scroll; search the notes, filter by type and person, or jump
  to a date.
- **Stats**: an at-a-glance overview (one card per chore type) shows
  yesterday's value - or the latest weight/height with its WHO percentile -
  next to its healthy range with a ✓ / ▲ / ▼ flag and a sparkline over the
  band. Tap a card for the detail page:
  - **chips** to switch chore type, **period** (24h ... 1y / all) and
    **forecast** horizon (off, +1 week ... +1 year) - no dropdowns;
  - an **at-a-glance** block per metric (7-day average, the healthy range,
    "5 of 7 days in range", WHO percentile);
  - **charts** with a fixed y-axis beside a horizontally scrolling plot,
    the healthy band, and today marked (today is shown as a hollow point
    "so far" - it's unfinished, so it isn't judged). Hover or tap any day
    for its exact value, age and healthy range;
  - **forecast**: with a horizon selected, the charts run on into the
    future. The healthy band continues (it's a function of the baby's age),
    and a dashed line projects your own numbers - per-day metrics assume
    the last 7 days continue, while weight and height keep tracking the same
    WHO percentile as the latest reading (or a straight line through recent
    readings if there's no birth date). A **Healthy ranges ahead** table
    lists the ranges, and where the forecast lands, a few dates out.
  A period never opens on blank axis: it starts at birth or at the first
  logged event, whichever is later.
- **Fully modular**: chore types are plugins under `app/chore_types/`.
  The frontend renders forms and charts generically from each type's
  field definitions - adding a new chore type requires no frontend
  changes. Built-in types: `diaper`, `feeding`, `sleep`, `pumping`,
  `weight`, `height`, `head`, `probiotic`, `bath`, `water`, and the ones
  started on demand in `app/chore_types/everyday.py`.
- **Autosave**: the log/edit modal saves on every field change (blur for
  text/number/date, immediately for checkboxes/selects, and on add/remove
  for checkpoint rows) - creating the event on the first change and
  updating it in place after that. The Save button is still there for
  reassurance (forces an immediate flush of anything not yet blurred);
  Close just dismisses the modal, since nothing is ever left unsaved.
  Delete only appears once an event has a first save to delete.
- **Multilingual (English/Ukrainian)**: a language switcher in Settings
  covers the dashboard, history, stats, settings, and the log/edit modal
  - including built-in chore type, field and quick-action labels, and
  event summaries. Custom chore types you add yourself are shown as-is
  (whatever language you typed them in). The choice persists in a cookie
  (`bm_lang`), so it survives reloads and re-visits.
- **Settings persist in cookies**: language and the Stats period and
  forecast selectors (`bm_stats_days`, `bm_stats_forecast`) and the
  Competition period (`bm_competition_period`) are remembered
  across visits via cookies rather than localStorage.
- **Per-person tracking**: every event is attributed to the person who is
  signed in, with a dropdown in the log/edit form to pick someone else for a
  one-off. People without a login can be added too. Deleting a person
  unassigns their past events rather than deleting them.
- **Competition tab**: who does the most. Every entry counts for the person
  it was logged as, so it only works if
  everyone signs in as themselves. The page has:
  - **Standings** with a podium and points - 3 / 2 / 1 for 1st / 2nd / 3rd
    in every category where at least two people are competing (a category
    only one person ever touches isn't a contest), plus each person's medal
    count - for **Today**, **7 days**, **30 days** or **All time**;
  - **Who leads what**: one table with the leader of every category *today,
    over the last 7 days and over the last 30 days* side by side (ties show
    both), and the overall leader of each period on top;
  - **By category**: ranked bars per chore type with medals, values and
    each person's share, for the selected period. Entries logged with no
    person are shown greyed and never take a place;
  - **Settings → Competition**: pick which categories - and which individual
    measures within them, e.g. switch off "Peed during the change" - count
    in the competition. (The Competition tab shows a "N categories switched
    off" note that jumps straight there.) This is a **household-wide** rule stored on the
    server, so every device shows the same competition (what is worth
    competing over shouldn't differ from phone to phone). Switched-off
    categories are also left out of the standings and points; anything new
    counts by default. Changes are merged rather than overwritten, so two
    people editing at once don't undo each other.
  A "category" is either the number of entries for a chore type or the
  total of one of its summable numeric fields (wet/dirty diapers, ml fed,
  minutes slept, ...); point-in-time readings like weight are left out,
  since summing weigh-ins isn't meaningful. "Today" means since local
  midnight; 7 and 30 days are rolling.
- **Instant sleep start/end**: "Start Sleep" / "End Sleep" log immediately
  at the current time with no popup, since that's almost always what's
  meant. A "+" next to it opens the regular modal instead, for logging a
  nap that already happened at a specific time.
- **Feeding one-tap checkpoints**: "🤱 Breast" / "🍼 Formula" / "🍽️ Meal"
  and the other buttons on the feeding card start (or append to the open session) a
  checkpoint stamped with that method and the current time, no popup - fill
  in the amount later the same way as any other quick-logged entry.
- **Line charts, not bars**: Stats charts are date-scaled line traces
  rendered at a fixed native pixel size (never squeezed to fit the
  container) - a long period scrolls horizontally instead of shrinking
  text down to unreadable, which is what a bar chart stretched to "100%"
  width used to do over 90+ days.

## Run with Podman

```bash
mkdir -p data
podman build -t babymonitor -f Containerfile .
podman run -d --name babymonitor \
  -p 8000:8000 \
  -v ./data:/data:Z \
  --restart unless-stopped \
  babymonitor
```

Or with `podman-compose` (uses `podman-compose.yml`):

```bash
podman-compose up -d --build
```

Then open `http://<server-ip>:8000` on your phone or laptop.

Data is stored in `/data`: the SQLite file `babymonitor.db` and the `media`
folder with photos and videos. It is persisted via the `./data` bind mount -
back that folder up.

## Home Assistant custom integration (HACS)

The recommended way to use Baby Monitor from Home Assistant is the
custom integration in [`custom_components/babymonitor`](custom_components/babymonitor),
installable and updatable through [HACS](https://hacs.xyz) as a custom
repository. It talks to your server's existing REST API - no changes on
the server side - and gives you:

- **Sensors** (visualize): a "last event" sensor per chore type (state =
  human summary like "🍼 Formula 90ml", full event JSON in attributes), a
  "next due" timestamp sensor, one sensor per numeric field's running
  total for today (with `state_class: measurement`, so HA keeps long-term
  statistics automatically), and a baby-age sensor.
- **Buttons** (control): one button per configured quick action (exactly
  the ones on the app's dashboard - "💧 Wet", "Formula +10ml", etc.), plus
  Start/End buttons for session-based types like sleep. Drop them on a
  dashboard or trigger them from automations (an NFC tag by the changing
  table, a physical button, a voice command).
- **Services** (add/change entries generically): `babymonitor.log_event`,
  `babymonitor.update_event`, `babymonitor.delete_event`,
  `babymonitor.quick_action`, and `babymonitor.refresh` - for anything
  the fixed buttons don't cover, e.g. logging a weight reading with a
  value from a Bluetooth scale, from an automation.

### Install via HACS

1. HACS → the "⋮" menu (top right) → **Custom repositories**.
2. Repository: `https://github.com/vaskivskyiI/babymonitor`, category:
   **Integration**. Add.
3. Find **Baby Monitor** in HACS → Integrations, install it, restart Home
   Assistant.
4. Settings → Devices & Services → **Add Integration** → search "Baby
   Monitor" → enter your server's URL (e.g. `http://192.168.1.50:8000`) and
   an API key from MyChild (Settings → My account → API keys). With several
   children it asks which one; add the integration again for each other child.

HACS will offer updates here the same way it does for any other custom
integration, whenever a new release is tagged on the repository.

### Example: NFC tag / dashboard button that logs a wet diaper

Every quick action becomes a `button` entity automatically - e.g.
`button.baby_monitor_diaper_wet` - so this needs no YAML at all: assign
the entity directly to a dashboard tile or an NFC tag automation's
action. For anything a quick action doesn't cover, call a service
instead:

```yaml
service: babymonitor.log_event
data:
  chore_type: weight
  data:
    weight_g: "{{ states('sensor.baby_scale') | float }}"
```

See [`custom_components/babymonitor/services.yaml`](custom_components/babymonitor/services.yaml)
for the full service reference (also visible in Home Assistant's
Developer Tools → Actions, with autocomplete).

### Prefer no custom component? Raw REST also works

Everything below (`rest:` sensors and `rest_command:`) works with
stock Home Assistant and no HACS install, if you'd rather not add a
custom integration.

Every request needs an API key (Settings → My account → API keys). Put it into
Home Assistant's `secrets.yaml`, including the word `Bearer`:

```yaml
mychild_auth: "Bearer mck_..."
```

### Reading status + history into HA (`rest` sensors)

`GET /api/status/{key}` returns the last event, next-due time, an
"active session" flag, and today's totals for every numeric field of
that chore type - one poll gets you everything for a sensor group. Add
`state_class: measurement` on numeric sensors and `device_class:
timestamp` on time sensors so HA's recorder keeps long-term statistics
(history graphs, `statistics` card, etc.), not just the current state.

```yaml
rest:
  - resource: http://<server-ip>:8000/api/status/diaper
    headers:
      Authorization: !secret mychild_auth
    scan_interval: 300
    sensor:
      - name: "Baby last diaper change"
        value_template: "{{ value_json.last_event.timestamp }}"
        device_class: timestamp
      - name: "Baby next diaper due"
        value_template: "{{ value_json.next_due }}"
        device_class: timestamp
      - name: "Baby wet diapers today"
        value_template: "{{ value_json.today.pee | default(0) }}"
        state_class: measurement
      - name: "Baby poopy diapers today"
        value_template: "{{ value_json.today.poop | default(0) }}"
        state_class: measurement

  - resource: http://<server-ip>:8000/api/status/feeding
    headers:
      Authorization: !secret mychild_auth
    scan_interval: 300
    sensor:
      - name: "Baby last feeding"
        value_template: "{{ value_json.last_event.timestamp }}"
        device_class: timestamp
      - name: "Baby next feeding due"
        value_template: "{{ value_json.next_due }}"
        device_class: timestamp
      - name: "Baby feeding in progress"
        value_template: "{{ value_json.active_session_event_id is not none }}"
      - name: "Baby breast milk today"
        value_template: "{{ value_json.today.total_breast_amount_ml | default(0) }}"
        unit_of_measurement: "ml"
        state_class: measurement
      - name: "Baby formula today"
        value_template: "{{ value_json.today.total_formula_amount_ml | default(0) }}"
        unit_of_measurement: "ml"
        state_class: measurement

  - resource: http://<server-ip>:8000/api/status/weight
    headers:
      Authorization: !secret mychild_auth
    scan_interval: 3600
    sensor:
      - name: "Baby weight"
        value_template: "{{ value_json.last_event.data.weight_g }}"
        unit_of_measurement: "g"
        state_class: measurement
      - name: "Baby weight last measured"
        value_template: "{{ value_json.last_event.timestamp }}"
        device_class: timestamp

  - resource: http://<server-ip>:8000/api/profile
    headers:
      Authorization: !secret mychild_auth
    scan_interval: 3600
    sensor:
      - name: "Baby age"
        value_template: "{{ value_json.age_days }}"
        unit_of_measurement: "d"
        state_class: measurement
```

Copy the `diaper` block's pattern for `sleep`, `pumping`, `height`
(`value_json.last_event.data.height_cm`), `probiotic` (its `next_due`
is exactly "when the once-a-day dose is next expected"), or any other
chore type you add - `GET /api/chore-types` tells you each type's field
names/units, and every numeric field also appears under `today.<field>`.

### Triggering events from HA (`rest_command`)

Every chore type is logged the same way: `POST /api/events` with
`{"chore_type": "<key>", "data": {...}, "timestamp": "<optional ISO8601>"}`.
Omit `timestamp` to use "now". A few ready-to-use examples:

```yaml
rest_command:
  # Diaper - wet only / poopy only / both, with "happened during the change" flags
  log_diaper_wet:
    url: http://<server-ip>:8000/api/events
    method: POST
    headers:
      Authorization: !secret mychild_auth
    content_type: "application/json"
    payload: '{"chore_type": "diaper", "data": {"pee": true, "poop": false}}'

  log_diaper_poop:
    url: http://<server-ip>:8000/api/events
    method: POST
    headers:
      Authorization: !secret mychild_auth
    content_type: "application/json"
    payload: '{"chore_type": "diaper", "data": {"pee": false, "poop": true}}'

  log_diaper_both:
    url: http://<server-ip>:8000/api/events
    method: POST
    headers:
      Authorization: !secret mychild_auth
    content_type: "application/json"
    payload: '{"chore_type": "diaper", "data": {"pee": true, "poop": true}}'

  # Weight - value comes from an HA input_number (e.g. a Bluetooth scale integration)
  log_weight:
    url: http://<server-ip>:8000/api/events
    method: POST
    headers:
      Authorization: !secret mychild_auth
    content_type: "application/json"
    payload: '{"chore_type": "weight", "data": {"weight_g": {{ states("input_number.baby_scale") | float }} }}'

  # Feeding - starts a brand-new feeding session with one checkpoint (see
  # the note below for appending to an already-open session instead).
  log_feeding_bottle:
    url: http://<server-ip>:8000/api/events
    method: POST
    headers:
      Authorization: !secret mychild_auth
    content_type: "application/json"
    payload: >
      {"chore_type": "feeding", "data": {"entries": [{"timestamp": "{{ now().isoformat() }}", "method": "formula", "amount_ml": {{ states("input_number.bottle_ml") | int }} }]}}

  # Sleep - start creates a new event; ending it requires knowing which
  # event is open (see /api/status/sleep's open_event_id), so "end" is a
  # PUT to that event's id, e.g. from a templated rest_command/script:
  #   PUT /api/events/{{ open_event_id }}  {"data": {"ended_at": "{{ now().isoformat() }}"}}
  log_sleep_start:
    url: http://<server-ip>:8000/api/events
    method: POST
    headers:
      Authorization: !secret mychild_auth
    content_type: "application/json"
    payload: '{"chore_type": "sleep", "data": {}}'

  log_pumping:
    url: http://<server-ip>:8000/api/events
    method: POST
    headers:
      Authorization: !secret mychild_auth
    content_type: "application/json"
    payload: '{"chore_type": "pumping", "data": {"amount_ml": {{ states("input_number.pump_ml") | int }} }}'
```

Call these from a script, automation, or a dashboard button
(`rest_command.log_diaper_wet` etc).

Note on **appending a checkpoint to an already-open feeding** from HA:
`POST /api/events` always creates a brand-new event, so
`log_feeding_bottle` above starts a *separate* feeding rather than
joining one in progress. `PUT /api/events/{id}` replaces the whole
`data.entries` array, so appending correctly means read the existing
entries, add one, then write the whole list back - a genuine
read-modify-write that plain `rest_command` templating can't do safely
on its own (no atomic "append"). If you want this fully automated from
HA, the reliable way is a small `pyscript`/`python_script` that does a
GET on `/api/events/{active_session_event_id}`, appends an entry to
`data.entries`, and PUTs it back; otherwise, use the app's own "+ Add
checkpoint" button for that part and let HA handle the rest (reminders,
one-shot logs, weight, etc).

### Baby profile from HA

`PUT /api/profile` with `{"birth_date": "2026-05-01", "name": "...",
"timezone": "Europe/Ljubljana"}` lets you set the birth date from HA
too (e.g. once, from a script), though it's normally a one-time setup
done in the app's Settings tab.

## API overview

Send `Authorization: Bearer <API key>` with every request. (The web page uses a
session cookie instead and must add `X-Requested-With: MyChild` to changes.)

A request is about one child: add `?child_id=` or an `X-Child` header, otherwise
it is the first one. Times without an offset are in the household's time zone,
and entries in the future are refused.

- `GET /api/children`, `POST /api/children` `{name, birth_date?, birth_time?, birth_weight_g?, birth_length_cm?, sex?, country?}`, `DELETE /api/children/{id}` (only without records)

- `GET /api/auth/state`, `POST /api/auth/setup` / `login` / `logout` / `password`, `GET /api/auth/tokens`, `DELETE /api/auth/tokens/{id}`, `POST /api/auth/keys`, `POST /api/auth/calendar`, `GET/POST /api/auth/accounts`, `PUT/DELETE /api/auth/accounts/{id}` - logins; apart from `state`, browser sign-in only, not available to API keys
- `GET /api/chore-types?include_disabled=` - list chore types (built-in + custom) with field schemas, in display order; also how many entries each has (`records`, `first_at`, `last_at`), whether it fits the age, a suggestion (`hint`) and which buttons are `shown`
- `POST /api/chore-types` - create a custom chore type `{key, label, icon, fields, interval_minutes?}`
- `PUT /api/chore-types/{key}/definition` - edit a custom chore type's label/icon/fields/interval
- `PUT /api/chore-types/{key}/meta` - rename/re-icon any chore type (built-in or custom), or start/pause it with `enabled`; a pause may have an end, `until: "YYYY-MM-DD"`
- `GET /api/chore-types/presets` - sets for a stage of life, with what each would `start` and `pause` now; `POST /api/chore-types/switch` `{start: [keys], pause: [keys], until?}` - several at once
- `GET /api/chore-types/{key}/merge` - kinds that one of your own can be merged into; `POST` `{into}` - moves its entries there and removes it
- `GET /api/products/{probiotic|vitamin_d}` - products with their use; `POST`, or `PUT`/`DELETE` `/{id}` `{name, amount?, unit, contains: [keys], in_use, replaces}`; `POST /api/products/{kind}/mark` `{product, amount?, since?, until?, overwrite?}` - says which one past entries were. An entry's `data` holds `product` and `amount`; without them, the product in use is filled in. What comes from another entry has `data.from_event`
- `GET /api/foods` - every food written down in a feeding, with first and last day, how often, the health record about it and a noted `allergy`; `GET /api/foods/stats` - variety by week, favourites, often left, new, worth trying again, and milk feeds and meals per day by month
- `PUT /api/foods/names` `{name, same_as, different?}` - count `name` as `same_as` (`null`: on its own again); with `different: true` the pair isn't suggested again
- `GET /api/meal-plan?since=&days=` - planned meals by day, with the entry each was recorded with; `PUT /api/meal-plan/{date}/{breakfast|lunch|dinner|snack}` `{food}` (empty: off the plan); `POST /api/meal-plan/copy` `{since}` - fills empty meals of that week from the week before
- `PUT /api/chore-types/presets/{key}/seen` - don't suggest this set again
- `PUT /api/chore-types/{key}/buttons` `{key, show}` - `show` is `auto` (by use), `always` or `never`; `PUT /api/chore-types/{key}/hint` `{do: "start"|"pause"}` - wave a suggestion off
- `POST /api/chore-types/reorder` - `{keys: [...]}` in the desired display order
- `DELETE /api/chore-types/{key}` - delete a custom chore type and its events (built-ins can only be paused)
- `POST /api/chore-types/{key}/quick-actions` / `PUT .../{action_id}` / `DELETE .../{action_id}` - manage configurable quick actions for entries-based chore types: `{label, mode: "increment"|"absolute"|"log", match_field, match_value, target_field?, value?}` - mode `"log"` (target_field/value unused) just appends a new checkpoint stamped `match_field: match_value`, e.g. feeding's default Breast/Formula/Pumped buttons
- `PUT /api/chore-types/{key}/settings` - partial update of `{interval_minutes?, session_window_minutes?, reminder_enabled?, push_lead_minutes?}`; only the fields you send change
- `PUT /api/chore-types/{key}/next-due` - `{due_at}` overrides the next reminder time for the current cycle only (`null` clears it); reverts once the next event is logged. `GET /api/status` reports `next_due_overridden` and `reminder_enabled` (`next_due` is `null` while a reminder is off)
- `GET /api/push/config` (VAPID public key), `POST /api/push/subscribe` / `POST /api/push/resubscribe` / `POST /api/push/unsubscribe` / `POST /api/push/state` / `PUT /api/push/preferences` `{endpoint, muted_types?, lang?}` - Web Push device registration and per-device chore choices
- `POST /api/push/test` `{endpoint, delay_seconds?}` - send a test push now, or after up to 600 s; `POST /api/push/ack` `{sid, nid}` - the service worker's delivery receipt; `GET /api/push/status` - checker health, per-chore schedule (`notify_at`, `state`: scheduled / sent / missed / off, `received`) and the recent delivery log
- `GET /api/profile` / `PUT /api/profile` (partial updates supported) - baby's name, birth date, hour (`birth_time`, HH:MM), weight and length (`birth_length_cm`) at birth, sex (`"boy"`/`"girl"`/null - selects the WHO growth curves), timezone (auto-synced from the browser; drives age display and day-bucketing)
- `GET /api/people` / `POST /api/people` / `PUT /api/people/{id}` / `DELETE /api/people/{id}` - manage household members events can be attributed to; deleting one unassigns (not deletes) their past events
- `POST /api/events` - log an event `{chore_type, timestamp?, data, notes?, person_id?, client_uid?}`; sending the same `client_uid` (32 hex digits, made up by you) again returns the first entry instead of adding another
- `GET /api/likely-next` - when the next feed and sleep are to be expected by habit; `GET /api/rhythm?months=12` - bedtime (minutes of the day, past 1440 after midnight), waking up, sleep, naps, night wake-ups and feeds by month
- `GET /api/week?monday=` - one week against the one before (default: the last complete week); `GET /api/siblings` - growth, milestones and photos of all children by age in days
- `GET /api/events?chore_type=&since=&until=&limit=&person_id=&q=&before_id=` - list events, newest first; `chore_type` takes several separated by commas, `person_id=0` means nobody, `q` searches the notes, and `before_id` continues after the last entry of the previous answer
- `GET/PUT/DELETE /api/events/{id}` - fetch/edit/delete a single event
- `GET /api/status` / `GET /api/status/{key}` - last event, next due time, active session id, `open_event_id` (for start/end types like sleep), and today's totals per numeric field
- `GET /api/stats/{key}?days=90&forecast_days=0` (or `all_time=true`) - daily aggregation for charts, zero-filled for every calendar day from birth / the first logged event. Each day has `count`, one value per numeric field, `age_days`, and the healthy range for that date as `<field>_ref_min` / `_ref_max` (plus `_ref_mid` for WHO curves); `count` covers events per day (feeds/day for `feeding`). Today is flagged `partial: true`. With `forecast_days` > 0 the list runs on into the future (`future: true`, ranges only) and `forecast` holds a projection per metric. Also: `references` (source label/url per metric), `latest` (last weight/height reading with `percentile`/`z` when the profile has a sex), `has_guidance`, and `growth_rate` for `weight`. For a paused type the days end with its last entry (`paused_since`)
- `GET /api/competition` - everything the Competition tab shows, for all periods at once: `people`, `chore_types[].boards[]` (a board is a ranking: `<key>:count` or `<key>:<field>`) and `scores[period][board][person id | "unassigned"]` for `period` in `today` / `7` / `30` / `all`, plus `hidden` (board ids the household switched off)
- `PUT /api/competition/hidden` `{hide?: [board ids], show?: [board ids]}` - switch boards off / on for everyone; set-based so concurrent edits merge. Returns the full `hidden` list
- `GET /api/calculators/feeding?age_days=&weight_g=` - suggested feeding amounts/interval for an age (defaults to the profile's age and latest weight if omitted)

Interactive OpenAPI docs are available at `/docs` (after signing in).

### Milestones, moments and media

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/milestones` | Typical milestones (with the recorded moment, if any) and custom ones |
| PUT | `/api/milestones/{key}/hidden` | `{"hidden": true}` - stop suggesting one |
| GET / POST | `/api/moments` | List (`kind`, `since`, `until`, `deleted`) / create; `{"catalog_key": "walks"}` records a typical milestone today |
| GET / PUT / DELETE | `/api/moments/{id}` | Read, change the fields sent, delete (restorable) |
| POST | `/api/moments/{id}/restore` | Undo a delete |
| POST | `/api/media` | Upload: raw file as body, `X-Filename` header; use the returned `uid` in a moment's `media` list. With your own `X-Upload-Id` (32 hex digits) sending it again stores nothing twice; `uid` does the same for a moment |
| GET | `/api/media/{uid}/info` | Has an upload arrived? |
| POST | `/api/media/known` | `{"files": [{"name", "size"}]}` - positions of those that are in a saved entry already |
| GET | `/api/media/{uid}`, `/view`, `/thumb` | Original, screen-sized copy, thumbnail |
| GET / POST | `/api/traditions` | Yearly days; add `{"name", "icon", "day", "child_id", "photo_idea"}` (`child_id` `null`: the family). `day`: `05-14`, `05-2-7` (2nd Sunday of May; 5 = last), `easter+39`, `pascha-7` or `birthday` |
| PUT / DELETE | `/api/traditions/{id}` | Change or remove one |
| GET | `/api/years` | Each occasion with its years and the ids of their moments |
| GET | `/api/story`, `/api/calendar?year=&month=` | Monthly chapters and highlights; entries per day |
| GET / POST | `/api/backup`, `/api/import` | Full zip; import a zip or old database (raw body, `X-Filename` header) |
| GET | `/api/backup?logins=true` | The zip with accounts, devices and keys |
| POST | `/api/restore` | Unpack and check a backup (raw body, `X-Filename` header); answers with its `id` and contents |
| POST / DELETE | `/api/restore/{id}` | Replace everything by it / discard it |
| GET | `/api/restore` | The states kept from before earlier restores |
| GET | `/api/totals` | Everything recorded so far, added up per kind; `?start=2026-01-01&end=2026-01-31` for a time |
| GET | `/api/totals/months?key=feeding` | One kind per calendar month; `&by=age` per month of age |
| GET | `/api/month?month=2026-12` | A month to look back on; default: the last full one |
| PUT | `/api/month?month=2026-12` | Own `words` and `photos` (file ids) for it; `month=life-0` in both for the first year of life |
| GET | `/api/ebook?part=life-0` | The electronic book: a year of life, a year (`2026`) or a month (`2026-12`) |
| GET / PUT | `/api/nightly` | The nightly backups: settings, state and kept copies |
| POST | `/api/nightly/run` | Make one now |
| POST | `/api/nightly/{name}/prepare` | Check a kept copy; answers like `POST /api/restore` |
| GET / PUT | `/api/book` | What was left out of the photo book, its order, captions, full pages, dedications and look |

For people who are signed in, not for API keys: `GET` / `POST /api/shares`
(`part`, `name`, `days`, `like_book`) and `DELETE /api/shares/{id}` for the
private links, which open at `/shared/{token}`.

### Immich

For people who are signed in, not for API keys: `GET /api/immich` (address,
connected or not), `PUT /api/immich/url`, `PUT /api/immich/key`,
`GET /api/immich/assets?page=&album=&person=&since=&until=&kind=`, `/assets/{id}/thumb`, `/preview`, `/video`, `/albums`,
`/people`, `/suggestions?before=&person=`, `/occasions?before=&person=`, `/days?page=&person=`,
`POST /api/immich/suggestions/{moment_id}/dismiss`, `POST /api/immich/occasions/dismiss`
`{"key", "year"}`, and `POST /api/immich/link` `{"id", "uid"?}`, which returns a file
like `POST /api/media` does.

### Health

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | All records, plus the teeth with their typical ages (`deleted=true`: the restorable ones) |
| POST | `/api/health/records` | `{kind, name?, date?, end_date?, at?, parent_uid?, data, notes?, person_id?, media?}`; `kind` is `vaccine`, `illness`, `medicine`, `dose`, `temperature`, `tooth`, `appointment`, `allergy` or `food`. With a `uid` of your own, sending it again adds nothing |
| PUT / DELETE | `/api/health/records/{id}` | Change the fields sent (`data` as a whole), delete |
| POST | `/api/health/records/{id}/restore` | Undo a delete |
| PUT | `/api/health/schedule` | `{"country": "SI"}` - whose vaccination calendar `GET /api/health` returns (`null`: none) |
| PUT | `/api/health/schedule/{key}` | `{"skipped": true}` - cross a dose out for this child |
| POST | `/api/health/schedule/links` | `{"links": {"<record id>": "<dose key>"}}` - answer the `suggestions` of `GET /api/health`; `null` = none of them |

Record a dose now with `{"kind": "dose", "parent_uid": "<uid of the medicine>"}`.
It answers 409 if that is too early; add `"confirm": true` to record it anyway.
What `data` may hold per kind is defined in [app/health.py](app/health.py).

## Reference ranges used

Every band on the Stats charts comes from commonly-cited pediatric
guidance, keyed to the baby's age in days (via the birth date set in
Settings) and interpolated day by day:

- **Weight and height**: the [WHO Child Growth Standards](https://www.who.int/tools/child-growth-standards/standards)
  (weight-for-age and length/height-for-age, birth to 5 years), shown as
  -2 to +2 standard deviations (roughly the 3rd-97th percentile) with the
  median as a dotted line. The full LMS tables live in
  `app/growth_data.py`, generated from WHO's official spreadsheets by
  `scripts/gen_growth_data.py`; percentiles are computed from them
  exactly. WHO curves differ by sex, so without one set in Settings the
  band is the envelope of both. A reading inside the band isn't a
  diagnosis and one outside it isn't either - the *trend* across visits
  matters more, so weigh on the same scale and check with your pediatrician.
- **Wet diapers/day**: day 1: 1-2, days 2-3: 2-4, day 4: 4-6, day 5+: 6-8
  ([AAP / HealthyChildren.org](https://www.healthychildren.org/English/ages-stages/baby/diapers-clothing/Pages/default.aspx)).
- **Poopy diapers/day**: roughly 1-4/day in the first month (breastfed
  babies are often at the higher end, formula-fed at the lower end);
  after ~6 weeks frequency can drop a lot and still be normal
  ([AAP - Pooping By the Numbers](https://www.healthychildren.org/English/ages-stages/baby/Pages/Pooping-By-the-Numbers.aspx)).
- **Weight gain**: ~20-40 g/day at 0-3 months, ~15-25 g/day at 3-6 months,
  ~7-15 g/day at 6-12 months
  ([WHO weight-for-age guidance, via Mayo Clinic](https://www.mayoclinic.org/healthy-lifestyle/infant-and-toddler-health/expert-answers/infant-growth/faq-20058037)).
- **Sleep per day** (naps included): 14-17 h up to ~4 months, 12-16 h at
  4-12 months, 11-14 h at 1-2 years, 10-13 h at 3-5 years
  ([AASM/AAP consensus, Paruthi 2016](https://jcsm.aasm.org/doi/10.5664/jcsm.5866);
  the 0-3 month figure is the National Sleep Foundation's).
- **Food per day and feeds per day**: from the age-based feeding
  guidance below. Note the food band only means something if amounts are
  actually logged (weighed feeds, bottles) - un-weighed breastfeeds read
  as "low".

The feeding calculator (Stats tab) uses the same age-based guidance for
amount per feed/day, feeds per day, and interval - see
[Pampers' AAP-based feeding chart](https://www.pampers.com/en-us/baby/feeding/article/baby-feeding-schedule)
and [KellyMom's milk-intake-by-age guide](https://kellymom.com/bf/pumpingmoms/pumping/milkcalc/),
plus the AAP's ~2.5oz-per-lb-per-day rule of thumb for formula. Edit
`app/feeding_guidance.py` to adjust.

These are rough guides for a full-term, otherwise-healthy baby, **not
medical advice** - every baby is different, and you should talk to your
pediatrician about anything specific to yours. The source and this
disclaimer are shown next to each chart. To adjust or add ranges, edit
`app/reference_ranges.py`. Forecasts are extrapolations of recent numbers,
not predictions of growth.

## Adding a new chore type

**From the app, no code needed:** Settings → What we record → "+ Our own" - give
it a label, icon, optional reminder interval, and a few fields. This
covers most simple trackers (a checkbox, a number, a dropdown). It's
stored in the database (`custom_chore_types` table) and merged into the
same registry as the built-in types at request time - it shows up on the
Dashboard/History/Stats exactly like any other type, just without
sessions/start-end/derived-stats behavior (those need code, below).

**In code**, for anything needing custom logic (sessions, start/end,
derived fields, extra stats series): create `app/chore_types/mytype.py`:

```python
from app.chore_types.base import ChoreType, FieldDef, register

@register
class MyChoreType(ChoreType):
    key = "mytype"
    label = "My Chore"
    icon = "🧴"
    default_interval_minutes = 60  # or None for no reminder

    fields = [
        FieldDef(name="amount", label="Amount", type="number", unit="ml", numeric_stat=True),
        FieldDef(name="notes", label="Notes", type="textarea"),
    ]

    def summarize(self, data: dict) -> str:
        return f"🧴 {data.get('amount', '')}ml"

    # optional: fill in computed fields; `timestamp` is the event's own time
    # def compute_derived(self, data: dict, timestamp: datetime) -> dict:
    #     return data
```

Then add the import to `load_builtin_types()` in
`app/chore_types/base.py`. The dashboard card, log form, history entries,
and stats charts appear automatically - no other changes needed.

What it is offered for: `group` and `about` (its place and line in the list),
`ages` (months it is usual at), `optional = True` (off until somebody starts
it), `suggest_ages` (when Today suggests it), `starter_ages` (on from the start
for a new child of that age), `idle_days` (after how long without entries
pausing is suggested) and `adaptive_actions = True` (buttons follow use). Within
`entry_fields`, `show_for=[...]` limits a field to some values of the choice.

Supported field types: `text`, `number`, `boolean`, `select`, `textarea`,
`number_list`, `datetime` (a single date/time picker, separate from the
event's own timestamp - used by `sleep`'s `ended_at`), `entries` (a
repeatable list of timestamped mini-records, each described by its own
`entry_fields` - used by `feeding` for checkpoints and `pumping` for
sub-steps). Within `entry_fields`, set `carry_from="<other field name>"`
on a field to have it pre-filled from the *previous* entry's value for
that field when you add a new one - `feeding` uses this so each
sub-step's "weight before" defaults to the last sub-step's "weight
after". Mark a field `computed=True` to have it appear in history/stats
without being user-editable (filled in by `compute_derived()`, which
receives the event's own `(data, timestamp)`). Set
`session_window_configurable = True` and
`default_session_window_minutes` on a `ChoreType` to get the "add
checkpoint to the same event" dashboard behavior for session-style
chores (e.g. `feeding`).

For a **start/end** chore type (log a start, then log an end, with a
derived duration - like `sleep`), set `has_start_end = True`, add a
`datetime` field for the end time, override `is_open(data)` to report
whether that field is still unset, and compute the duration in
`compute_derived()` from `timestamp` (the start) to the end field. The
dashboard automatically shows "Start X" / "End X" instead of "Log now"
for such types, based on `GET /api/status`'s `open_event_id`.

`numeric_stat=True` includes a field in stats/`today` aggregation
(booleans count as 0/1, e.g. diaper's `pee`/`poop`). `stat_agg` controls
how same-day values combine: `"sum"` (default - amounts, counts),
`"avg"`, or `"last"` (e.g. `weight`'s `weight_g` - a reading isn't
additive). Override `stats_extra(events, tz, profile)` for derived
series that aren't a simple per-day aggregate - `weight` uses it to
compute a weight-gain-rate series, a linear trend extrapolation, and an
"ideal" age-based trajectory band.

By default a numeric_stat value is attributed entirely to the day the
event *started* - correct for discrete events (a diaper change, a
feeding). For a chore type with a real duration that can cross midnight,
override `split_across_days(data, start, tz)` to return
`{date_iso: {field_name: contribution}}`, splitting the value
proportionally by how much actually falls on each calendar day instead -
`sleep` uses this so an overnight nap counts correctly on both days in
Stats and in the dashboard's "today" totals, while the event itself
(the "1 sleep" count) still belongs to the day it started.

Override `next_due(last_timestamp, interval_minutes, tz)` for a reminder
that isn't a simple rolling interval - `probiotic` uses it to reset at
the start of the next *calendar day* (in the profile's timezone) rather
than exactly 24h after the last dose. Pair it with
`interval_configurable = False` and a `fixed_reminder_note` string so
Settings shows something more informative than "no reminder" for a type
that has a real, just non-numeric, reminder rule.

## Local development (without Podman)

```bash
python -m venv .venv && . .venv/Scripts/activate  # or source .venv/bin/activate
pip install -r requirements.txt
DB_PATH=./data/babymonitor.db uvicorn app.main:app --reload
```

Tests:

```bash
pip install pytest pytest-xdist httpx
python -m pytest -n auto tests
```

GitHub runs them after every push ([tests.yml](.github/workflows/tests.yml)).
