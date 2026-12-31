# FRIDAY — Release-Readiness Report (Phase 0 + Phase 1 stabilisation)

- **Baseline commit:** `f8d8d21a71e35f783b00d5db882a0442d7c8d189`
- **Final implementation commit:** _(none — changes are an uncommitted working
  tree on `main`; commit/push requires maintainer authorisation)_
- **Platforms actually executed:** macOS (Apple Silicon), Python 3.12, Node 26.
  Windows/macOS/Linux matrix exists in CI but had **not run at time of writing**
  (no remote push authorised) — treat CI as configured, not green, until the
  first Actions run is observed.

## Changes by phase

- **Phase 0 — Audit:** `docs/AUDIT.md` (18 confirmed findings F1–F18 with
  reproductions, security S1–S4, hypotheses H1–H5 explicitly separated).
- **Phase 1 — Foundation:** backend split into `config.py`,
  `providers.py`, `memory_store.py`, `json_store.py`, hardened
  `reminder_engine.py`, cross-platform `command_engine.py` fixes,
  UTF-8 minimal pinned requirements (+ voice/dev splits), `frontend/src/api.js`,
  dead telemetry poller removed, `#root` layout fix, aria-labels, snooze UI,
  CI workflow, 24-test pytest suite, README rewrite.
- **Phase 2 — Security (partial):** optional `FRIDAY_API_TOKEN` auth
  (constant-time, `/health` public), tightened CORS, explicit loopback binds,
  input bounds, bounded+labelled memory injection, pending-file expiry +
  TOCTOU revalidation, atomic/corruption-safe persistence.
- **Phase 7 — Reminders (partial):** `GET /reminders`, `POST …/snooze`
  (API + UI button). Browser-close delivery still pending.

## Modified / added files

Modified: `.gitignore`, `README.md`, `Start_FRIDAY.ps1`, `backend/main.py`,
`backend/command_engine.py`, `backend/reminder_engine.py`,
`backend/requirements.txt` (UTF-16→UTF-8), `friday_tray.py`, `wake_word.py`,
`frontend/src/App.jsx`, `App.css`, `index.css`, `SystemTelemetry.jsx`.
Added: `.github/workflows/ci.yml`, `backend/__init__.py`, `backend/config.py`,
`backend/json_store.py`, `backend/memory_store.py`, `backend/providers.py`,
`backend/requirements-dev.txt`, `backend/requirements-voice.txt`,
`backend/tests/{conftest,test_api,test_command_engine}.py`,
`frontend/src/api.js`, `docs/{AUDIT,ARCHITECTURE,RELEASE_READINESS}.md`.

User data compatibility: `memory.json`/`reminders.json` formats unchanged;
missing keys are normalised on read; corrupt files are quarantined
(`*.corrupt-<timestamp>`, git-ignored), never silently deleted.

## Test commands and real results (2026-12-31, this machine)

| Command | Result |
|---|---|
| `pytest backend/tests -q` | **24 passed**, 1 upstream deprecation warning |
| `npm run lint` (frontend) | clean (baseline had 4 warnings) |
| `npm run build` | passes (238 kB JS / 74 kB gzip) |
| `npm audit --omit=dev` / full | 0 vulnerabilities |
| `pip-audit -r backend/requirements.txt` | no known vulnerabilities |
| `pip install --dry-run -r backend/requirements-dev.txt` | exit 0 |
| uvicorn smoke (health/system/chat/memory/reminders) | 200s; model path correctly 502 with no Ollama running |
| Baseline repro script re-run | all F1–F10 symptoms resolved (see AUDIT) |

Frontend component tests, Windows execution, Ollama-on-machine, Vosk
accuracy: **not run / not measured** — no claims made.

## Decision: NO-GO for production release; GO for merge as stabilisation

Blockers for a production claim: token auth off by default; no Electron
shell/packaging (dev server is the runtime); reminders depend on an open
browser tab; conversation storage still unbounded `localStorage`; no
frontend tests; Windows tray/launcher path not executed on Windows in this
audit; CI configured but not yet observed green on a remote runner.

## Next increments (ordered)

1. Push branch → observe CI matrix green (3 OS × Python 3.11/3.12, Node 20/22).
2. Phase 2 completion: mandatory token issued by launcher, audit log,
   permission matrix for command classes.
3. Phase 4: SQLite store behind `memory_store`/`reminder_engine` interfaces
   with one-time JSON import.
4. Phase 7: backend scheduler thread + OS notifications.
5. Phase 3: tool registry schemas over existing deterministic handlers
   (model still cannot actuate without approval checkpoints).
6. Phase 10: Electron shell (sandboxed, context-isolated) owning backend
   lifecycle/token; then packaging smoke tests.

---

## Addendum — increment 2 (same day, branch `phase1-stabilization`)

Landed after the report above: memories+reminders migrated to SQLite v1
(`backend/sqlite_store.py`, one-time legacy JSON import, originals kept as
backup — verified end-to-end against realistic legacy files), backend
reminder scheduler with native notifications (`scheduler.py`/`notify.py`;
Windows toast command shape-tested only, not executed on Windows hardware),
JSONL audit trail (`audit.py`, no message contents), per-session token
generation in `Start_FRIDAY.ps1`. Test count: **35 passed**. The Phase 1
commit (`7b82681`) plus this increment are pushed on `phase1-stabilization`;
CI status must be read from GitHub Actions for the latest run.

## Addendum — increment 3 (Phases 3/5/6/8/9/10/11/12)

Agent runtime with tool registry, permission classes and time-boxed grants;
schema v2 (tasks + permission_grants, v1→v2 migration tested); OS adapter
with containment checks; local document search with citations; integration
status registry (live OAuth BLOCKED on user credentials); voice
matching/metrics module; agent-activity UI panel with approve/cancel;
Electron scaffold (`desktop/`, syntax-checked, GUI/packaging not executed);
5 frontend tests (Vitest); PRD/SRS/API-reference/security/testing/
deployment/troubleshooting docs. Totals: **52 backend + 5 frontend tests
passing locally**. Still NO-GO for production release: packaging/signing,
live OAuth, Windows-hardware verification, and remote-CI observation
remain outstanding (see blockers above).
