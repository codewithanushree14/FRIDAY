from dataclasses import dataclass
from datetime import datetime, timedelta
import subprocess
import shutil
import time
import re
import webbrowser
from urllib.parse import urlencode
from backend.reminder_engine import (
    add_reminder,
    get_reminders,
    complete_reminder,
    cancel_reminder
)
from pathlib import Path

# Platform opening lives in os_adapter (Phase 6); re-exported here because
# process_command and existing tests refer to it as command_engine.open_path.
from backend.os_adapter import open_path  # noqa: E402,F401

PENDING_FILE_TTL_SECONDS = 120
REMIND_PREFIX = "remind me to "
ALLOWED_EXTENSIONS = {
    ".pdf", ".docx", ".xlsx", ".pptx",
    ".txt", ".png", ".jpg", ".jpeg",
}


@dataclass
class PendingFile:
    path: Path
    expires_at: float


pending_file = None


def process_command(message: str):
    global pending_file
    command = message.lower().strip().rstrip("?!.")

    # Time command
    if command in (
        "what time is it",
        "tell me the time",
        "current time"
    ):
        current_time = datetime.now().strftime("%I:%M %p")

        return f"The current time is {current_time}."

    # Date command
    if command in (
        "what is today's date",
        "tell me the date",
        "current date"
    ):
        current_date = datetime.now().strftime(
            "%A, %d %B %Y"
        )

        return f"Today is {current_date}."

    # Assistant status
    if command in (
        "system status",
        "friday status"
    ):
        return "FRIDAY command engine is operational."
    # Approved Windows applications
    applications = {
        "open calculator": "calc.exe",
        "open notepad": "notepad.exe",
        "open paint": "mspaint.exe",
        "open file explorer": "explorer.exe"
    }

    if command in applications:
        try:
            subprocess.Popen(
                [applications[command]],
                shell=False
            )

            app_name = command.replace("open ", "", 1)

            return f"Opening {app_name}."

        except OSError:
            return "Unable to open the application."
    # Open Visual Studio Code
    if command in ("open vs code", "open visual studio code"):
        code_path = shutil.which("code") or shutil.which("code.exe")

        if code_path:
            try:
                subprocess.Popen([code_path], shell=False)
                return "Opening Visual Studio Code."
            except OSError:
                return "Unable to open Visual Studio Code."

        return "Visual Studio Code could not be located."

    # Open default browser
    if command in ("open browser", "open google"):
        if webbrowser.open("https://www.google.com"):
            return "Opening your browser."

        return "Unable to open your browser."
        # Google search commands
    search_prefixes = (
        "search google for ",
        "search for ",
        "google search "
    )

    for prefix in search_prefixes:
        if command.startswith(prefix):
            query = message.strip()[len(prefix):].strip()

            if not query:
                return "What would you like to search for?"

            url = "https://www.google.com/search?" + urlencode(
                {"q": query}
            )

            if webbrowser.open(url):
                return f"Searching Google for {query}."

            return "Unable to open the browser."
    # Approved websites (fixed allow-list; the original code accidentally
    # defined this dict inside the search loop above and relied on the
    # loop variable leaking into module scope after the loop).
    websites = {
        "open youtube": "https://www.youtube.com",
        "open gmail": "https://mail.google.com",
        "open github": "https://github.com",
        "open linkedin": "https://www.linkedin.com",
        "open chatgpt": "https://chatgpt.com",
        "open kaggle": "https://www.kaggle.com",
        "open wikipedia": "https://www.wikipedia.org",
        "open google drive": "https://drive.google.com",
        "open whatsapp": "https://web.whatsapp.com",
        "open instagram": "https://www.instagram.com",
        "open spotify": "https://open.spotify.com",
        "open pinterest": "https://www.pinterest.com",
        "open netflix": "https://www.netflix.com",
    }

    if command in websites:
        if webbrowser.open(websites[command]):
            site_name = command.replace("open ", "", 1)
            return f"Opening {site_name}."

        return "Unable to open the website."
        # Approved folders
    home = Path.home()

    folders = {
        "open desktop": home / "OneDrive" / "Desktop",
        "open documents": home / "Documents",
        "open downloads": home / "Downloads",
        "open pictures": home / "Pictures",
        "open music": home / "Music",
        "open videos": home / "Videos",
        "open friday folder": Path(__file__).resolve().parent.parent
    }

    if command in folders:
        folder = folders[command]

        if folder.is_dir():
            if open_path(folder):
                return f"Opening {folder.name} folder."
            return "Unable to open the folder."

        return "The folder could not be located."
        # Search for files in approved folders
    search_prefixes = ("find file ", "search file ")

    for prefix in search_prefixes:
        if command.startswith(prefix):
            filename = command[len(prefix):].strip()

            if not filename:
                return "Please provide a file name."

            search_folders = [
                home / "OneDrive" / "Desktop",
                home / "Documents",
                home / "Downloads"
            ]

            results = []

            for folder in search_folders:
                if not folder.is_dir():
                    continue

                try:
                    for file in folder.iterdir():
                        if file.is_symlink():
                            continue

                        if file.is_file() and filename in file.name.lower():
                            results.append(str(file))

                        if len(results) >= 10:
                            break

                except OSError:
                    continue

                if len(results) >= 10:
                    break

            if results:
                return "Files found:\n" + "\n".join(results)

            return f"No files found matching '{filename}'."
       # File opening with confirmation
    if command.startswith("open file "):
        pending_file = None
        filename = command[len("open file "):].strip()

        search_folders = [
            home / "OneDrive" / "Desktop",
            home / "Documents",
            home / "Downloads"
        ]

        for folder in search_folders:
            if not folder.is_dir():
                continue

            try:
                entries = list(folder.iterdir())
            except OSError:
                continue

            for file in entries:
                if (
                    file.is_file()
                    and not file.is_symlink()
                    and file.name.lower() == filename
                    and file.suffix.lower() in ALLOWED_EXTENSIONS
                    and file.resolve().parent == folder.resolve()
                ):
                    pending_file = PendingFile(
                        path=file,
                        expires_at=time.monotonic() + PENDING_FILE_TTL_SECONDS,
                    )
                    return (
                        f"Open {file.name}? "
                        "Say confirm file or cancel file."
                    )

        return "No matching approved file found."

    if command == "confirm file":
        if pending_file is None:
            return "No file is waiting for confirmation."

        pending = pending_file
        pending_file = None

        if time.monotonic() > pending.expires_at:
            return "The file confirmation has expired. Please ask again."

        file = pending.path
        # Revalidate at confirmation time (TOCTOU): the path may have been
        # replaced by a symlink or moved outside the approved folders.
        allowed_parents = {
            folder.resolve()
            for folder in (
                home / "OneDrive" / "Desktop",
                home / "Documents",
                home / "Downloads",
            )
            if folder.is_dir()
        }
        if (
            file.is_file()
            and not file.is_symlink()
            and file.suffix.lower() in ALLOWED_EXTENSIONS
            and file.resolve().parent in allowed_parents
            and open_path(file)
        ):
            return f"Opening {file.name}."

        return "The file is no longer available or could not be opened."

    if command == "cancel file":
        pending_file = None
        return "File opening cancelled."
        # Create a reminder
    # Create a reminder
    if command.startswith(REMIND_PREFIX):
        reminder_text = message.strip()[len(REMIND_PREFIX):].strip()
        now = datetime.now()

        # Relative time: in 10 minutes or in 2 hours
        relative = re.fullmatch(
            r"(.+?)\s+in\s+(\d+)\s+(minutes?|hours?)",
            reminder_text,
            re.IGNORECASE
        )

        if relative:
            task, amount, unit = relative.groups()
            amount = int(amount)

            if not 1 <= amount <= 10000:
                return "Please enter a valid reminder duration."

            if unit.lower().startswith("minute"):
                target = now + timedelta(minutes=amount)
            else:
                target = now + timedelta(hours=amount)

        else:
            # Specific time and date
            parts = re.split(
                r"\s+at\s+",
                reminder_text,
                flags=re.IGNORECASE
            )

            if len(parts) < 2:
                return "Please specify a reminder time."

            task = " at ".join(parts[:-1])
            time_text = parts[-1].lower().strip()
            target_date = now.date()

            if time_text.endswith(" tomorrow"):
                target_date += timedelta(days=1)
                time_text = time_text[:-9].strip()

            elif time_text.endswith(" today"):
                time_text = time_text[:-6].strip()

            parsed_time = None

            for fmt in ("%H:%M", "%I:%M %p", "%I %p"):
                try:
                    parsed_time = datetime.strptime(
                        time_text, fmt
                    ).time()
                    break
                except ValueError:
                    continue

            if parsed_time is None:
                return "Please enter a valid reminder time."

            target = datetime.combine(
                target_date, parsed_time
            )

            if target <= now:
                return "Please choose a future reminder time."

        add_reminder(
            task.strip(),
            target.strftime("%H:%M"),
            target.date().isoformat()
        )

        return (
            f"Reminder saved: {task.strip()} on "
            f"{target.strftime('%d %B %Y')} at "
            f"{target.strftime('%I:%M %p')}."
        )

      # Display reminders
    if command in ("show reminders", "list reminders", "my reminders"):
        reminders = get_reminders()

        if not reminders:
            return "You have no pending reminders."

        return "Your reminders:\n" + "\n".join(
            f"{i + 1}. {r['task']} | "
            f"{r.get('date', 'Date not set')} | "
            f"{r['time']}"
            for i, r in enumerate(reminders)
        )

    # Complete or cancel a reminder
    match = re.fullmatch(
        r"(complete|cancel) reminder (\d+)",
        command
    )

    if match:
        action, number = match.groups()
        number = int(number)

        if action == "complete":
            reminder = complete_reminder(number)
        else:
            reminder = cancel_reminder(number)

        if reminder is None:
            return "Invalid reminder number."

        return f"Reminder {action}d: {reminder['task']}."
    # Not a recognised command
    return None