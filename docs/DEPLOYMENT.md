# FRIDAY Deployment & Packaging Guide

## Supported today (dev-grade runtime)
Windows via `Start_FRIDAY.ps1`/`Stop_FRIDAY.ps1`; macOS/Linux via the
manual uvicorn+Vite commands in `README.md`. Both bind loopback only and
are single-user, single-machine by design.

## Configuration
All deployment choices are environment variables (see README table):
token, DB path, model URL/name/timeout, CORS origins, scheduler interval,
Electron port/python (`FRIDAY_PYTHON`, `FRIDAY_BACKEND_PORT`,
`FRIDAY_DEV_URL`).

## Desktop packaging (Phase 10, in progress)
`desktop/main.cjs` (Electron main) + `desktop/preload.cjs` scaffold exists:
single-instance, token generation, backend lifecycle, hardened window.
Remaining release work: electron-builder configuration, platform
installers, code signing (requires maintainer certificates — BLOCKED
without them), auto-update, and packaging smoke tests per OS.

## Upgrade / rollback
- Data: SQLite schema is versioned (`PRAGMA user_version`, currently 2);
  migrations only add tables, v1 data preserved. Legacy JSON imports are
  one-time and non-destructive, so rollback = restore previous code +
  the untouched JSON files.
- Code: release branches per phase (`phase1-stabilization`); CI gate =
  backend+frontend matrices green, audits clean, packaging smoke (once
  packaging exists).

## Multi-machine/server deployment
Not a goal: FRIDAY is a local-first desktop assistant. Do not expose the
API beyond loopback; the token is a seatbelt, not a server auth system.
