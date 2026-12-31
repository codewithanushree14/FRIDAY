# FRIDAY Security Model & Permissions Guide

## Threat model (local-first, single user)
Untrusted inputs: LLM output, stored memories, web/document content,
client-supplied history, local processes on the same machine, malicious
websites timing requests at loopback services.

## Controls
- **Binds:** backend and Vite dev server are loopback-only (launcher passes
  `--host 127.0.0.1`); CORS allow-list is localhost dev origins only.
- **Auth:** optional `FRIDAY_API_TOKEN` (constant-time compare, all routes
  except `/health`); `Start_FRIDAY.ps1` and the Electron shell generate a
  per-session token and inject it via environment/preload — never commit it.
- **Model containment:** the LLM has no tool access and cannot actuate
  anything. Commands are exact-match deterministic handlers over fixed
  allow-lists (apps, websites, folders, extensions). Stored memories enter
  prompts bounded (≤20×200 chars) and labelled untrusted data.
- **Execution:** `subprocess` argv lists only, `shell=False`;
  `webbrowser` only for fixed URLs / URL-encoded search queries.
- **Filesystem:** approved home folders only; symlink refusal; parent-dir
  revalidation at file-open confirmation; 120s confirmation expiry.
- **Persistence:** SQLite WAL + corruption quarantine; legacy import never
  overwrites originals.
- **Audit:** JSONL trail (auth rejections, memory deletions, grants,
  approvals, snoozes) without message contents; 5MB single rotation.

## Permission matrix

| Class | Meaning | Default |
|---|---|---|
| READ | queries, open allow-listed apps/folders/sites by typed command | allowed |
| WRITE | mutates own state (reminders, memory) | allowed for reversible own-data writes; gated tools (open_file) need conversational confirm or a time-boxed grant |
| DESTRUCTIVE | irreversible deletes | explicit confirm every time (UI confirm + token); no chat tool classified DESTRUCTIVE |
| EXTERNAL | browser/network egress by typed command | allowed (typed intent = confirmation); integrations need OAuth consent (not yet implemented) |
| PRIVILEGED | shell, clipboard, screenshots, credentials | **denied**; unimplemented by design |

## Known gaps (honest list)
Token auth is off unless configured outside the launchers; no rate
limiting; `localStorage` conversations are unencrypted at rest (browser
profile trust boundary); Windows toast/Wake-word behaviour unverified on
Windows hardware here; OAuth connectors not implemented (status API only).
