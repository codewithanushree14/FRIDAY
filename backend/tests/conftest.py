import sys
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import backend.agent as agent_module  # noqa: E402
import backend.audit as audit_module  # noqa: E402
import backend.main as main_module  # noqa: E402
import backend.permissions as permissions_module  # noqa: E402
import backend.reminder_engine as reminder_engine  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """API client with the SQLite store redirected to a temp dir."""
    db_path = tmp_path / "friday.db"
    monkeypatch.setattr(main_module, "DB_FILE", db_path)
    monkeypatch.setattr(reminder_engine, "DB_FILE", db_path)
    monkeypatch.setattr(agent_module, "DB_FILE", db_path)
    monkeypatch.setattr(permissions_module, "DB_FILE", db_path)
    monkeypatch.setattr(audit_module, "AUDIT_FILE", tmp_path / "audit.jsonl")
    monkeypatch.delenv("FRIDAY_API_TOKEN", raising=False)
    # Never fire real OS notifications from the test lifespan scheduler.
    from dataclasses import replace

    monkeypatch.setattr(
        main_module,
        "settings",
        replace(main_module.settings, scheduler_interval_seconds=0),
    )
    with TestClient(main_module.app) as test_client:
        yield test_client


@pytest.fixture()
def fake_provider(monkeypatch):
    chat = AsyncMock(return_value="model reply")
    monkeypatch.setattr(main_module.provider, "chat", chat)
    return chat
