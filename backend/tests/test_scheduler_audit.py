"""Scheduler poll semantics, notification command building, audit trail."""

import json

import backend.audit as audit
import backend.notify as notify_module
import backend.reminder_engine as reminder_engine
from backend.scheduler import poll_once


def test_poll_announces_due_reminder_once(tmp_path, monkeypatch):
    monkeypatch.setattr(reminder_engine, "DB_FILE", tmp_path / "friday.db")
    reminder_engine.add_reminder("due task", "00:01", "2000-01-01")
    reminder_engine.add_reminder("future task", "23:59", "2999-01-01")
    sent = []
    announced = set()
    newly = poll_once(announced, notify_fn=lambda t, b: sent.append((t, b)) or True)
    assert [r["task"] for r in newly] == ["due task"]
    assert sent == [("FRIDAY reminder", "due task")]
    # Second poll: nothing re-announced in this process.
    assert poll_once(announced, notify_fn=lambda t, b: sent.append((t, b)) or True) == []
    assert len(sent) == 1


def test_poll_failure_leaves_reminder_due(tmp_path, monkeypatch):
    monkeypatch.setattr(reminder_engine, "DB_FILE", tmp_path / "friday.db")
    reminder_engine.add_reminder("due task", "00:01", "2000-01-01")
    announced = set()
    assert poll_once(announced, notify_fn=lambda t, b: False) == []
    assert announced == set()
    # Still due for the frontend popup.
    assert len(reminder_engine.get_due_reminders()) == 1


def test_build_command_macos_escapes_quotes():
    cmd = notify_module.build_command("darwin", 'My "Title"', 'body \\ "x"')
    assert cmd[0] == "osascript" and cmd[1] == "-e"
    assert 'display notification "body \\\\ \\"x\\""' in cmd[2]
    assert 'with title "My \\"Title\\""' in cmd[2]


def test_build_command_unknown_platform():
    assert notify_module.build_command("plan9", "t", "b") is None


def test_build_command_windows_shape():
    cmd = notify_module.build_command("win32", "O'Brien <x>", "body & <evil>")
    assert cmd[0] == "powershell.exe" and "-NoProfile" in cmd
    script = cmd[-1]
    assert "ToastText02" in script
    assert "&lt;evil&gt;" in script  # XML-escaped
    assert "O''Brien" in script  # PowerShell single-quote escaped


def test_audit_record_writes_jsonl_without_content(tmp_path, monkeypatch):
    target = tmp_path / "sub" / "audit.jsonl"
    monkeypatch.setattr(audit, "AUDIT_FILE", target)
    audit.record("memory_deleted", index=3)
    lines = target.read_text(encoding="utf-8").strip().splitlines()
    entry = json.loads(lines[0])
    assert entry["event"] == "memory_deleted"
    assert entry["index"] == 3
    assert "ts" in entry


def test_api_writes_audit_events(client, tmp_path):
    import backend.audit as audit_module

    client.post("/memory", json={"fact": "to delete"})
    client.delete("/memory/0")
    client.delete("/memory")
    events = [
        json.loads(line)["event"]
        for line in audit_module.AUDIT_FILE.read_text(
            encoding="utf-8"
        ).splitlines()
    ]
    assert "memory_deleted" in events
    assert "memory_cleared" in events
    # Fact contents must never appear in the audit trail.
    content = audit_module.AUDIT_FILE.read_text(encoding="utf-8")
    assert "to delete" not in content
