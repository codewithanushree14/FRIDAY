# FRIDAY — Software Requirements Specification (summary)

## Functional requirements
- FR-1 Chat endpoint classifies deterministic commands first; unmatched
  messages go to the configured local model with bounded memory context.
- FR-2 Commands are limited to the registered tool allow-list
  (`backend/tools.py`); unknown/unregistered actions are never executed.
- FR-3 Approval-gated tools pause as AWAITING_APPROVAL tasks; approve/cancel
  endpoints (and conversational confirm/cancel) resume them.
- FR-4 Memories CRUD with validation (≤500 chars), dedupe, deletion.
- FR-5 Reminders: create (relative/clock), list, due computation, ack,
  snooze 1–1440 min; backend scheduler announces due items natively.
- FR-6 `/system` returns real psutil metrics on Win/macOS/Linux; missing
  sensors degrade to null, never 500.
- FR-7 Local document search returns path+line citations for text files in
  approved home folders only.
- FR-8 Voice: push-to-talk (browser Web Speech) and optional Vosk wake
  word (exact-phrase match, sidecar process).

## Non-functional requirements
- NFR-1 Loopback-only binds; optional-but-supported token auth on all
  routes except /health; CORS allow-list only.
- NFR-2 No secrets in repo; credentials via env/OS store only.
- NFR-3 Corrupt local stores quarantine and recover, never 500 the API.
- NFR-4 Atomic/locked writes; SQLite WAL for concurrent access.
- NFR-5 Audit trail for security-relevant events without message contents.
- NFR-6 CI on Windows/macOS/Linux; backend 3.11/3.12, frontend 20/22.

## Constraints
- Model must never invoke tools or claim unverified success.
- PRIVILEGED capabilities (shell, clipboard, screenshots, credential
  access) are denied by default and unimplemented.
