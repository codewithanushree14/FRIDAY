"""Backend reminder scheduler (Phase 7, first increment).

A daemon thread polls due reminders independently of the browser, so
reminders fire even when no FRIDAY tab is open (missed ones are caught
up on the next poll, including after a backend restart). Delivery uses
`backend.notify` (native OS notification) and is announced at most once
per reminder per process via an in-memory set; the persisted `notified`
flag still belongs to the frontend acknowledgement, so the in-app popup
behaviour is unchanged. Set FRIDAY_SCHEDULER_INTERVAL=0 to disable.
"""

import logging
import threading

from backend.notify import notify
from backend.reminder_engine import get_due_reminders

logger = logging.getLogger(__name__)


def poll_once(announced: set, notify_fn=notify) -> list:
    """Announce each due reminder not yet announced in this process."""
    newly = []
    for reminder in get_due_reminders():
        if reminder["id"] in announced:
            continue
        if notify_fn("FRIDAY reminder", reminder["task"]):
            announced.add(reminder["id"])
            newly.append(reminder)
        else:
            logger.info(
                "Native notification unavailable for reminder %s; "
                "it remains due for the frontend popup.",
                reminder["id"],
            )
    return newly


class SchedulerThread(threading.Thread):
    def __init__(self, interval: float = 5.0):
        super().__init__(name="friday-reminder-scheduler", daemon=True)
        self._interval = max(0.5, float(interval))
        self._stop_event = threading.Event()
        self._announced: set = set()

    def run(self):
        logger.info("Reminder scheduler started (interval=%.1fs)", self._interval)
        while not self._stop_event.wait(self._interval):
            try:
                poll_once(self._announced)
            except Exception:  # a bad poll must never kill the scheduler
                logger.exception("Reminder poll failed")
        logger.info("Reminder scheduler stopped")

    def stop(self):
        self._stop_event.set()


def start_scheduler(interval: float = 5.0):
    thread = SchedulerThread(interval)
    thread.start()
    return thread
