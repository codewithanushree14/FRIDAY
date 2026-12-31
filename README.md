# FRIDAY — Personal AI Assistant

FRIDAY is a local-first personal AI assistant: a React command centre talks
to a FastAPI backend that runs deterministic local commands (time, apps,
files, reminders) and falls back to a **local** Ollama model for chat.
The model has no tool access — every action is performed by fixed,
allow-listed handlers in `backend/command_engine.py`.

> Status: stabilisation release after the Phase 0 audit (`docs/AUDIT.md`).
> Not yet a packaged desktop app — the "production" runtime is still the
> Vite dev server + uvicorn (see *Known limitations*).

## Features

- Conversations via local Ollama (`llama3.2:3b` by default), with bounded,
  clearly-labelled memory context
- Deterministic commands: time/date, approved apps (Calculator, Notepad,
  Paint, Explorer, VS Code), approved websites, Google search, approved
  folders, file search (top-level, 3 home folders), file open **with
  confirmation + expiry + revalidation**, reminders (relative & clock times)
- Reminders with backend due-checks, acknowledge + snooze (10 min), and a
  backend scheduler that raises native OS notifications while the backend runs
- Explicit memories (`/memory`) with validation and corruption recovery
- Real system telemetry (`/system`) on Windows, macOS and Linux
- Browser voice input/output (Web Speech API; accuracy depends on the
  browser), optional Vosk wake-word + tray on Windows

## Quick start

Prereqs: Python 3.11+, Node 20+, Ollama running locally with the model:

```bash
ollama pull llama3.2:3b
```

Backend (from repo root — the package imports require this):

```bash
python -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt   # Windows: .venv\Scripts\python -m pip ...
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Frontend:

```bash
cd frontend && npm ci && npm run dev -- --host 127.0.0.1 --strictPort
```

Open http://localhost:5173. On Windows, `Start_FRIDAY.ps1` / `Stop_FRIDAY.ps1`
do the same with preflight checks and write `friday-processes.json`.

### Configuration (environment variables)

| Variable | Default | Purpose |
|---|---|---|
| `FRIDAY_API_TOKEN` | _(unset = off)_ | If set, every route except `/health` requires header `X-Friday-Token: <value>` |
| `VITE_FRIDAY_TOKEN` | _(unset)_ | Frontend counterpart of the token (build-time; dev only) |
| `VITE_API_BASE_URL` | `http://127.0.0.1:8000` | Backend base URL for the frontend |
| `FRIDAY_OLLAMA_URL` | `http://127.0.0.1:11434` | Local model server |
| `FRIDAY_MODEL` | `llama3.2:3b` | Model name |
| `FRIDAY_MODEL_TIMEOUT` | `120` (5–300) | Model request timeout, seconds |
| `FRIDAY_CORS_ORIGINS` | `localhost:5173,127.0.0.1:5173` | Comma-separated CORS allow-list |
| `FRIDAY_DB_PATH` | `backend/friday.db` | SQLite database (memory + reminders) |
| `FRIDAY_SCHEDULER_INTERVAL` | `5` | Reminder-scheduler poll seconds; `0` disables native notifications |

On Windows, `Start_FRIDAY.ps1` generates a per-session token automatically
and passes it to both processes via the environment.

For anything beyond single-user local dev, set `FRIDAY_API_TOKEN` (and the
matching frontend value). The backend always binds loopback in the launcher.

### Optional: wake-word + tray (Windows only)

```powershell
.venv\Scripts\python -m pip install -r backend/requirements-voice.txt
# extract the Vosk small English (IN) model into models\vosk-model-small-en-in-0.4
python friday_tray.py
```

## Tests & CI

```bash
python -m pip install -r backend/requirements-dev.txt
python -m pytest backend/tests -q     # 52 tests at this release
cd frontend && npm run lint && npm run build && npm test   # +5 frontend tests
```

GitHub Actions (`.github/workflows/ci.yml`) runs the backend suite and the
frontend lint/build/audit on Windows, macOS and Linux.

## Architecture

See `docs/ARCHITECTURE.md` (current structure, target design, ADRs) and
`docs/AUDIT.md` (evidence-based baseline audit with reproduced defects).

```
React UI ──api.js──▶ FastAPI ──▶ command_engine (deterministic)
                                └▶ OllamaProvider ──▶ local Ollama
             stores: SQLite friday.db (one-time import from legacy
                     memory.json/reminders.json, corruption-quarantining)
```

## Privacy

Local inference and storage by default. The SQLite DB, audit log
(`backend/friday-audit.jsonl`, event types only — no message contents),
conversations (localStorage), logs and the Vosk model directory are
git-ignored. Note:
browser Web Speech recognition may send audio to the browser vendor's
service; the model/context is never sent to a hosted API unless you point
`FRIDAY_OLLAMA_URL` at one.

## Known limitations

- Desktop app: an Electron shell scaffold exists in `desktop/` (sandboxed,
  single-instance, owns the backend + token) but is not packaged/signed
  yet — installers need electron-builder config + signing certificates.
  The dev-server flow above remains the supported runtime.
- Reminders: a backend scheduler raises native notifications while the
  backend process runs (no tab needed), and the in-app popup still appears
  when a tab is open. If the whole app is closed, reminders fire on next
  launch instead (missed-reminder catch-up). Recurring reminders are not
  yet implemented.
- Conversation history still lives in browser `localStorage` (unbounded
  duplicate copies); memories/reminders are already on SQLite, conversations
  migrate in a later Phase 4 increment.
- Wake-word/tray are Windows-only; macOS/Linux use the web UI directly.
- Chat fallback needs a running Ollama with the configured model, otherwise
  `/chat` returns 502 for non-command messages (commands still work).

## Developer

An independent project exploring artificial intelligence, full-stack
development, human-computer interaction and personal productivity automation.
