# Workout Tracker Bot

A Telegram bot for logging gym workouts with a few taps. Pick a muscle group,
pick (or add) an exercise, then log your sets as weight and reps.

## Features

- **Muscle groups:** Chest, Back, Legs, Shoulders, Arms, Core
- **Your own exercises:** add exercises with your own names under each group
- **Two ways to log sets:**
  - *Single set:* send `60 10` (60 kg for 10 reps), one set at a time
  - *Multiple sets:* send all your sets in one message, one per line
- **Forgiving input:** `60 10`, `60x10`, `60kg x 10` and `62.5 6` all work
- **Workout summary** when you tap Done, e.g. `Bench Press: 60×10, 60×8`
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
5. **Start the bot.**
   ```bash
   python -m bot.main
   ```
   Open your bot in Telegram and send `/start`. Stop the bot with `Ctrl+C`.

## Run the tests

```bash
pip install -r requirements-dev.txt
pytest
```

Tests also run automatically on GitHub for every pull request.

## Project layout

```
bot/
  main.py      Starts the bot and wires up the handlers
  config.py    Reads the token and settings from .env
  db.py        All database code (SQLite)
  handlers.py  The /log conversation: buttons and replies
  parsing.py   Turns text like "60 10" into weight and reps
tests/         Automated tests (pytest)
DECISIONS.md   Why things are built the way they are
LEARNING_LOG.md  What I learned while building this
```

## Tech stack

Python, [python-telegram-bot](https://python-telegram-bot.org/) v22, SQLite,
pytest, GitHub Actions. See [DECISIONS.md](DECISIONS.md) for why.
