"""Explicit memories backed by SQLite (schema v1, see sqlite_store.py).

Public shape is unchanged from the JSON era: a dict with
name/preferences/interests/facts. Legacy `memory.json` next to the DB is
imported once on first open and left untouched as backup.
"""

import json
import threading
from pathlib import Path

from backend.sqlite_store import connect

_LOCK = threading.Lock()

_PROFILE_DEFAULTS = {"name": "", "preferences": {}, "interests": []}


def _load_profile(conn) -> dict:
    profile = dict(_PROFILE_DEFAULTS)
    for row in conn.execute("SELECT key, value FROM profile"):
        try:
            value = json.loads(row["value"])
        except (TypeError, ValueError):
            continue
        if row["key"] in profile:
            profile[row["key"]] = value
    return profile


def load_memory(db_path) -> dict:
    with connect(Path(db_path)) as conn:
        memory = _load_profile(conn)
        memory["facts"] = [
            row["fact"]
            for row in conn.execute("SELECT fact FROM memories ORDER BY id")
        ]
        return memory


def save_memory(db_path, memory) -> None:
    """Replace profile + facts wholesale (kept for interface compatibility)."""
    with _LOCK, connect(Path(db_path)) as conn:
        with conn:
            for key in _PROFILE_DEFAULTS:
                conn.execute(
                    "INSERT OR REPLACE INTO profile(key, value) VALUES (?, ?)",
                    (key, json.dumps(memory.get(key, _PROFILE_DEFAULTS[key]),
                                     ensure_ascii=False)),
                )
            conn.execute("DELETE FROM memories")
            seen = set()
            for fact in memory.get("facts", []):
                if isinstance(fact, str) and fact not in seen:
                    seen.add(fact)
                    conn.execute(
                        "INSERT INTO memories(fact, created_at) VALUES (?, '')",
                        (fact,),
                    )


def add_fact(db_path, fact: str) -> dict:
    with _LOCK, connect(Path(db_path)) as conn:
        with conn:
            conn.execute(
                "INSERT OR IGNORE INTO memories(fact, created_at) VALUES (?, '')",
                (fact,),
            )
    return load_memory(db_path)


def clear_facts(db_path) -> dict:
    with _LOCK, connect(Path(db_path)) as conn:
        with conn:
            conn.execute("DELETE FROM memories")
    return load_memory(db_path)


def delete_fact(db_path, index: int):
    """Return the removed fact, or None if the index is out of range."""
    with _LOCK, connect(Path(db_path)) as conn:
        row = conn.execute(
            "SELECT id, fact FROM memories ORDER BY id LIMIT 1 OFFSET ?",
            (index,),
        ).fetchone() if index >= 0 else None
        if row is None:
            return None
        removed = row["fact"]
        with conn:
            conn.execute("DELETE FROM memories WHERE id = ?", (row["id"],))
        return removed
