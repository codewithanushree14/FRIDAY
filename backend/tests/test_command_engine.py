"""Deterministic command-engine behaviour, incl. the file-open flow."""

import time

import pytest

import backend.command_engine as ce
import backend.reminder_engine as reminder_engine


@pytest.fixture(autouse=True)
def isolate(tmp_path, monkeypatch):
    monkeypatch.setattr(reminder_engine, "DB_FILE", tmp_path / "friday.db")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    ce.pending_file = None
    yield
    ce.pending_file = None


def test_time_and_date():
    assert ce.process_command("what time is it").startswith(
        "The current time is"
    )
    assert ce.process_command("tell me the date").startswith("Today is")
    assert ce.process_command("some unstructured chat") is None


def test_approved_website(monkeypatch):
    opened = {}
    monkeypatch.setattr(
        ce.webbrowser, "open", lambda url: opened.update(url=url) or True
    )
    # Regression: `websites` used to be defined inside the search loop by
    # accident and only worked via loop-variable leakage.
    assert ce.process_command("open youtube") == "Opening youtube."
    assert opened["url"] == "https://www.youtube.com"
    assert ce.process_command("open github") == "Opening github."


def test_google_search_encodes_query(monkeypatch):
    opened = {}
    monkeypatch.setattr(
        ce.webbrowser, "open", lambda url: opened.update(url=url) or True
    )
    reply = ce.process_command("search google for a&b=c")
    assert reply.startswith("Searching Google for")
    assert "a%26b%3Dc" in opened["url"]


def test_folder_open_is_cross_platform(monkeypatch, tmp_path):
    (tmp_path / "Documents").mkdir()
    opened = []
    monkeypatch.setattr(ce, "open_path", lambda p: opened.append(p) or True)
    # Regression: os.startfile raised AttributeError on macOS/Linux.
    reply = ce.process_command("open documents")
    assert reply == "Opening Documents folder."
    assert opened and "Documents" in str(opened[0])


def _make_doc(tmp_path):
    docs = tmp_path / "Documents"
    docs.mkdir(exist_ok=True)
    target = docs / "report.pdf"
    target.write_bytes(b"%PDF-fake")
    return target


def test_open_file_requires_confirmation_and_expires(
    monkeypatch, tmp_path
):
    _make_doc(tmp_path)
    opened = []
    monkeypatch.setattr(ce, "open_path", lambda p: opened.append(p) or True)

    reply = ce.process_command("open file report.pdf")
    assert reply.startswith("Open report.pdf?")
    assert opened == []  # nothing opened before confirmation

    assert ce.process_command("confirm file") == "Opening report.pdf."
    assert len(opened) == 1
    # Confirmation is single-use.
    assert ce.process_command("confirm file").startswith("No file is waiting")


def test_open_file_confirmation_expires(monkeypatch, tmp_path):
    _make_doc(tmp_path)
    monkeypatch.setattr(ce, "open_path", lambda p: True)
    ce.process_command("open file report.pdf")
    ce.pending_file.expires_at = time.monotonic() - 1
    assert "expired" in ce.process_command("confirm file").lower()


def test_symlinked_file_is_never_offered(monkeypatch, tmp_path):
    docs = tmp_path / "Documents"
    docs.mkdir()
    outside = tmp_path / "secret.pdf"
    outside.write_bytes(b"x")
    try:
        (docs / "report.pdf").symlink_to(outside)
    except OSError:
        pytest.skip("symlinks unavailable on this platform/user")
    monkeypatch.setattr(ce, "open_path", lambda p: True)
    assert ce.process_command("open file report.pdf") == (
        "No matching approved file found."
    )


def test_disallowed_extension_not_offered(monkeypatch, tmp_path):
    docs = tmp_path / "Documents"
    docs.mkdir()
    (docs / "payload.exe").write_bytes(b"x")
    assert ce.process_command("open file payload.exe") == (
        "No matching approved file found."
    )


def test_reminder_relative_and_complete():
    reply = ce.process_command("remind me to water plants in 5 minutes")
    assert reply.startswith("Reminder saved: water plants")
    listing = ce.process_command("show reminders")
    assert "water plants" in listing
    assert ce.process_command("complete reminder 1").startswith(
        "Reminder completed: water plants"
    )
    assert ce.process_command("complete reminder 1") == "Invalid reminder number."


def test_reminder_requires_future_time():
    reply = ce.process_command("remind me to thing at 00:01")
    assert "future" in reply.lower() or "valid" in reply.lower()
    assert ce.process_command("remind me to thing") == (
        "Please specify a reminder time."
    )
