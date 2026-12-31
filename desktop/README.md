# FRIDAY desktop shell (Electron) — scaffold status

Implemented: single-instance lock, per-session token generation, uvicorn
lifecycle management (loopback, health-wait, kill on quit), sandboxed
BrowserWindow (context isolation, no Node integration, denied popups),
restricted preload exposing only `{apiBase, token}` to the renderer
(`frontend/src/api.js` prefers `window.fridayAPI` when present).

Run (dev): build/start the Vite dev server, then from `frontend/`:

```bash
FRIDAY_DEV_URL=http://localhost:5173 npm run electron:dev   # Windows: $env:FRIDAY_DEV_URL=...
```

Not done (release steps, blocked on maintainer assets):
electron-builder packaging/installers, code signing (needs certificates),
auto-update, tray integration inside Electron (the Python `friday_tray.py`
still covers Windows), icon/packaging smoke tests on Windows hardware.
The scaffold is syntax-checked in CI-less local runs only — no GUI launch
was performed in the development environment for this change.
