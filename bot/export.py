"""The /export command: sends every logged set as a CSV file.

CSV opens directly in Notion (as a new database), Google Sheets, Excel, or
anything else, so charts and visualizations can be built there instead of
inside Telegram.
"""

import csv
import io

from telegram import InputFile, Update
from telegram.ext import ContextTypes

from bot.db import Database
from bot.parsing import format_weight

CSV_HEADER = ["muscle_group", "exercise", "weight_kg", "reps", "logged_at_utc"]


def build_csv(rows) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(CSV_HEADER)
    for row in rows:
        writer.writerow(
            [
                row["muscle_group"],
                row["exercise"],
                format_weight(row["weight"]),
                row["reps"],
                row["logged_at"],
            ]
        )
    return buffer.getvalue().encode("utf-8")


async def export_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db: Database = context.bot_data["db"]
    rows = db.export_rows(update.effective_user.id)
    if not rows:
        await update.message.reply_text(
            "You haven't logged any sets yet. Send /log to get started."
        )
        return
    csv_bytes = build_csv(rows)
    await update.message.reply_document(
        document=InputFile(io.BytesIO(csv_bytes), filename="workouts.csv"),
        caption=(
            f"{len(rows)} logged sets. Import this into Notion, Google Sheets, or Excel "
            "to build charts (dates are in UTC)."
        ),
    )
