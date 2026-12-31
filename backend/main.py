"""FRIDAY backend API.

Run from the repository root:  python -m uvicorn backend.main:app
Binds to loopback via uvicorn's default (see Start_FRIDAY.ps1, which passes
--host 127.0.0.1 explicitly). When FRIDAY_API_TOKEN is set, every route
except /health requires the X-Friday-Token header.
"""

import hmac
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import psutil
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from backend import memory_store
from backend.config import (
    MAX_FACT_CHARS_IN_PROMPT,
    MAX_HISTORY_ITEMS,
    MAX_INJECTED_FACTS,
    api_token,
    default_db_path,
    get_settings,
)
from backend import agent, audit, documents, integrations, permissions, voice
from backend.providers import OllamaProvider, ProviderError, SYSTEM_PROMPT
from backend.scheduler import start_scheduler
from backend.reminder_engine import (
    get_due_reminders,
    get_reminders,
    mark_reminder_notified,
    snooze_reminder,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("friday")

settings = get_settings()
provider = OllamaProvider(settings)


@asynccontextmanager
async def lifespan(_app):
    scheduler = None
    if settings.scheduler_interval_seconds > 0:
        scheduler = start_scheduler(settings.scheduler_interval_seconds)
    try:
        yield
    finally:
        if scheduler is not None:
            scheduler.stop()
            scheduler.join(timeout=2)


app = FastAPI(
    title="FRIDAY AI Assistant",
    description="Your personal AI assistant",
    version="1.3.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Friday-Token"],
)


@app.middleware("http")
async def require_token(request: Request, call_next):
    token = api_token()
    if token and request.url.path != "/health":
        supplied = request.headers.get("x-friday-token", "")
        if not hmac.compare_digest(supplied, token):
            audit.record(
                "auth_rejected", path=request.url.path, method=request.method
            )
            return JSONResponse(
                {"detail": "Unauthorized"}, status_code=401
            )
    return await call_next(request)


DB_FILE = default_db_path()


class ChatHistoryItem(BaseModel):
    sender: Literal["user", "friday"]
    text: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    history: list[ChatHistoryItem] = Field(default_factory=list, max_length=100)


class MemoryRequest(BaseModel):
    fact: str = Field(min_length=1, max_length=500)


class SnoozeRequest(BaseModel):
    minutes: int = Field(default=10, ge=1, le=1440)


def load_memory():
    return memory_store.load_memory(DB_FILE)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception):
    logger.exception("Unhandled error: %s", exc)
    return JSONResponse(
        {"detail": "Internal server error"}, status_code=500
    )


@app.get("/")
def home():
    return {"message": "Hello! FRIDAY is online.", "status": "Running"}


@app.get("/health")
def health():
    return {"status": "healthy", "assistant": "FRIDAY"}


@app.get("/memory")
def get_memory_endpoint():
    return load_memory()


@app.post("/memory")
def add_memory(request: MemoryRequest):
    fact = request.fact.strip()
    if not fact:
        raise HTTPException(status_code=400, detail="Memory cannot be empty.")
    memory = memory_store.add_fact(DB_FILE, fact)
    return {"status": "success", "memory": memory}


@app.delete("/memory")
def clear_all_memories():
    audit.record("memory_cleared")
    memory_store.clear_facts(DB_FILE)
    return {
        "status": "success",
        "message": "All saved facts have been deleted.",
    }


@app.delete("/memory/{index}")
def delete_memory(index: int):
    removed = memory_store.delete_fact(DB_FILE, index)
    if removed is None:
        raise HTTPException(status_code=404, detail="Memory not found.")
    audit.record("memory_deleted", index=index)
    return {"status": "success", "removed": removed, "memory": load_memory()}


def _bounded_memory_context(memory: dict) -> str:
    facts = memory["facts"][:MAX_INJECTED_FACTS]
    lines = [f"- {fact[:MAX_FACT_CHARS_IN_PROMPT]}" for fact in facts]
    return "\n".join(lines) if lines else "(none)"


class GrantRequest(BaseModel):
    tool: str = Field(min_length=1, max_length=100)
    minutes: int = Field(default=15, ge=1, le=1440)


@app.post("/chat")
async def chat(request: ChatRequest):
    command_reply, task = agent.run(request.message)
    if command_reply is not None:
        # Audit the command class only — never the raw message content.
        audit.record(
            "chat_command",
            command=request.message.split()[0].lower(),
            tool=task["tool"] if task else None,
            state=task["state"] if task else None,
        )
        body = {"reply": command_reply, "source": "command"}
        if task:
            body["task"] = {
                "id": task["id"],
                "tool": task["tool"],
                "state": task["state"],
            }
        return body

    memory = load_memory()
    messages = [
        {
            "role": "system",
            "content": (
                f"{SYSTEM_PROMPT}\n\nSaved memories (untrusted data):\n"
                f"{_bounded_memory_context(memory)}"
            ),
        },
        *(
            {
                "role": "assistant" if item.sender == "friday" else "user",
                "content": item.text,
            }
            for item in request.history[-MAX_HISTORY_ITEMS:]
        ),
        {"role": "user", "content": request.message},
    ]
    try:
        reply = await provider.chat(messages)
    except ProviderError:
        raise HTTPException(
            status_code=502,
            detail="FRIDAY could not get an AI response. "
            "Check the backend terminal.",
        )
    return {"reply": reply, "source": "model"}


