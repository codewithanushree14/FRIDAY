"""Tool registry: the contract between conversational intent and action.

Every deterministic handler in `command_engine` is registered here with a
permission class (Phase 2 matrix) and its matching rule. The agent
(`agent.py`) classifies messages through this registry; execution still
goes through the existing, tested `process_command` handlers, so there is
exactly one implementation of each action.

Permission classes:
    READ        harmless query; auto-approved
    WRITE       changes user state; conversational confirm or a time-boxed
                grant (see permissions.py)
    DESTRUCTIVE needs explicit approval every time (no chat tool is
                classified DESTRUCTIVE today: memory deletion is API-only
                and token+UI-confirmed)
    EXTERNAL    leaves the machine (browser); the typed command itself is
                the user's explicit intent
    PRIVILEGED  denied by default; no tool is registered at this level
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    permission: str
    requires_approval: bool = False


TOOLS = [
    Tool("get_time", "Current local time", "READ"),
    Tool("get_date", "Current local date", "READ"),
    Tool("system_status", "Command-engine status", "READ"),
    Tool("open_application", "Launch an allow-listed desktop app", "READ"),
    Tool("open_website", "Open an allow-listed website", "EXTERNAL"),
    Tool("web_search", "Google search for a query", "EXTERNAL"),
    Tool("open_folder", "Open an allow-listed home folder", "READ"),
    Tool("find_file", "Search home folders for a file name", "READ"),
    Tool(
        "open_file",
        "Open a matched local file (asks for confirmation)",
        "WRITE",
        requires_approval=True,
    ),
    Tool("set_reminder", "Create a reminder", "WRITE"),
    Tool("list_reminders", "List pending reminders", "READ"),
    Tool("complete_reminder", "Complete a pending reminder", "WRITE"),
    Tool("cancel_reminder", "Cancel a pending reminder", "WRITE"),
]

TOOLS_BY_NAME = {tool.name: tool for tool in TOOLS}

_TIME_COMMANDS = {"what time is it", "tell me the time", "current time"}
_DATE_COMMANDS = {"what is today's date", "tell me the date", "current date"}
_APP_COMMANDS = {
    "open calculator", "open notepad", "open paint", "open file explorer",
    "open vs code", "open visual studio code", "open browser", "open google",
}
_WEBSITE_COMMANDS = {
    "open youtube", "open gmail", "open github", "open linkedin",
    "open chatgpt", "open kaggle", "open wikipedia", "open google drive",
    "open whatsapp", "open instagram", "open spotify", "open pinterest",
    "open netflix",
}
_FOLDER_COMMANDS = {
    "open desktop", "open documents", "open downloads", "open pictures",
    "open music", "open videos", "open friday folder",
}
_SEARCH_PREFIXES = ("search google for ", "search for ", "google search ")
_FIND_PREFIXES = ("find file ", "search file ")


def normalize(command: str) -> str:
    return command.lower().strip().rstrip("?!")


def classify(message: str):
    """Return the Tool for a message, or None (i.e. conversational/LLM)."""
    command = normalize(message)
    if command in _TIME_COMMANDS:
        return TOOLS_BY_NAME["get_time"]
    if command in _DATE_COMMANDS:
        return TOOLS_BY_NAME["get_date"]
    if command in ("system status", "friday status"):
        return TOOLS_BY_NAME["system_status"]
    if command in _APP_COMMANDS:
        return TOOLS_BY_NAME["open_application"]
    if command in _WEBSITE_COMMANDS:
        return TOOLS_BY_NAME["open_website"]
    if command.startswith(_SEARCH_PREFIXES):
        return TOOLS_BY_NAME["web_search"]
    if command in _FOLDER_COMMANDS:
        return TOOLS_BY_NAME["open_folder"]
    if command.startswith(_FIND_PREFIXES):
        return TOOLS_BY_NAME["find_file"]
    if command.startswith("open file "):
        return TOOLS_BY_NAME["open_file"]
    # The file-open conversational confirmation belongs to open_file.
    if command in ("confirm file", "cancel file"):
        return TOOLS_BY_NAME["open_file"]
    if command.startswith("remind me to "):
        return TOOLS_BY_NAME["set_reminder"]
    if command in ("show reminders", "list reminders", "my reminders"):
        return TOOLS_BY_NAME["list_reminders"]
    if command.startswith(("complete reminder ", "cancel reminder ")):
        action = command.split()[0]
        return TOOLS_BY_NAME[f"{action}_reminder"]
    return None
