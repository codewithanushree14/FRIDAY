"""Centralised runtime configuration for FRIDAY.

All values come from environment variables so credentials and deployment
choices never live in source control. Defaults keep FRIDAY local-first:
loopback model server, loopback CORS origins, no external calls.
"""

import os
from dataclasses import dataclass


def _get_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _get_int(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return max(minimum, min(maximum, value))


@dataclass(frozen=True)
class Settings:
    # Local model server (Ollama by default). Never a hosted API unless the
    # user explicitly points this at one.
    ollama_base_url: str = "http://127.0.0.1:11434"
    model: str = "llama3.2:3b"
    model_timeout_seconds: float = 120.0
    # 0 disables the backend reminder scheduler/notification thread.
    scheduler_interval_seconds: int = 5
    # Browser origins allowed by CORS. Comma-separated override via env.
    cors_origins: tuple = (
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    )


def get_settings() -> Settings:
    origins_raw = os.environ.get("FRIDAY_CORS_ORIGINS", "")
    origins = tuple(o.strip() for o in origins_raw.split(",") if o.strip())
    return Settings(
        ollama_base_url=os.environ.get(
            "FRIDAY_OLLAMA_URL", "http://127.0.0.1:11434"
        ).rstrip("/"),
        model=os.environ.get("FRIDAY_MODEL", "llama3.2:3b"),
        model_timeout_seconds=float(
            _get_int("FRIDAY_MODEL_TIMEOUT", 120, 5, 300)
        ),
        scheduler_interval_seconds=_get_int(
            "FRIDAY_SCHEDULER_INTERVAL", 5, 0, 3600
        ),
        cors_origins=origins
        or ("http://localhost:5173", "http://127.0.0.1:5173"),
    )


def default_db_path():
    """SQLite database path: $FRIDAY_DB_PATH or <backend>/friday.db."""
    from pathlib import Path

    override = os.environ.get("FRIDAY_DB_PATH", "").strip()
    if override:
        return Path(override)
    return Path(__file__).with_name("friday.db")


def api_token() -> str:
    """Shared-secret token for desktop->backend calls.

    Empty means token auth is disabled (development only). Set
    FRIDAY_API_TOKEN on the backend and VITE_FRIDAY_TOKEN in the frontend
    (or inject it from the future Electron preload) to enforce it.
    """
    return os.environ.get("FRIDAY_API_TOKEN", "").strip()


# Bounded prompt context: memories are injected, capped, every chat turn.
MAX_INJECTED_FACTS = 20
MAX_FACT_CHARS_IN_PROMPT = 200
MAX_HISTORY_ITEMS = 20
