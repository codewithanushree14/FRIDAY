"""Agent lifecycle, tool classification, permission policy."""

import sqlite3

import backend.agent as agent
import backend.command_engine as ce
import backend.permissions as permissions
import backend.sqlite_store as sqlite_store
from backend.tools import classify


def test_classify_registry():
    assert classify("what time is it").name == "get_time"
    assert classify("Open YouTube").name == "open_website"
    assert classify("search google for cats").name == "web_search"
    assert classify("open file report.pdf").name == "open_file"
    assert classify("confirm file").name == "open_file"
    assert classify("remind me to x in 5 minutes").name == "set_reminder"
    assert classify("complete reminder 2").name == "complete_reminder"
    assert classify("hello there") is None
    assert classify("run rm -rf /") is None


def test_privileged_and_unknown_tools_denied():
    assert permissions.is_allowed("shell") is False
    assert permissions.is_allowed("open_file") is True
    assert permissions.requires_approval("open_file") is True
    assert permissions.requires_approval("get_time") is False


def test_read_command_completes_and_persists(client, tmp_path, monkeypatch):
    monkeypatch.setattr(agent, "DB_FILE", tmp_path / "friday.db")
    response = client.post("/chat", json={"message": "what time is it"})
    body = response.json()
    assert body["source"] == "command"
    assert body["task"]["state"] == "COMPLETED"
    assert body["task"]["tool"] == "get_time"
    tasks = client.get("/tasks").json()["tasks"]
    assert tasks[0]["id"] == body["task"]["id"]
    fetched = client.get(f"/tasks/{body['task']['id']}").json()["task"]
    assert fetched["state"] == "COMPLETED"
    assert client.get("/tasks/nope").status_code == 404


def test_open_file_approval_lifecycle(client, tmp_path, monkeypatch):
    db = tmp_path / "friday.db"
    monkeypatch.setattr(agent, "DB_FILE", db)
    monkeypatch.setattr(permissions, "DB_FILE", db)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    docs = tmp_path / "Documents"
    docs.mkdir()
    (docs / "report.pdf").write_bytes(b"%PDF")
    opened = []
    monkeypatch.setattr(ce, "open_path", lambda p: opened.append(p) or True)

    first = client.post("/chat", json={"message": "open file report.pdf"}).json()
    assert first["task"]["state"] == "AWAITING_APPROVAL"
    assert opened == []

    approved = client.post(f"/tasks/{first['task']['id']}/approve").json()
    assert approved["reply"] == "Opening report.pdf."
    assert approved["task"]["state"] == "COMPLETED"
    assert len(opened) == 1


def test_open_file_cancel_lifecycle(client, tmp_path, monkeypatch):
    db = tmp_path / "friday.db"
    monkeypatch.setattr(agent, "DB_FILE", db)
    monkeypatch.setattr(permissions, "DB_FILE", db)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    docs = tmp_path / "Documents"
    docs.mkdir()
    (docs / "report.pdf").write_bytes(b"%PDF")
    monkeypatch.setattr(ce, "open_path", lambda p: True)

    first = client.post("/chat", json={"message": "open file report.pdf"}).json()
    cancelled = client.post(f"/tasks/{first['task']['id']}/cancel").json()
    assert cancelled["task"]["state"] == "CANCELLED"
    # Approval after cancel does not open anything.
    after = client.post(f"/tasks/{first['task']['id']}/approve").json()
    assert after["task"]["state"] == "CANCELLED"


def test_grant_preapproves_open_file(client, tmp_path, monkeypatch):
    db = tmp_path / "friday.db"
    monkeypatch.setattr(agent, "DB_FILE", db)
    monkeypatch.setattr(permissions, "DB_FILE", db)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    docs = tmp_path / "Documents"
    docs.mkdir()
    (docs / "report.pdf").write_bytes(b"%PDF")
    opened = []
    monkeypatch.setattr(ce, "open_path", lambda p: opened.append(p) or True)

    assert client.post(
        "/permissions/grant", json={"tool": "nope", "minutes": 5}
    ).status_code == 404
    grant = client.post(
        "/permissions/grant", json={"tool": "open_file", "minutes": 15}
    )
    assert grant.status_code == 200
    policies = client.get("/permissions").json()
    open_policy = [p for p in policies["policies"] if p["tool"] == "open_file"][0]
    assert open_policy["requires_approval_now"] is False
    assert policies["grants"][0]["active"] is True

    result = client.post("/chat", json={"message": "open file report.pdf"}).json()
    assert result["reply"] == "Opening report.pdf."
    assert result["task"]["state"] == "COMPLETED"
    assert len(opened) == 1


def test_v1_database_upgrades_preserving_data(tmp_path):
    db = tmp_path / "friday.db"
    conn = sqlite3.connect(db)
    conn.executescript(
        """
        CREATE TABLE memories(id INTEGER PRIMARY KEY AUTOINCREMENT,
                              fact TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL DEFAULT '');
        INSERT INTO memories(fact) VALUES ('survivor');
        PRAGMA user_version=1;
        """
    )
    conn.commit(); conn.close()
    with sqlite_store.connect(db) as upgraded:
        assert upgraded.execute("PRAGMA user_version").fetchone()[0] == 2
        assert upgraded.execute(
            "SELECT fact FROM memories"
        ).fetchone()[0] == "survivor"
        tables = {
            r[0] for r in upgraded.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
    assert {"tasks", "permission_grants"} <= tables
