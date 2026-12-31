# FRIDAY — Architecture & Modernisation Roadmap

## Current (post-Phase-1) structure

```
frontend/src/
  main.jsx, ErrorBoundary.jsx
  App.jsx            chat UI, settings, voice (Web Speech), reminder popups
  SystemTelemetry.jsx  /system polling (3s)
  api.js             NEW: single API base + optional token header
backend/
  main.py            FastAPI app: routes, auth middleware, CORS, /system
  config.py          NEW: env-driven Settings (model, URLs, timeouts, CORS)
  providers.py       NEW: OllamaProvider (async httpx) behind chat() interface
  command_engine.py  deterministic commands (time/date/apps/sites/files/reminders)
  memory_store.py    explicit memories (SQLite-backed, legacy JSON import)
  reminder_engine.py reminders (SQLite-backed, snooze, due computation)
  sqlite_store.py    schema v1, WAL, legacy-JSON import, corruption quarantine
  scheduler.py       backend reminder poller -> native notifications
  notify.py          OS notification adapter (osascript/notify-send/toast)
  audit.py           append-only JSONL audit trail (no message contents)
  json_store.py      corruption-quarantining loaders (legacy import + fallback)
  tests/             NEW: pytest suite (API, commands, security boundaries)
wake_word.py, friday_tray.py   Windows tray + Vosk wake-word (guarded)
Start/Stop_FRIDAY.ps1          launcher (explicit loopback, preflight checks)
.github/workflows/ci.yml       NEW: backend+frontend on Win/mac/Linux
```

Data flow for chat: `POST /chat` → deterministic command engine first
(structured `source:"command"`), else bounded-memory context + typed history
→ provider (`source:"model"`). The model has **no tool access** today, so it
cannot cause side effects; deterministic handlers remain the only actuators,
each with fixed allow-lists.

## Target architecture (Phases 2–10)

- **API layer**: routers per domain (chat, memory, reminders, system,
  permissions, tasks), typed request/response schemas everywhere,
  centralised error envelope.
- **Agent runtime (Phase 3)**: task state machine
  `CREATED→PLANNING→AWAITING_APPROVAL→EXECUTING→VERIFYING→COMPLETED`
  (+FAILED/CANCELLED/BLOCKED/PARTIAL), provider abstraction extended to
  tool-calling with per-tool JSON schemas, bounded iterations/timeouts,
  approval checkpoints via the permission engine. Deterministic handlers
  become tools registered in the same schemas.
- **Permission engine (Phase 2)**: capability classes READ / WRITE /
  DESTRUCTIVE / EXTERNAL / PRIVILEGED; per-tool grants, session-scoped,
  audited to SQLite. Backend token auth becomes mandatory, issued by the
  desktop shell (never embedded in the renderer bundle).
- **Memory (Phase 4)**: SQLite (`conversations`, `messages`, `facts`,
  `candidate_facts`, `preferences`, `tool_executions`, `tasks`,
  `reminders`, `permission_grants`, `audit_events`) with versioned
  migrations; JSON stores import once on first run and are left untouched
  as backup. Facts vs instructions kept in separate tables; retrieval is
  relevance/budget-capped; optional local embeddings behind a flag.
- **Reminders (Phase 7)**: backend-owned scheduler (survives browser
  close), timezone-aware ISO timestamps, native notifications via the
  desktop shell, missed-reminder catch-up, snooze/recurrence (snooze API
  already landed in Phase 1).
- **Voice (Phase 5)**: VAD → STT → agent → TTS pipeline abstraction;
  wake-word stays an offline sidecar with measured FP/accuracy budgets;
  push-to-talk remains the reliable primary path.
- **Desktop (Phase 10)**: Electron/main process owns backend lifecycle,
  token generation, single-instance, tray; sandboxed renderer with
  context-isolated preload exposing a small typed IPC surface only.
  Windows first; macOS/Linux adapters after parity tests.

## Architecture Decision Records (condensed)

- **ADR-1 Keep deterministic-first chat.** Exact-match handlers stay ahead
  of the LLM; the model never actuates. Rationale: today's handlers are
  safe precisely because they cannot be talked into new behaviour.
- **ADR-2 JSON now, SQLite next.** Atomic+locked JSON with corruption
  quarantine removes the 500-on-corruption class without a risky storage
  migration mid-stabilisation. SQLite migration is one store-swap away
  because `memory_store`/`reminder_engine` already own their formats.
- **ADR-3 Env config, loopback always.** No config files with secrets in
  repo; `FRIDAY_*` env vars; binds pinned to 127.0.0.1 in launcher + docs.
- **ADR-4 No TypeScript big-bang.** Migrate per-module when the Phase 8 UI
  work touches them; contracts are already typed at the API boundary.

## Phase status

| Phase | State |
|---|---|
| 0 Audit | ✅ `docs/AUDIT.md` |
| 1 Foundation | ✅ this change: config/providers/stores split, tests, CI, lint-clean frontend, cross-platform fixes |
| 2 Security | ◐ token auth (+ per-session generation in `Start_FRIDAY.ps1`), CORS tightening, bounded prompts, audit log landed; permission matrix/UI pending |
| 3 Agent runtime | ◐ tool registry + persisted task state machine + approval checkpoints landed (`tools.py`, `agent.py`, schema v2); LLM planning/tool-calling pending behind provider capability detection |
| 4 Memory/SQLite | ◐ memories+reminders on SQLite v1 with one-time JSON import (`backend/sqlite_store.py`); conversations still in localStorage, embeddings/export pending |
| 5 Voice | ◐ wake-phrase logic + metrics module extracted/tested (`voice.py`), guards; live accuracy/latency measurement pending microphone hardware |
| 6 Desktop automation | ◐ `os_adapter.py` (opener, allowed roots, containment) + hardened allow-listed actions; clipboard/screenshot/shell PRIVILEGED = denied by design |
| 7 Reminders | ◐ snooze + list API + backend scheduler with native notifications landed; recurrence/timezone-aware storage pending (timestamps still naive local) |
| 8 UI | ◐ agent-activity panel with approve/cancel, aria-live status, focus rings, reduced-motion scroll; full command-centre rebuild pending |
| 9 Integrations | ◐ local document search with citations ✅; GitHub/Gmail/Calendar/Drive = status registry only — BLOCKED on user OAuth credentials/consent flow |
| 10 Electron/distribution | ◐ sandboxed Electron scaffold (`desktop/`) owning backend lifecycle+token; packaging/signing BLOCKED on certificates |
| 11 Testing/quality | ◐ 52 backend + 5 frontend tests, CI matrix, audits (pip-audit/npm audit clean locally) |
| 12 Docs | ✅ audit, architecture/ADRs, PRD, SRS, API reference, security model, testing, deployment, troubleshooting, release-readiness |
