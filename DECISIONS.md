# Decisions

A short record of the important choices in this project and why they were made.
Each entry: the decision, the alternatives, and the reason. Add a new entry
whenever you make a choice you might be asked about later.

---

## 1. Python as the language

- **Alternatives:** JavaScript/TypeScript (Node.js), Java.
- **Why:** Python is quick to read and write, which keeps the focus on the bot's
  behaviour rather than boilerplate. It also has the most mature Telegram
  library (below).

## 2. python-telegram-bot (v22) as the Telegram library

- **Alternatives:** aiogram, pyTelegramBotAPI, calling the Telegram HTTP API by hand.
- **Why:** It is the most widely used Python library for Telegram bots, is well
  documented, and has a built-in `ConversationHandler` for multi-step flows
  like "pick group, then exercise, then log sets". That saves writing our own
  state machine.

## 3. SQLite for storage

- **Alternatives:** PostgreSQL, MongoDB, a JSON file.
- **Why:** SQLite is a full SQL database stored in a single file, built into
  Python, with no server to install or pay for. Workout logs are small and
  relational (exercises have many sets), which suits SQL. If the bot ever needs
  many users on a hosted server, the SQL can move to PostgreSQL with few changes.
  A JSON file was rejected because it gets corrupted easily and is slow to search.

## 4. Polling instead of webhooks

- **Alternatives:** Webhooks, where Telegram pushes each message to our server.
- **Why:** Polling works on any laptop with no public URL or HTTPS certificate.
  Webhooks are more efficient at scale and can be switched to later.

## 5. Bot token in a `.env` file, never in code

- **Why:** The token gives full control of the bot. Keeping it in a git-ignored
  `.env` file lets the repository be public (for a portfolio) without leaking it.
  `.env.example` shows what variables are needed without real values.

## 6. Automated tests with pytest, run by GitHub Actions

- **Why:** Tests catch mistakes before they reach the bot, and running them on
  every pull request shows reviewers (and recruiters) that the code works.

## 7. Fixed muscle groups, user-named exercises

- **Alternatives:** Let users create their own muscle groups too.
- **Why:** A fixed list (Chest, Back, Legs, Shoulders, Arms, Core) keeps the
  first screen consistent and makes future stats ("volume per muscle group")
  easy. Exercise names vary a lot between people, so those are user-defined.
  Names are unique per user and group, ignoring capitals, to avoid duplicates
  like "Bench Press" and "bench press".

## 8. Every query is filtered by the Telegram user id

- **Why:** Many people can use the same bot. Each exercise row stores the
  Telegram `user_id`, and every read checks it, so users only ever see and log
  to their own exercises, even if someone crafts a fake button press.

## 9. Inline buttons plus a ConversationHandler

- **Alternatives:** Typed commands like `/add chest bench press`.
- **Why:** Buttons are faster on a phone mid-workout and impossible to mistype.
  The ConversationHandler tracks which step each user is on. Old buttons from a
  finished conversation show "This menu has expired" instead of silently
  doing nothing.

## 10. How sets are typed: "weight reps"

- **Alternatives:** Ask for weight and reps in two separate messages; number
  buttons for reps.
- **Why:** One short message per set is the fastest thing to type between
  sets. The parser accepts the common ways people write it (`60 10`, `60x10`,
  `60kg x 10`) and gives a clear message on a typo instead of saving bad data.
- **Single set** stays ready for the next set after saving, so logging a whole
  exercise is just "send, send, send, Done".
- **Multiple sets** go one per line in one message, and the bot shows a summary
  to confirm before saving, because a bigger message has more room for typos.
  Possible future shortcut: `60 x 10,10,8` for the same weight.

## 11. Weights in kg as decimals, times in UTC

- **Why:** Plates like 1.25 kg need decimals, so weight is a `REAL`. Storing
  times in UTC is the standard way to avoid timezone bugs; convert to local
  time only when displaying. A kg/lb setting can be added later.

## 12. Testing handlers with fake Telegram objects

- **Why:** Real Telegram calls are slow and need a token. The tests use small
  stand-in objects that record what the bot would reply, so the whole
  conversation (single set, multiple sets, cancel, done) is checked in under a
  second on every pull request.

## 13. Railway for deployment