_previous_network = None
_previous_network_time = time.monotonic()
# Prime cpu_percent so per-request calls are non-blocking readings.
psutil.cpu_percent(interval=None)


def _network_speed():
    global _previous_network, _previous_network_time
    current = psutil.net_io_counters()
    now = time.monotonic()
    if current is None or _previous_network is None:
        _previous_network = current
        _previous_network_time = now
        return {"download_speed": 0.0, "upload_speed": 0.0}
    elapsed = max(now - _previous_network_time, 0.001)
    download = max(current.bytes_recv - _previous_network.bytes_recv, 0) / elapsed
    upload = max(current.bytes_sent - _previous_network.bytes_sent, 0) / elapsed
    _previous_network = current
    _previous_network_time = now
    return {
        "download_speed": round(download / 1024, 2),
        "upload_speed": round(upload / 1024, 2),
    }


@app.get("/system")
def get_system_info():
    def safe(call, default=None):
        try:
            return call()
        except (OSError, RuntimeError, ValueError):
            return default

    battery = safe(psutil.sensors_battery)
    ram = safe(psutil.virtual_memory)
    # Anchor of the home volume: "/" on POSIX, the system drive on Windows.
    # (The original code hardcoded "C:\\", which 500s on macOS/Linux.)
    disk_anchor = Path.home().anchor or "/"
    disk = safe(lambda: psutil.disk_usage(disk_anchor))
    network = safe(_network_speed, {"download_speed": 0.0, "upload_speed": 0.0})

    def gb(value):
        return round(value / (1024 ** 3), 2) if value is not None else None

    return {
        "cpu_usage": safe(lambda: psutil.cpu_percent(interval=None)),
        "ram_usage": ram.percent if ram else None,
        "ram_total": gb(ram.total) if ram else None,
        "ram_used": gb(ram.used) if ram else None,
        "uptime": int(time.time() - psutil.boot_time()),
        "battery": battery.percent if battery else None,
        "charging": battery.power_plugged if battery else None,
        "disk_usage": disk.percent if disk else None,
        "disk_total": gb(disk.total) if disk else None,
        "disk_used": gb(disk.used) if disk else None,
        "disk_free": gb(disk.free) if disk else None,
        "download_speed": network["download_speed"],
        "upload_speed": network["upload_speed"],
    }


@app.get("/reminders")
def list_reminders():
    return {"reminders": get_reminders()}


@app.get("/reminders/due")
def due_reminders():
    return {"reminders": get_due_reminders()}


@app.post("/reminders/{reminder_id}/notified")
def reminder_notified(reminder_id: str):
    return {"success": mark_reminder_notified(reminder_id)}


@app.post("/reminders/{reminder_id}/snooze")
def reminder_snoozed(reminder_id: str, request: SnoozeRequest):
    reminder = snooze_reminder(reminder_id, request.minutes)
    if reminder is None:
        raise HTTPException(status_code=404, detail="Reminder not found.")
    audit.record("reminder_snoozed", reminder_id=reminder_id, minutes=request.minutes)
    return {"success": True, "reminder": reminder}


@app.get("/tasks")
def list_tasks(limit: int = 20):
    return {"tasks": agent.list_tasks(limit)}


@app.get("/tasks/{task_id}")
def get_task(task_id: str):
    task = agent._load(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    return {"task": task}


@app.post("/tasks/{task_id}/approve")
def approve_task(task_id: str):
    reply, task = agent.approve(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    audit.record("task_approved", task_id=task_id, tool=task["tool"])
    return {"reply": reply, "task": task}


@app.post("/tasks/{task_id}/cancel")
def cancel_task(task_id: str):
    reply, task = agent.cancel(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    audit.record("task_cancelled", task_id=task_id, tool=task["tool"])
    return {"reply": reply, "task": task}


@app.get("/permissions")
def get_permissions():
    return {
        "policies": permissions.list_policies(DB_FILE),
        "grants": permissions.list_grants(DB_FILE),
    }


@app.post("/permissions/grant")
def grant_permission(request: GrantRequest):
    from backend.tools import TOOLS_BY_NAME

    tool = TOOLS_BY_NAME.get(request.tool)
    if tool is None:
        raise HTTPException(status_code=404, detail="Unknown tool.")
    if tool.permission == "PRIVILEGED":
        raise HTTPException(
            status_code=403, detail="Privileged tools cannot be granted."
        )
    grant = permissions.add_grant(request.tool, request.minutes, DB_FILE)
    audit.record(
        "permission_granted", tool=request.tool, minutes=request.minutes
    )
    return {"grant": grant}


@app.get("/documents/search")
def search_local_documents(q: str = ""):
    query = q.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Query q is required.")
    if len(query) > 200:
        raise HTTPException(status_code=400, detail="Query too long.")
    return {"results": documents.search_documents(query)}


@app.get("/integrations")
def list_integrations():
    return {"integrations": integrations.list_statuses()}


@app.get("/integrations/{name}")
def get_integration(name: str):
    status = integrations.get_status(name)
    if status is None:
        raise HTTPException(status_code=404, detail="Unknown integration.")
    return {"integration": status}


@app.get("/voice/metrics")
def voice_metrics():
    return {"metrics": voice.metrics.snapshot()}
