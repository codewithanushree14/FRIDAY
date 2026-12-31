"""Voice pipeline helpers (Phase 5): wake-phrase matching + metrics.

The recognition engines themselves (Vosk sidecar, browser Web Speech) stay
in their existing processes; this module owns the *decision logic* so it
is unit-testable without a microphone: transcript normalisation, exact
wake-phrase matching (current production behaviour), a looser
contains-wake-word check for a future continuous mode, and simple
counters so false positives/latency can be measured rather than assumed.
"""

import re
import threading
import time

WAKE_PHRASES = ("hey friday", "a friday", "friday")


def normalize_transcript(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9 ]", " ", (text or "").lower())
    return " ".join(cleaned.split())


def match_wake_phrase(text: str) -> bool:
    """Exact-phrase match (what wake_word.py has always used)."""
    return normalize_transcript(text) in WAKE_PHRASES


def contains_wake_word(text: str) -> bool:
    """Looser check for future continuous-listening mode."""
    return "friday" in normalize_transcript(text).split()


class VoiceMetrics:
    """Thread-safe counters; export via snapshot() for diagnostics."""

    def __init__(self):
        self._lock = threading.Lock()
        self.wake_detections = 0
        self.recognition_errors = 0
        self._latency_samples = []

    def record_wake(self):
        with self._lock:
            self.wake_detections += 1

    def record_error(self):
        with self._lock:
            self.recognition_errors += 1

    def record_latency(self, seconds: float):
        with self._lock:
            self._latency_samples.append(float(seconds))

    def snapshot(self) -> dict:
        with self._lock:
            samples = sorted(self._latency_samples)
            mean = round(sum(samples) / len(samples), 4) if samples else None
            return {
                "wake_detections": self.wake_detections,
                "recognition_errors": self.recognition_errors,
                "latency_samples": len(samples),
                "mean_latency_seconds": mean,
                "measured_at": time.time(),
            }


metrics = VoiceMetrics()
