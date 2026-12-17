# Retrospective: Telegram Workout Tracker

## Context
This was my first solo project, and its main purpose was to test out Claude Code. I wrote no code by hand: Claude wrote all of it, and I directed and reviewed the work.

## How I worked
Early on, I read through the codebase before merging each pull request. After the first three PRs, I switched to reading only the PR descriptions before merging.

My loop for each feature was:
1. Merge the PR.
2. Test the new feature on the live bot.
3. Go back to Claude with any changes I wanted.

## Decisions I made
- Designed the logging flow around buttons: muscle group, then exercise, then sets.
- Supported both single-set and multi-set entry.
- Noticed that different machines have different weight profiles for the same exercise, and chose to add an optional photo and note to each exercise.
- Prioritised a CSV export first, then live sync to Notion for charts.
- Set a rule that every new command must appear in the bot's menu.

## What I learned
- **Deployment:** Railway suits things that need to run 24/7, like a bot, while Vercel is better suited to web apps.
- **Notion API:** how to create an integration, get an API key, and connect it to a database.
- **Debugging config:** I mixed up two environment variables (the Notion token and the database ID), which taught me to check configuration before assuming the code is broken.

## Honest reflections
I still feel uncomfortable building with Claude Code. It is so efficient that I ended up trusting it wholeheartedly, and I'm not sure I made many decisions beyond testing the bot and reporting what I didn't like.

## What I'd do differently next time
- Before merging, ask Claude to explain one file in the PR, then explain it back in my own words.
- Write at least one small part of each feature by hand.
- When a bug comes up, try to find the cause myself before asking for help.
