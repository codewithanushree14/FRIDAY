"""Append-only audit trail (JSON lines, local only).

Records security-relevant events: rejected auth, memory deletions,
reminder snooze/acknowledgement, and chat-handler types. Message/reminder
*contents* are deliberately not recorded. Failures to write the audit log
are logged, never raised into request handling. The file rotates once at
~5 MB (single `.1` backup).
"""

import json
import logging
import threading
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

AUDIT_FILE = Path(__file__).with_name("friday-audit.jsonl")
_MAX_BYTES = 5 * 1024 * 1024
_LOCK = threading.Lock()


def record(event: str, **fields) -> None:
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "event": event,
        **fields,
    }
    try:
        with _LOCK:
            AUDIT_FILE.parent.mkdir(parents=True, exist_ok=True)
            if AUDIT_FILE.exists() and AUDIT_FILE.stat().st_size > _MAX_BYTES:
                AUDIT_FILE.replace(AUDIT_FILE.with_name(AUDIT_FILE.name + ".1"))
            with open(AUDIT_FILE, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError as exc:
        logger.error("Audit write failed (%s): %s", event, exc)