- **Alternatives:** Vercel, a paid VPS, a Raspberry Pi at home.
- **Why:** The bot needs a process that runs continuously (it polls Telegram
  in a loop), not a serverless platform like Vercel, which is built for
  short-lived web requests and would kill a long-running program. Railway
  deploys straight from GitHub on a free tier, with no server to configure
  by hand, which fits a small single-user bot. A VPS gives more control but
  needs manual Linux setup.
- **Caveat:** Railway's default filesystem is wiped on every deploy, so the
  SQLite file needs a mounted Volume (see README) to persist. This is a
  good first lesson in the difference between a server's disk and a
  server's deployments.

## 14. A separate /history conversation, not more steps in /log

- **Alternatives:** Fold editing into the /log flow (e.g. edit button right
  after logging a set).
- **Why:** /log is for quickly adding new sets mid-workout; /history is for
  reviewing and fixing things afterwards. Keeping them as two commands with
  two small `ConversationHandler`s (bot/handlers.py and bot/history.py) keeps
  each flow's states easy to read, instead of one large state machine
  handling both logging and editing.

## 15. Deleting an exercise deletes its sets too

- **Alternatives:** Keep orphaned sets, or block deletion while sets exist.
- **Why:** A set with no exercise would be meaningless to show anywhere.
  The database already enforces this with `ON DELETE CASCADE` (see
  bot/db.py), so deleting an exercise is guaranteed to clean up its sets in
  one transaction. The bot asks for confirmation and states how many sets
  will go with it, since this can't be undone.

## 16. One list of commands, not three

- **Alternatives:** Set Telegram's command menu by hand in @BotFather; keep
  the /help text as a separate hand-written string.
- **Why:** Telegram shows a "Menu" button with the bot's commands, but it
  only knows about them if the bot tells it (`set_my_commands`). Before this,
  that would have needed a manual step in @BotFather every time a command
  was added, easy to forget. Now `bot/main.py` has one `COMMANDS` list that
  builds both the /help text and the Menu, via `post_init` when the bot
  starts, so adding a command to that list is the only step needed.

## 17. Photo and note live on the exercise, not the set

- **Alternatives:** Attach a photo/note per logged set instead of per exercise.
- **Why:** The problem this solves is recognizing *which machine* an
  exercise refers to, that's a property of the exercise itself (it rarely
  changes between sets or workouts), not of any individual set. Keeping it
  on the exercise means setting it once and having every future set benefit,
  instead of re-attaching it each time you log.

## 18. A photo is stored as Telegram's own file_id, not downloaded

- **Why:** Telegram already hosts every photo sent to a bot and gives back a
  `file_id`, a short string that can be used to resend that exact photo
  later (via `send_photo`). Storing that string in SQLite means no image
  files, no disk space, and no extra server code to serve them; Telegram
  does the hosting. The tradeoff: the photo only works through this bot
  (you can't get an image URL from a file_id), which is fine since it's
  only ever shown back inside Telegram.

## 19. /export as a CSV, before building live sync into any one tool

- **Alternatives:** Build a live Notion integration first; build a
  generic "visualize your logs" web page.
- **Why:** A CSV opens in Notion, Google Sheets, or Excel, so it doesn't
  lock the bot (or the user) into one charting tool while the actual need
  ("see my logs somewhere with charts") was still being figured out. It's
  also a useful fallback/manual option even after live sync exists.

## 20. Live Notion sync is additive, not a replacement for /export

- **Alternatives:** Replace CSV export once Notion sync exists; require
  Notion to be configured for the bot to work at all.
- **Why:** Notion sync needs setup only the user can do (an integration
  token and a database id), so the bot must keep working normally without
  it: `Config.notion_token`/`notion_database_id` are optional, and every
  sync call is skipped when they're unset. `/export` stays as a manual,
  tool-agnostic backup either way.
- **How:** Every logged set gets its own Notion page (database properties:
  Exercise, Muscle Group, Weight (kg), Reps, Date, Note). The set's
  `notion_page_id` is stored in SQLite so editing a set updates that same
  page, and deleting a set (or its exercise) archives it, instead of
  leaving stale or duplicate rows in Notion. Notion calls use `httpx`
  directly rather than a Notion SDK, since the bot only ever needs three
  simple calls (create/update/archive a page).
