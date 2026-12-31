"""SQLite persistence (schema v1) with one-time legacy JSON import.

Replaces the Phase-1 JSON stores behind the same module interfaces
(`memory_store`, `reminder_engine`), so API and command-engine behaviour
are unchanged. Migration policy:

- On first open of a database, if legacy `memory.json` / `reminders.json`
  sit next to it, their (normalised) contents are imported once and a
  `meta.imported_legacy_v1` flag is written. The JSON files are left in
  place untouched as a backup; they are never re-imported.
- A corrupt/non-SQLite file at the DB path is quarantined to
  `<name>.corrupt-<timestamp>` (with -wal/-shm sidecars) and recreated,
  mirroring the JSON store's recovery behaviour.
"""

import json
import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from backend.json_store import load_json

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 2

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS profile (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fact TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS reminders (
    id TEXT PRIMARY KEY,
    task TEXT NOT NULL,
    time TEXT NOT NULL,
    date TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT '',
    completed INTEGER NOT NULL DEFAULT 0,
    notified INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS permission_grants (
    tool TEXT PRIMARY KEY,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    tool TEXT NOT NULL,
    state TEXT NOT NULL,
    command TEXT NOT NULL DEFAULT '',
    reply TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT ''
);
"""


def _quarantine(db_path: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    target = db_path.with_name(f"{db_path.name}.corrupt-{stamp}")
    for suffix in ("", "-wal", "-shm"):
        src = db_path.with_name(db_path.name + suffix)
        if src.exists():
            dst = target.with_name(target.name + suffix)
            try:
                src.replace(dst)
            except OSError as exc:  # e.g. a locked sidecar on Windows
                logger.error("Could not quarantine %s: %s", src, exc)
    return target


def _open(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        # Probe: raises DatabaseError on a non-SQLite/garbage file.
        conn.execute("SELECT count(*) FROM sqlite_master").fetchone()
        conn.executescript(_SCHEMA)
    except BaseException:
        # Close before propagating: on Windows an open handle blocks the
        # quarantine rename in connect() (PermissionError/WinError 32).
        conn.close()
        raise
    return conn


def _legacy_profile(data) -> dict:
    profile = {"name": "", "preferences": {}, "interests": []}
    if isinstance(data, dict):
        if isinstance(data.get("name"), str):
            profile["name"] = data["name"]
        if isinstance(data.get("preferences"), dict):
            profile["preferences"] = data["preferences"]
        if isinstance(data.get("interests"), list):
            profile["interests"] = [
                i for i in data["interests"] if isinstance(i, str)
            ]
    return profile


def _legacy_facts(data) -> list:
    if isinstance(data, dict) and isinstance(data.get("facts"), list):
        seen, facts = set(), []
        for fact in data["facts"]:
            if isinstance(fact, str) and fact not in seen:
                seen.add(fact)
                facts.append(fact)
        return facts
    return []


def _legacy_reminders(data) -> list:
    if not isinstance(data, list):
        return []
    today = datetime.now().date().isoformat()
    reminders = []
    for item in data:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            continue
        reminders.append(
            {
                "id": item["id"],
                "task": str(item.get("task", "")),
                "time": str(item.get("time", "23:59")),
                "date": str(item.get("date") or today),
                "created_at": str(item.get("created_at", "")),
                "completed": bool(item.get("completed", False)),
                "notified": bool(item.get("notified", False)),
            }
        )
    return reminders


def _import_legacy_once(conn: sqlite3.Connection, db_path: Path) -> None:
    row = conn.execute(
        "SELECT value FROM meta WHERE key = 'imported_legacy_v1'"
    ).fetchone()
    if row is not None:
        return
    with conn:
        memory_path = db_path.with_name("memory.json")
        if memory_path.exists():
            data = load_json(memory_path, {})
            for key, value in _legacy_profile(data).items():
                conn.execute(
                    "INSERT OR REPLACE INTO profile(key, value) VALUES (?, ?)",
                    (key, json.dumps(value, ensure_ascii=False)),
                )
            conn.executemany(
                "INSERT OR IGNORE INTO memories(fact, created_at) VALUES (?, ?)",
                [(fact, "") for fact in _legacy_facts(data)],
            )
            logger.info("Imported legacy memories from %s", memory_path)
        reminders_path = db_path.with_name("reminders.json")
        if reminders_path.exists():
            data = load_json(reminders_path, [])
            conn.executemany(
                "INSERT OR IGNORE INTO reminders"
                "(id, task, time, date, created_at, completed, notified) "
                "VALUES (:id, :task, :time, :date, :created_at, :completed, :notified)",
                _legacy_reminders(data),
            )
            logger.info("Imported legacy reminders from %s", reminders_path)
        conn.execute(
            "INSERT INTO meta(key, value) VALUES ('imported_legacy_v1', '1')"
        )


def _ensure_version(conn: sqlite3.Connection) -> None:
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version < SCHEMA_VERSION:
        # _SCHEMA uses CREATE TABLE IF NOT EXISTS, so upgrading an existing
        # v1 database only adds the new tables; v1 data is untouched.
        conn.executescript(_SCHEMA)
        conn.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
        conn.commit()


def _connect_raw(db_path: Path) -> sqlite3.Connection:
    db_path = Path(db_path)
    try:
        conn = _open(db_path)
    except sqlite3.DatabaseError as exc:
        quarantine = _quarantine(db_path)
        logger.error(
            "Corrupt database %s quarantined to %s (%s); recreating.",
            db_path, quarantine, exc,
        )
        conn = _open(db_path)
    _ensure_version(conn)
    _import_legacy_once(conn, db_path)
    return conn


@contextmanager
def connect(db_path: Path):
    """Yield a connection, always closing it afterwards.

    (Plain `with conn:` on a sqlite3 connection does not close it, which
    leaks handles — fatal on Windows where open DB files cannot be
    replaced/deleted.) Call sites use `with connect(...) as conn:`.
    """
    conn = _connect_raw(db_path)
    try:
        yield conn
    finally:
        conn.close()
