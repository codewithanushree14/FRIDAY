"""Reminders backed by SQLite (schema v1, see sqlite_store.py).

Public API and record shape are unchanged from the JSON implementation:
list-of-dicts with id/task/time/date/created_at/completed/notified.
Legacy `reminders.json` next to the DB is imported once on first open.
"""

import threading
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4

from backend.config import default_db_path
from backend.sqlite_store import connect

DB_FILE = default_db_path()
_LOCK = threading.Lock()

_COLUMNS = "id, task, time, date, created_at, completed, notified"


def _row_to_dict(row) -> dict:
    return {
        "id": row["id"],
        "task": row["task"],
        "time": row["time"],
        "date": row["date"],
        "created_at": row["created_at"],
        "completed": bool(row["completed"]),
        "notified": bool(row["notified"]),
    }


def load_reminders():
    with connect(DB_FILE) as conn:
        return [
            _row_to_dict(row)
            for row in conn.execute(
                f"SELECT {_COLUMNS} FROM reminders ORDER BY rowid"
            )
        ]


def save_reminders(reminders):
    """Replace all reminders wholesale (kept for interface compatibility)."""
    with _LOCK, connect(DB_FILE) as conn:
        with conn:
            conn.execute("DELETE FROM reminders")
            conn.executemany(
                "INSERT INTO reminders(" + _COLUMNS + ") "
                "VALUES (:id,:task,:time,:date,:created_at,:completed,:notified)",
                [
                    {
                        **r,
                        "completed": int(bool(r.get("completed", False))),
                        "notified": int(bool(r.get("notified", False))),
                    }
                    for r in reminders
                ],
            )


def add_reminder(task, reminder_time, reminder_date=None):
    reminder = {
        "id": str(uuid4()),
        "task": task,
        "time": reminder_time,
        "date": reminder_date or datetime.now().date().isoformat(),
        "created_at": datetime.now().isoformat(),
        "completed": False,
        "notified": False,
    }
    with _LOCK, connect(DB_FILE) as conn:
        with conn:
            conn.execute(
                "INSERT INTO reminders(" + _COLUMNS + ") "
                "VALUES (:id,:task,:time,:date,:created_at,0,0)",
                reminder,
            )
    return reminder


def get_reminders():
    return [r for r in load_reminders() if not r["completed"]]


def _pending_by_number(conn, number):
    return conn.execute(
        f"SELECT {_COLUMNS} FROM reminders WHERE completed = 0 "
        "ORDER BY rowid LIMIT 1 OFFSET ?",
        (number - 1,),
    ).fetchone() if number >= 1 else None


def complete_reminder(number):
    with _LOCK, connect(DB_FILE) as conn:
        row = _pending_by_number(conn, number)
        if row is None:
            return None
        with conn:
            conn.execute(
                "UPDATE reminders SET completed = 1 WHERE id = ?", (row["id"],)
            )
        return {**_row_to_dict(row), "completed": True}


def cancel_reminder(number):
    with _LOCK, connect(DB_FILE) as conn:
        row = _pending_by_number(conn, number)
        if row is None:
            return None
        with conn:
            conn.execute("DELETE FROM reminders WHERE id = ?", (row["id"],))
        return _row_to_dict(row)


def snooze_reminder(reminder_id, minutes=10):
    """Reschedule a reminder N minutes from now and clear its notified flag."""
    minutes = max(1, min(1440, int(minutes)))
    target = datetime.now() + timedelta(minutes=minutes)
    with _LOCK, connect(DB_FILE) as conn:
        row = conn.execute(
            f"SELECT {_COLUMNS} FROM reminders WHERE id = ?", (reminder_id,)
        ).fetchone()
        if row is None:
            return None
        with conn:
            conn.execute(
                "UPDATE reminders SET date = ?, time = ?, notified = 0, "
                "completed = 0 WHERE id = ?",
                (target.date().isoformat(), target.strftime("%H:%M"), reminder_id),
            )
        return {**_row_to_dict(row), "date": target.date().isoformat(),
                "time": target.strftime("%H:%M"), "notified": False,
                "completed": False}


def get_due_reminders():
    now = datetime.now()
    due = []
    for reminder in load_reminders():
        if reminder["completed"] or reminder["notified"]:
            continue
        try:
            scheduled = datetime.fromisoformat(
                f"{reminder['date']}T{reminder['time']}"
            )
        except ValueError:
            continue
        if scheduled <= now:
            due.append(reminder)
    return due


def mark_reminder_notified(reminder_id):
    with _LOCK, connect(DB_FILE) as conn:
        with conn:
            cursor = conn.execute(
                "UPDATE reminders SET notified = 1 WHERE id = ?", (reminder_id,)
            )
        return cursor.rowcount > 0
