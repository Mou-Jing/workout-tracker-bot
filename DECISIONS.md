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
