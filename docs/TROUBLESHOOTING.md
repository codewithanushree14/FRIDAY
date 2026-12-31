# FRIDAY Troubleshooting

## Backend won't start
- `ModuleNotFoundError: backend...`: run from the repo root
  (`python -m uvicorn backend.main:app ...`), not from inside `backend/`.
- Windows launcher errors: run the preflight messages — it checks
  `.venv\Scripts\python.exe` and `frontend\node_modules` exist.
- Port in use: another FRIDAY (or stray uvicorn/Vite) is running; stop it
  (`Stop_FRIDAY.ps1` on Windows) or set `FRIDAY_BACKEND_PORT` (Electron) /
  another `--port`.

## Chat works for commands but not conversation (502)
Ollama isn't running or the model is missing: `ollama pull llama3.2:3b`,
check `curl http://127.0.0.1:11434/api/tags`. Override model/URL with
`FRIDAY_MODEL` / `FRIDAY_OLLAMA_URL`.

## 401 Unauthorized everywhere
A token is set on the backend (`FRIDAY_API_TOKEN`) but the frontend has
none: set the matching `VITE_FRIDAY_TOKEN` before `npm run dev`, or use
`Start_FRIDAY.ps1` / the Electron shell which inject it per-session.

## Reminders don't pop up
The backend scheduler announces natively while the backend runs; the
in-app popup needs an open tab polling. If the whole app was closed,
reminders are caught up (shown as due) at next launch. Check
`FRIDAY_SCHEDULER_INTERVAL` isn't `0` if native notifications are missing,
and that the OS notification permission allows the terminal/Python app.

## Wake word does nothing
Install `backend/requirements-voice.txt`, place the Vosk small English
(IN) model at `models/vosk-model-small-en-in-0.4`, and run on Windows via
`friday_tray.py` → "Enable microphone". It is exact-phrase ("hey friday")
and English-only.

## Data looks reset
Check for quarantine files (`backend/*.corrupt-*`): corrupt stores are
renamed aside and recreated. Legacy `memory.json`/`reminders.json` are
imported once into SQLite and left untouched as backups.
