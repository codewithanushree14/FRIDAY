"""Agent runtime: bounded task state machine over deterministic tools.

States: CREATED -> EXECUTING -> VERIFYING -> COMPLETED, with
AWAITING_APPROVAL (approval-gated tools paused), FAILED (handler reported
failure), CANCELLED (user cancelled a paused task), BLOCKED (policy denial).

This is deliberately *not* LLM planning: classification is the deterministic
registry in `tools.py`, execution is `command_engine.process_command`, and
verification is checking the handler's reported outcome. An LLM planner
with tool schemas can replace `classify` later without changing the task
lifecycle, approval checkpoints, or persistence. Tasks persist in SQLite
(`tasks` table, schema v2) and are bounded (configurable history cap).
"""

import logging
import threading
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from backend import permissions
from backend.command_engine import process_command
from backend.config import default_db_path
from backend.sqlite_store import connect
from backend.tools import classify

logger = logging.getLogger(__name__)

DB_FILE = default_db_path()
_LOCK = threading.Lock()
MAX_TASKS = 200

CREATED = "CREATED"
AWAITING_APPROVAL = "AWAITING_APPROVAL"
EXECUTING = "EXECUTING"
VERIFYING = "VERIFYING"
COMPLETED = "COMPLETED"
FAILED = "FAILED"
CANCELLED = "CANCELLED"
BLOCKED = "BLOCKED"

_FAILURE_MARKERS = ("unable to", "could not be", "has expired", "no matching", "no file is waiting")
_CONFIRM_PROMPT = "Say confirm file or cancel file."


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _save(task: dict) -> None:
    with connect(Path(DB_FILE)) as conn:
        with conn:
            conn.execute(
                "INSERT OR REPLACE INTO tasks"
                "(id, tool, state, command, reply, created_at, updated_at) "
                "VALUES (:id,:tool,:state,:command,:reply,:created_at,:updated_at)",
                {**task, "updated_at": _now_iso()},
            )


def _load(task_id: str):
    with connect(Path(DB_FILE)) as conn:
        row = conn.execute(
            "SELECT * FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()
    return dict(row) if row else None


def list_tasks(limit: int = 20) -> list:
    limit = max(1, min(MAX_TASKS, int(limit)))
    with connect(Path(DB_FILE)) as conn:
        rows = conn.execute(
            "SELECT * FROM tasks ORDER BY created_at DESC, rowid DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def _new_task(tool_name: str, command: str, state: str) -> dict:
    task = {
        "id": str(uuid4()),
        "tool": tool_name,
        "state": state,
        "command": command[:200],
        "reply": "",
        "created_at": _now_iso(),
        "updated_at": _now_iso(),
    }
    _save(task)
    return task


def _set_state(task: dict, state: str, reply: str = None) -> dict:
    task = {**task, "state": state}
    if reply is not None:
        task["reply"] = reply[:2000]
    _save(task)
    return task


def _verify(reply) -> str:
    if reply is None:
        return FAILED
    lowered = reply.lower()
    if any(marker in lowered for marker in _FAILURE_MARKERS):
        return FAILED
    return COMPLETED


def run(message: str):
    """Execute a deterministic command through the task lifecycle.

    Returns (reply, task|None). `task` is None when the message is not a
    registered command (conversational path handles it)."""
    tool = classify(message)
    if tool is None:
        return None, None

    if not permissions.is_allowed(tool.name):
        task = _new_task(tool.name, message, BLOCKED)
        reply = f"Action '{tool.name}' is not permitted by policy."
        return reply, _set_state(task, BLOCKED, reply)

    task = _new_task(tool.name, message, CREATED)

    # Approval-gated tool (open_file): pause, unless a grant pre-approves.
    # The conversational "confirm file" IS the approval, so it never pauses.
    is_confirmation_step = message.lower().strip().rstrip("?!") in (
        "confirm file",
        "cancel file",
    )
    if (
        tool.requires_approval
        and not is_confirmation_step
        and permissions.requires_approval(tool.name, DB_FILE)
    ):
        reply = process_command(message)
        task = _set_state(task, AWAITING_APPROVAL, reply)
        return reply, task

    task = _set_state(task, EXECUTING)
    reply = process_command(message)
    # Grant pre-approval: complete the pending confirmation immediately.
    if reply and _CONFIRM_PROMPT in reply and tool.requires_approval:
        reply = process_command("confirm file")

    task = _set_state(task, VERIFYING, reply)
    final = _verify(reply)
    # A first-step confirmation prompt (no grant active) pauses the task.
    if reply and _CONFIRM_PROMPT in reply and final == COMPLETED:
        final = AWAITING_APPROVAL
    return reply, _set_state(task, final, reply)


def approve(task_id: str):
    """Approve a paused task by running its confirmation step."""
    with _LOCK:
        task = _load(task_id)
        if task is None:
            return None, None
        if task["state"] != AWAITING_APPROVAL:
            return task["reply"], task
        reply = process_command("confirm file")
        task = _set_state(task, VERIFYING, reply)
        task = _set_state(task, _verify(reply), reply)
        return reply, task


def cancel(task_id: str):
    with _LOCK:
        task = _load(task_id)
        if task is None:
            return None, None
        if task["state"] == AWAITING_APPROVAL:
            reply = process_command("cancel file")
            task = _set_state(task, CANCELLED, reply)
        return task["reply"], task
