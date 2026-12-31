# FRIDAY Backend API Reference

Base URL: `http://127.0.0.1:8000` (loopback). When `FRIDAY_API_TOKEN` is
set, all routes except `GET /health` require header `X-Friday-Token`.
Errors: `{"detail": "..."}`; validation failures are FastAPI 422s.

| Method & path | Purpose | Notes |
|---|---|---|
| `GET /` | liveness banner | |
| `GET /health` | health (public) | used by launchers/Electron |
| `POST /chat` | `{message≤4000, history≤100[{sender:user\|friday,text≤4000}]}` → `{reply, source: command\|model, task?}` | commands via agent lifecycle; else local Ollama (502 if model down) |
| `GET /memory` | full memory object | |
| `POST /memory` | `{fact≤500}` | deduped; audited adds not recorded, deletes are |
| `DELETE /memory` | clear all facts | audited |
| `DELETE /memory/{index}` | delete fact by index | 404 if out of range; audited |
| `GET /system` | psutil metrics | nulls where sensors unavailable |
| `GET /reminders` | pending reminders | |
| `GET /reminders/due` | due & unacknowledged | polled by UI; scheduler also uses this |
| `POST /reminders/{id}/notified` | mark acknowledged | |
| `POST /reminders/{id}/snooze` | `{minutes 1–1440}` reschedule | audited |
| `GET /tasks?limit=` | agent tasks, newest first | states: CREATED/EXECUTING/VERIFYING/AWAITING_APPROVAL/COMPLETED/FAILED/CANCELLED/BLOCKED |
| `GET /tasks/{id}` | one task | |
| `POST /tasks/{id}/approve` | run confirmation step | audited |
| `POST /tasks/{id}/cancel` | cancel paused task | audited |
| `GET /permissions` | `{policies[], grants[]}` | per-tool class + approval state |
| `POST /permissions/grant` | `{tool, minutes}` time-boxed grant | 404 unknown tool; audited |
| `GET /documents/search?q=` | local text search | `{results:[{path,line,snippet}]}` |
| `GET /integrations` | connector config status | no secrets returned |
| `GET /integrations/{name}` | one connector status | 404 unknown |
| `GET /voice/metrics` | wake/latency counters snapshot | in-process metrics |

Data stores: SQLite `friday.db` (schema v2: memories, reminders,
permission_grants, tasks, profile/meta). Legacy `memory.json` /
`reminders.json` are imported once if present and left untouched.
