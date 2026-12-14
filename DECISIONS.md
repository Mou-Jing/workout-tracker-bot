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
