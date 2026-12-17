# Workout Tracker Bot

A Telegram bot for logging gym workouts with a few taps. Pick a muscle group,
pick (or add) an exercise, then log your sets as weight and reps.

See [RETROSPECTIVE.md](RETROSPECTIVE.md) for how this project went, built
entirely with Claude Code.

## Features

- **Muscle groups:** Chest, Back, Legs, Shoulders, Arms, Core
- **Your own exercises:** add exercises with your own names under each group
- **Two ways to log sets:**
  - *Single set:* send `60 10` (60 kg for 10 reps), one set at a time
  - *Multiple sets:* send all your sets in one message, one per line
- **Forgiving input:** `60 10`, `60x10`, `60kg x 10` and `62.5 6` all work
- **Workout summary** when you tap Done, e.g. `Bench Press: 60×10, 60×8`
- **Review, edit, and delete:** `/history` lets you browse everything you've
  logged, correct a mistyped set, delete a set, rename an exercise, or
  delete an exercise entirely
- **Tell machines apart:** optionally attach a photo and/or a short note to
  an exercise (e.g. "Cable station 2"), handy when the same exercise name
  means a different machine with a different weight profile
- **Charts elsewhere:** `/export` gives you a CSV for Notion/Sheets/Excel, or
  set up live Notion sync (see below) so every logged set appears in a
  Notion database automatically
- Everything is saved in a local SQLite database, with the date and time of each set

## How it works

```
/log
 └─ Choose a muscle group     [Chest] [Back] [Legs] ...
     └─ Choose an exercise    [Bench Press] [Incline DB Press] [➕ Add exercise]
         └─ Choose a mode     [Single set] [Multiple sets]
             └─ Send sets     60 10
```

Multiple-set entry looks like this. The bot shows a summary and asks you to
confirm before saving:

```
60 10
60 8
62.5 6
```

## Commands

- `/log` - log a workout (muscle group → exercise → sets)
- `/history` - review your logged exercises and sets; edit or delete any of them
- `/export` - download a CSV file of everything you've logged
- `/cancel` - stop whatever you're doing
- `/start` / `/help` - show the welcome message

These also appear in Telegram's "Menu" button next to the message box, the
bot registers them automatically on startup from the `COMMANDS` list in
`bot/main.py`, so adding a new command there is the only step needed.

## Run it yourself

You need Python 3.10 or newer and a Telegram account.

1. **Get a bot token.** In Telegram, message [@BotFather](https://t.me/BotFather),
   send `/newbot`, and follow the prompts. It gives you a token like
   `123456:ABC-DEF...`. Treat it like a password.
2. **Download the code.**
   ```bash
   git clone https://github.com/Mou-Jing/workout-tracker-bot.git
   cd workout-tracker-bot
   ```
3. **Create a virtual environment and install dependencies.**
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # macOS / Linux:
   source .venv/bin/activate

   pip install -r requirements.txt
   ```
4. **Add your token.** Copy `.env.example` to a new file named `.env` and paste
   your token after `TELEGRAM_BOT_TOKEN=`. `.env` is listed in `.gitignore`, so
   it never gets committed.
5. **(Optional) Set up live Notion sync.** See "Sync to Notion" below, then
   add `NOTION_TOKEN` and `NOTION_DATABASE_ID` to your `.env` the same way.
   Leave them out and the bot works exactly as before, just without sync.
6. **Start the bot.**
   ```bash
   python -m bot.main
   ```
   Open your bot in Telegram and send `/start`. Stop the bot with `Ctrl+C`.

## Sync to Notion

Every set you log can automatically appear as a row in a Notion database,
so you can build charts there without running `/export` by hand. This is
optional; the bot works fine without it.

1. **Create a Notion integration.** Go to
   [notion.so/my-integrations](https://www.notion.so/my-integrations),
   click **New integration**, give it any name, and copy its **Internal
   Integration Secret**. Treat it like a password, same as your Telegram token.
2. **Create a Notion database** (e.g. named "Workouts") with these exact
   properties:
   - **Exercise** — Title
   - **Muscle Group** — Select
   - **Weight (kg)** — Number
   - **Reps** — Number
   - **Date** — Date
   - **Note** — Text
3. **Share the database with your integration.** Open the database, click
   **···** in the top right → **Connections** → **Connect to** → pick the
   integration you created.
4. **Copy the database ID.** Open the database as a full page and copy the
   32-character id from its URL, e.g.
   `notion.so/myworkspace/`**`a1b2c3d4e5f6...`**`?v=...`.
5. Set `NOTION_TOKEN` (the secret from step 1) and `NOTION_DATABASE_ID`
   (from step 4) — in your `.env` locally, or as Railway Variables when
   deployed. Never paste these into a chat or commit them.

Once both are set, every new set you log creates a page in that database,
editing a set updates its page, and deleting a set (or its exercise)
archives the page. `/export` still works as a manual CSV backup.

## Run the tests

```bash
pip install -r requirements-dev.txt
pytest
```

Tests also run automatically on GitHub for every pull request.

## Deploy it so it runs all the time

Running `python -m bot.main` on your own laptop only works while that
terminal stays open. To have the bot online even when your laptop is off,
deploy it to a host that keeps the program running continuously
(this is different from sites like Vercel, which are built for short web
requests, not an always-on background process).

This repo is set up for [Railway](https://railway.app), which has a free
tier and deploys straight from GitHub:

1. Sign in to Railway with your GitHub account.
2. **New Project → Deploy from GitHub repo** → pick `workout-tracker-bot`.
3. Open the new service's **Variables** tab and add `TELEGRAM_BOT_TOKEN`
   with your real token. Never put it in a file you commit. If you've set up
   Notion sync, add `NOTION_TOKEN` and `NOTION_DATABASE_ID` here too.
4. Railway reads `Procfile`/`railway.json` and starts the bot automatically.
   Every push to `main` redeploys it within a minute or two.

**Important: the database resets on every deploy unless you add a volume.**
Railway's filesystem is temporary by default, so `workouts.db` (and
everyone's logged exercises/sets) would be wiped each time you push a
change. To keep data between deploys, add a **Volume** in Railway (Service
→ Settings → Volumes), mount it at `/data`, and set the `DATABASE_PATH`
variable to `/data/workouts.db`.

## Project layout

```
bot/
  main.py      Starts the bot and wires up the handlers
  config.py    Reads the token and settings from .env
  db.py        All database code (SQLite)
  handlers.py  The /log conversation: buttons and replies
  history.py   The /history conversation: review, edit, delete
  exercise_display.py  Shared helper for showing an exercise (photo/note marker)
  notion_sync.py  Mirrors logged sets to a Notion database, if configured
  export.py    The /export command: a CSV of everything you've logged
  parsing.py   Turns text like "60 10" into weight and reps
tests/         Automated tests (pytest)
DECISIONS.md   Why things are built the way they are
LEARNING_LOG.md  What I learned while building this
```

## Tech stack

Python, [python-telegram-bot](https://python-telegram-bot.org/) v22, SQLite,
pytest, GitHub Actions. See [DECISIONS.md](DECISIONS.md) for why.
