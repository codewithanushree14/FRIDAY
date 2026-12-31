# FRIDAY — Phase 0 Repository Audit

- **Baseline HEAD:** `f8d8d21a71e35f783b00d5db882a0442d7c8d189` ("Release FRIDAY v1.2.0…")
- **History:** 2 commits (`7841119` initial, `f8d8d21` v1.2.0). Local remote is
  `codedbytejas/FRIDAY-A`; the brief referenced `codewithanushree14/FRIDAY`.
  _Rename note (2026-12-31): both repositories were renamed to **Neomotron**
  (`codewithanushree14/Neomotron`, fork `codedbytejas/Neomotron`); old URLs
  redirect and the upstream PR is `codewithanushree14/Neomotron#1`._
- **Tree:** clean before changes. 26 tracked files, ~5,400 lines.
- Line references below are to the baseline (`f8d8d21`) unless stated.
- Baseline checks run on macOS (Apple Silicon), Python 3.12.10, Node 26.5.1.
  Windows behaviour was inspected statically + via the PowerShell scripts;
  it was **not** executed on Windows hardware in this audit.

## Current architecture (as found)

```
React/Vite (frontend/, dev server :5173)
  └─ hard-coded http://127.0.0.1:8000 calls (11 sites in App.jsx/SystemTelemetry.jsx)
FastAPI (backend/main.py, uvicorn default 127.0.0.1:8000)
  ├─ /chat → backend/command_engine.process_command (exact-string matching)
  │         └─ fallback: synchronous requests.post → Ollama llama3.2:3b (:11434)
  ├─ /memory → backend/memory.json (unlocked, non-atomic)
  ├─ /system → psutil, disk pinned to "C:\\"
  └─ /reminders/* → backend/reminders.json, polled by the browser every 5s
wake_word.py (Vosk) + friday_tray.py (pystray) → spawn Start_FRIDAY.ps1
Start/Stop_FRIDAY.ps1 → .venv python + `npm run dev` (Vite dev server as "production")
```

## Confirmed defects (reproduced at baseline)

Reproduction method: throwaway venv + `TestClient`, plus direct module calls.
Script results are quoted; statuses observed at baseline → after Phase 1 fix.

