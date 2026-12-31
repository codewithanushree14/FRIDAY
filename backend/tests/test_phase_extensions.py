"""Phase 5/6/9 modules: voice matching, OS adapter containment,
local document search, integration status."""

import pytest

import backend.integrations as integrations
from backend.documents import search_documents
from backend.os_adapter import allowed_home_folders, is_within_allowed_roots
from backend.voice import (
    VoiceMetrics,
    contains_wake_word,
    match_wake_phrase,
    normalize_transcript,
)


# ---- voice -------------------------------------------------------------

def test_voice_normalize_and_match():
    assert normalize_transcript("  Hey, FRIDAY! ") == "hey friday"
    assert match_wake_phrase("Hey Friday") is True
    assert match_wake_phrase("friday") is True
    assert match_wake_phrase("friday please open youtube") is False
    assert contains_wake_word("friday please open youtube") is True
    assert contains_wake_word("hello world") is False


def test_voice_metrics_snapshot():
    metrics = VoiceMetrics()
    metrics.record_wake(); metrics.record_wake(); metrics.record_error()
    metrics.record_latency(0.5); metrics.record_latency(1.5)
    snap = metrics.snapshot()
    assert snap["wake_detections"] == 2
    assert snap["recognition_errors"] == 1
    assert snap["mean_latency_seconds"] == 1.0


# ---- os adapter --------------------------------------------------------

def test_within_roots_rejects_traversal_and_symlinks(tmp_path):
    docs = tmp_path / "Documents"
    docs.mkdir()
    inside = docs / "ok.txt"
    inside.write_text("x")
    outside = tmp_path / "secret.txt"
    outside.write_text("x")
    assert is_within_allowed_roots(inside, [docs]) is True
    assert is_within_allowed_roots(outside, [docs]) is False
    assert is_within_allowed_roots(docs / "../secret.txt", [docs]) is False
    try:
        link = docs / "link.txt"
        link.symlink_to(outside)
    except OSError:
        pytest.skip("symlinks unavailable")
    assert is_within_allowed_roots(link, [docs]) is False


def test_allowed_home_folders_keys(tmp_path):
    folders = allowed_home_folders(tmp_path)
    assert set(folders) == {"desktop", "documents", "downloads", "pictures", "music", "videos"}


# ---- documents ----------------------------------------------------------

def test_document_search_citations_and_skips(tmp_path):
    docs = tmp_path / "Documents"
    docs.mkdir()
    (docs / "notes.txt").write_text("alpha\nthe budget is set\nomega\n")
    (docs / "payload.exe").write_text("budget")
    results = search_documents("budget", home=tmp_path)
    assert len(results) == 1
    assert results[0]["path"].endswith("notes.txt")
    assert results[0]["line"] == 2
    assert "budget is set" in results[0]["snippet"]


def test_document_search_empty_query(tmp_path):
    assert search_documents("   ", home=tmp_path) == []


def test_documents_endpoint(client, tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    docs = tmp_path / "Documents"
    docs.mkdir()
    (docs / "a.md").write_text("hello FRIDAY world\n")
    body = client.get("/documents/search", params={"q": "friday"}).json()
    assert body["results"][0]["snippet"] == "hello FRIDAY world"
    assert client.get("/documents/search", params={"q": "  "}).status_code == 400


# ---- integrations -------------------------------------------------------

def test_integrations_unconfigured_by_default(monkeypatch):
    for var in (
        "FRIDAY_GITHUB_CLIENT_ID", "FRIDAY_GITHUB_CLIENT_SECRET",
        "FRIDAY_GOOGLE_CLIENT_ID", "FRIDAY_GOOGLE_CLIENT_SECRET",
    ):
        monkeypatch.delenv(var, raising=False)
    statuses = integrations.list_statuses()
    assert {s["name"] for s in statuses} == {
        "github", "gmail", "google-calendar", "google-drive"
    }
    assert all(s["configured"] is False for s in statuses)
    assert all(s["state"] == "not_configured" for s in statuses)


def test_integration_endpoint_and_404(client):
    body = client.get("/integrations/github").json()["integration"]
    assert body["name"] == "github"
    assert "repo:read" in body["scopes"]
    assert client.get("/integrations/nope").status_code == 404


def test_voice_metrics_endpoint(client):
    body = client.get("/voice/metrics").json()
    assert "wake_detections" in body["metrics"]
