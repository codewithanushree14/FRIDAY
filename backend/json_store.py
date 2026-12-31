"""Corruption-tolerant, atomic JSON persistence.

The legacy stores (memory.json / reminders.json) wrote in place with no
locking: a crash mid-write or a hand-edited file made every later request
fail with a 500. These helpers preserve the on-disk format (so existing
user data keeps working) while making reads/writes safe:

- corrupt files are quarantined to ``<name>.corrupt-<timestamp>`` and the
  store falls back to its default instead of raising;
- writes go to a temp file in the same directory and are atomically
  ``os.replace``-d over the target, so readers never see a partial file.
"""

import copy
import json
import logging
import os
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)


def load_json(path: Path, default, normalize=None):
    if not path.exists():
        return copy.deepcopy(default)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError, OSError) as exc:
        stamp = datetime.now().strftime("%Y%m%d%H%M%S")
        quarantine = path.with_name(f"{path.name}.corrupt-{stamp}")
        try:
            path.replace(quarantine)
            logger.error(
                "Corrupt store %s quarantined to %s (%s); starting fresh.",
                path, quarantine, exc,
            )
        except OSError:
            logger.error("Corrupt store %s could not be quarantined: %s", path, exc)
        return copy.deepcopy(default)
    if normalize is not None:
        return normalize(data)
    return data


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.tmp-{os.getpid()}")
    tmp.write_text(
        json.dumps(data, indent=4, ensure_ascii=False), encoding="utf-8"
    )
    with open(tmp, "a", encoding="utf-8") as handle:
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)
