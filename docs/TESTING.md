# FRIDAY Testing Strategy

## Suites (run in CI on Windows/macOS/Linux)
- Backend: `python -m pytest backend/tests -q` — API contracts/validation,
  auth + CORS boundaries, memory/reminder CRUD, SQLite migration (incl.
  v1→v2 upgrade) and corruption recovery, agent lifecycle + approval +
  grants, OS-adapter containment (traversal/symlinks), document search,
  integrations status, voice matching/metrics, scheduler announce-once,
  notification command construction/escaping, audit-trail contents.
  Security regressions live here permanently: prompt-injection framing
  (memories labelled untrusted + bounded), file-confirm expiry, symlink
  refusal, unknown-tool/privileged denial.
- Frontend: `npm test` (Vitest + jsdom) — SystemTelemetry loading/metrics/
  error states with mocked fetch; `apiFetch` base-URL and bridge-token
  header behaviour.

## Commands
```bash
python -m pip install -r backend/requirements-dev.txt
python -m pytest backend/tests -q
cd frontend && npm ci && npm run lint && npm run build && npm test
node --check ../desktop/main.cjs && node --check ../desktop/preload.cjs
pip-audit -r backend/requirements.txt ; npm audit --omit=dev
```

## Not automated (needs hardware/accounts)
Windows tray/launcher execution, PowerShell scripts, Electron GUI launch,
native toast delivery, Vosk accuracy/false-positive measurement, real
Ollama latency, OAuth flows. Track as manual release-gate checks.