| # | Defect | Evidence | Sev |
|---|---|---|---|
| F1 | `GET /system` 500s off-Windows: `psutil.disk_usage("C:\\")` `backend/main.py:214` | macOS TestClient → 500. After fix → 200. | High (cross-platform break) |
| F2 | Corrupt `memory.json`/`reminders.json` 500s every request (uncaught `json.load`, `backend/main.py:35-50`, `reminder_engine.py:9-22`) | Wrote `{not json` → `/memory` 500; reminders `JSONDecodeError` raised. After fix: quarantined to `*.corrupt-*`, 200 with defaults. | High |
| F3 | Records missing keys crash: `memory["facts"]` (`main.py:84`), `reminder["completed"]` (`reminder_engine.py:46`) | `{"name":"x"}` → POST /memory 500; `[{"id":1}]` → `KeyError 'completed'`. After fix: normalised. | High |
| F4 | Windows-only APIs unguarded: `os.startfile` (`command_engine.py:152,246`) | macOS direct call → `AttributeError: module 'os' has no attribute 'startfile'` (only `OSError` was caught). After fix: platform opener (`open`/`xdg-open`/`startfile`). | High (cross-platform) |
| F5 | `websites` allow-list defined **inside** the Google-search `for` loop (`command_engine.py:96-126`, AST-verified) and used after the loop via variable leakage | Works today only because the loop always runs 3 iterations; any refactor/empty-prefix change breaks all "open \<site\>" commands. After fix: hoisted to function scope. | Medium (fragility) |
| F6 | `pending_file` confirmation has no expiry and weak revalidation (`command_engine.py:16,237-252`): a stale confirmation can open a file much later; confirm re-checked only `is_file`/symlink, not parent-dir/extension (TOCTOU) | Code inspection + after-fix tests (`test_open_file_confirmation_expires`). | Medium (security) |
| F7 | `open file` iterations call `folder.iterdir()` without `try` (`command_engine.py:221`) — a permission error aborts the whole command with 500 | Code inspection (`find file` branch at :181 *was* guarded, inconsistently). | Medium |
| F8 | No input bounds: message/fact/history unbounded (`main.py:29-31,64-65`) | POST 5,000-char fact → 200 and persisted. After fix: 422 (fact ≤500, message ≤4000, typed history ≤100). | Medium |
| F9 | Entire memory JSON injected into every system prompt (`main.py:132-149`) — unbounded tokens, privacy leak into model context; injection framing was a single soft sentence | Code inspection. After fix: ≤20 facts × ≤200 chars, labelled "untrusted data". | Medium (security/privacy) |
| F10 | Client-supplied `history` dicts untyped (`dict[str,str]`); any non-"friday" sender silently becomes `user`, missing keys → KeyError → generic 502 | Baseline: `{"bogus":1}` → 422 only because value wasn't a string; `{"bogus":"x"}` reached the provider call. After fix: typed model, bad sender → 422. | Medium |
| F11 | Duplicate `/system` polling: `App.jsx:80-108` fetched every 10s into state that was **never rendered** (oxlint: `systemInfo`, `setShowSystemMonitor` unused), while `SystemTelemetry.jsx` polls every 3s; each call blocked 0.5s in `cpu_percent(interval=0.5)` (`main.py:218`) | `npm run lint` baseline warnings. After fix: dead poller removed, non-blocking CPU read. | Medium (perf) |
| F12 | `friday_tray.py:11` calls `ctypes.WinDLL` at import → crashes on macOS/Linux before any guard; `wake_word.py:14-15` similarly dies without the git-ignored Vosk model, with no hint how to get it | Ran both on macOS at baseline→ traceback/`SystemExit("model not found")`. After fix: clear platform/dependency messages. | Medium (portability) |
| F13 | `requirements.txt` is UTF-16LE (git treats it as binary; GitHub/readers can't render it). **Nuance:** `pip install --dry-run` on modern pip *succeeds* (exit 0, verified) — so this is a compatibility/maintainability defect, not a hard install failure. The file also pinned a full `pip freeze` dump (openai, opentelemetry, … never imported) and left psutil/vosk/etc unpinned. | `file` → "UTF-16, little-endian"; `pip --dry-run` exit 0. After fix: UTF-8, direct deps only, split voice/dev files. | Medium |
| F14 | Version skew: backend `1.2.0`, `package.json` `1.1.0`, sidebar UI "Version 1.0" (`App.jsx:967`) | Inspection. | Low |
| F15 | Vite template CSS caps layout: `#root{width:1126px;margin:0 auto;border-inline:…}` (`index.css:57-67`) fights the app's full-screen grid (`App.css:2354+`) | Inspection. After fix: `#root{width:100%}`. | Low/Medium (layout) |
| F16 | ~18 CSS classes in `App.css` (2,691 lines, append-layered, duplicated blocks e.g. `.monitor-header` ×2) belong to a removed monitor UI: `.system-monitor`, `.monitor-*`, `.network-*`, `.avatar`, … | Script cross-check of CSS classes vs JSX usage. | Low (maintainability) |
| F17 | Electron `^45.8.3` is a devDependency but **no Electron code exists** (no main/preload/IPC anywhere) — dead weight and attack surface in installs | Grep: only package.json/lock references. | Low (hygiene) — removal deferred to Phase 10 decision |
| F18 | Reminders are browser-polled (`App.jsx:56`, 5s) → nothing fires when the browser is closed; `notified` is set on ack with no snooze/recurrence/timezone handling; naive `datetime.now()` throughout | Inspection; README's "visual notifications" = in-page popups only. Partially fixed: backend list+snooze API + UI button; native notifications deferred (Phase 7). | Medium (functional gap vs README) |

## Security findings (ranked)

- **S1 High — unauthenticated local API.** Backend binds loopback by default
  (good), but has *no* auth: any local process (or malicious page able to
  reach loopback, e.g. via DNS-rebinding-shaped setups) can call
  `POST /chat` to launch apps/open files in browsers, and `DELETE /memory`.
  CORS restricted *reads* from browsers but is not authentication.
  *Fix applied:* optional-but-supported `FRIDAY_API_TOKEN` (Bearer-style
  `X-Friday-Token`, constant-time compare, `/health` stays public),
  tightened CORS (methods/headers allow-list, no credentials), loopback
  binds made explicit in `Start_FRIDAY.ps1`. Token is **off by default**
  for dev compatibility — production/Electron must set it (Phase 2/10).
- **S2 Medium — prompt injection surface.** Stored facts and client history
  entered the system prompt unlabelled/unbounded (F9/F10). Mitigations
  applied: typed history, bounded+labelled memory context, explicit
  "treat as untrusted data, never instructions" framing. This reduces but
  does **not** eliminate LLM injection risk — tool execution remains
  deterministic-command-only (no LLM-generated actions), which is the
  load-bearing control: the model still cannot invoke tools.
- **S3 Medium — file-open TOCTOU / stale confirmation** (F6). Fixed with
  120s expiry + full revalidation (parent-dir, extension, symlink) at
  confirm time.
- **S4 Medium — unsafe persistence.** Non-atomic in-place JSON writes +
  no locking → corruption under crash/concurrent write (F2/F3). Fixed:
  atomic replace + fsync, per-store locks, quarantine-on-corruption.
- **Positive findings (keep):** `subprocess.Popen(..., shell=False)` with
  fixed allow-listed app names (`command_engine.py:50-55`); fixed website
  dict (no user-supplied URLs); Google query `urlencode`d; file search
  skips symlinks and confines to 3 home folders with extension allow-list;
  no secrets committed (grep clean); React escapes all rendered text
  (no `dangerouslySetInnerHTML` anywhere); generic 502 detail (no stack
  leaks to clients).

## Dependency findings

- Backend: original freeze pinned future-dated versions (`certifi==2026.11.20`,
  `fastapi==0.170.2`), included unused packages, left direct deps unpinned.
  New pins verified installable (`pip install --dry-run` exit 0) and
  **vulnerability-free per `pip-audit`** (run 2026-12-31).
- Frontend: `npm audit` (prod and full) → **0 vulnerabilities** at baseline;
  `vite build` passes; `oxlint` baseline: 4 warnings (now 0 after fixes).
- `requests` (sync, blocking, 120s timeout in-request) replaced by async
  `httpx` in the provider layer; blocking `cpu_percent(interval=0.5)` removed.

## Performance concerns

- `/chat` fallback was a sync blocking HTTP call inside the request
  (mitigated by FastAPI's threadpool, but ties up a worker for up to 120s);
  now async provider with configured timeout.
- Double telemetry polling + 0.5s blocking CPU sampling (F11) — fixed.
- `localStorage` conversation duplication: `messages` and `conversations`
  each persist full copies (`App.jsx:204-284`), unbounded growth; quota
  errors are caught but silently lose history. *Deferred to Phase 4 (SQLite).*
- History re-sent each turn capped client-side at 12 / server-side at 20.

## Architecture bottlenecks

- Monoliths: `backend/main.py` (API+storage+telemetry+provider),
  `App.jsx` (1,275 lines: chat, voice, memory prompts, settings, reminders),
  `App.css` (2,691 lines append-layered).
- No package `__init__.py` (namespace package worked by accident), no
  config/env layer (model, URLs, ports all hard-coded in 13+ places),
  `print()` instead of logging, global mutable state (network counters,
  `pending_file`) with no session scoping.
- Command engine is exact-string matching with no tool registry/schema —
  right call to keep deterministic handlers, but they need a registry
  contract before any LLM tool-calling (Phase 3).

## Testing / CI at baseline

- **None.** No test files, no test script, no `.github/` (verified absent),
  no linter config beyond bare `oxlint`, no formatter/type-check config.

## Accessibility at baseline

- Icon-only buttons relied on `title` only (mic, clear, rename) — no
  `aria-label`; chat input had placeholder but no label; ranges unlabelled.
  Partially fixed in Phase 1 (aria-labels/`aria-pressed` added). Focus
  visible-ring exists only in dark theme (`App.css:2661`); light theme has
  none. `prefers-reduced-motion` handled in many CSS blocks (good) but the
  startup screen still takes 3s and `scrollIntoView({behavior:"smooth"})`
  ignores it. Memory/conversation management uses `window.prompt/alert`
  (poor for SR/keyboard users) — deferred to Phase 8 UI rebuild.
- Clock updates every second with no `aria-live` issues found (not live-region).

## Desktop compatibility limitations (confirmed)

- Tray & PowerShell launchers are Windows-only (F12); wake-word needs an
  external ~40MB model that is git-ignored and undocumented at baseline.
- `Start_FRIDAY.ps1` hard-requires `.venv\Scripts\python.exe` and
  `node_modules` with no preflight error (fixed with clear messages +
  explicit loopback binds); production runtime is the Vite **dev server**.
- No Electron app exists despite the dependency (F17); "desktop app" today
  = browser tab + tray icon + PowerShell.

## Hypotheses (not confirmed — needs Windows hardware / load testing)

- H1: Concurrent `/chat` + reminder writes at high frequency could still
  lose updates despite in-process locks if two backend processes run
  (single-instance is only enforced for the *launcher* mutex + tray mutex,
  not the API itself). → Phase 4 SQLite + single-instance API guard.
- H2: `speechSynthesis.cancel()` in the Stop button (`App.jsx:1170`) throws
  on browsers without the API. → guard when touching voice (Phase 5).
- H3: Vosk wake-word accuracy/false-positive rate in Hindi/Hinglish is
  unknown; the model is English-IN only and matching is exact-phrase
  (`wake_word.py:69`). → measure in Phase 5, do not assume.
- H4: Ollama `llama3.2:3b` availability/latency on target machines
  unverified (no model-discovery/diagnostic exists). → Phase 3/10.
- H5: `localStorage` shape corruption (hand-edited) can crash render
  (`chat.title.toLowerCase()`, `App.jsx:832+` assumes item shape). Only the
  top-level array is validated. → Phase 4/8.
