"""Permission policy + time-boxed grants (Phase 2).

Default policy comes from the tool registry: READ/EXTERNAL(typed intent)
run immediately, WRITE tools marked `requires_approval` pause for
conversational confirmation, PRIVILEGED tools are denied outright. A user
may issue a time-boxed grant (stored in SQLite `permission_grants`) that
pre-approves one approval-gated tool until it expires — the grant, its
scope, and its expiry are visible via GET /permissions.
"""

import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from backend.config import default_db_path
from backend.sqlite_store import connect
from backend.tools import TOOLS

DB_FILE = default_db_path()
_LOCK = threading.Lock()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def is_allowed(tool_name: str) -> bool:
    from backend.tools import TOOLS_BY_NAME

    tool = TOOLS_BY_NAME.get(tool_name)
    return tool is not None and tool.permission != "PRIVILEGED"


def grant_active(tool_name: str, db_path=None) -> bool:
    with connect(Path(db_path or DB_FILE)) as conn:
        row = conn.execute(
            "SELECT expires_at FROM permission_grants WHERE tool = ?",
            (tool_name,),
        ).fetchone()
    if row is None:
        return False
    try:
        return datetime.fromisoformat(row["expires_at"]) > _now()
    except ValueError:
        return False


def requires_approval(tool_name: str, db_path=None) -> bool:
    from backend.tools import TOOLS_BY_NAME

    tool = TOOLS_BY_NAME.get(tool_name)
    if tool is None:
        return True
    if tool.permission == "PRIVILEGED":
        return True
    return tool.requires_approval and not grant_active(tool_name, db_path)


def add_grant(tool_name: str, minutes: int, db_path=None) -> dict:
    minutes = max(1, min(1440, int(minutes)))
    expires = _now() + timedelta(minutes=minutes)
    with _LOCK, connect(Path(db_path or DB_FILE)) as conn:
        with conn:
            conn.execute(
                "INSERT OR REPLACE INTO permission_grants(tool, expires_at) "
                "VALUES (?, ?)",
                (tool_name, expires.isoformat()),
            )
    return {"tool": tool_name, "expires_at": expires.isoformat()}


def list_grants(db_path=None) -> list:
    with connect(Path(db_path or DB_FILE)) as conn:
        rows = conn.execute(
            "SELECT tool, expires_at FROM permission_grants ORDER BY tool"
        ).fetchall()
    grants = []
    for row in rows:
        try:
            active = datetime.fromisoformat(row["expires_at"]) > _now()
        except ValueError:
            active = False
        grants.append(
            {"tool": row["tool"], "expires_at": row["expires_at"], "active": active}
        )
    return grants


def list_policies(db_path=None) -> list:
    return [
        {
            "tool": tool.name,
            "description": tool.description,
            "permission": tool.permission,
            "allowed": is_allowed(tool.name),
            "requires_approval_now": requires_approval(tool.name, db_path),
        }
        for tool in TOOLS
    ]
