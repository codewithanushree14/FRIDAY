"""SQLite store: persistence across reopen, schema version, ordering."""

import json

import backend.memory_store as memory_store
import backend.reminder_engine as reminder_engine
import backend.sqlite_store as sqlite_store


def test_schema_version_and_tables(tmp_path):
    db = tmp_path / "friday.db"
    with sqlite_store.connect(db) as conn:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
    assert version == sqlite_store.SCHEMA_VERSION == 2
    assert {
        "meta", "profile", "memories", "reminders",
        "permission_grants", "tasks",
    } <= tables


def test_memory_survives_reopen_and_order(tmp_path):
    db = tmp_path / "friday.db"
    memory_store.add_fact(db, "first")
    memory_store.add_fact(db, "second")
    memory_store.add_fact(db, "first")  # duplicate ignored
    assert memory_store.load_memory(db)["facts"] == ["first", "second"]
    assert memory_store.delete_fact(db, 0) == "first"
    assert memory_store.load_memory(db)["facts"] == ["second"]
    assert memory_store.delete_fact(db, 5) is None


def test_reminders_crud(tmp_path, monkeypatch):
    monkeypatch.setattr(reminder_engine, "DB_FILE", tmp_path / "friday.db")
    added = reminder_engine.add_reminder("task one", "09:00", "2030-01-01")
    reminder_engine.add_reminder("task two", "10:00", "2030-01-01")
    assert [r["task"] for r in reminder_engine.get_reminders()] == [
        "task one",
        "task two",
    ]
    done = reminder_engine.complete_reminder(1)
    assert done["id"] == added["id"] and done["completed"] is True
    cancelled = reminder_engine.cancel_reminder(1)
    assert cancelled["task"] == "task two"
    assert reminder_engine.get_reminders() == []
    assert reminder_engine.complete_reminder(1) is None


def test_legacy_import_idempotent(tmp_path, monkeypatch):
    (tmp_path / "reminders.json").write_text(
        json.dumps(
            [
                {
                    "id": "legacy-1",
                    "task": "from json",
                    "time": "08:00",
                    "date": "2030-05-05",
                    "completed": False,
                }
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(reminder_engine, "DB_FILE", tmp_path / "friday.db")
    first = reminder_engine.load_reminders()
    second = reminder_engine.load_reminders()
    assert [r["id"] for r in first] == ["legacy-1"]
    assert [r["id"] for r in second] == ["legacy-1"]
