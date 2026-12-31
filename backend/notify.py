"""Native desktop notifications via each OS's built-in mechanism.

No shell interpolation anywhere: commands are argv lists. macOS uses
`osascript`, Linux `notify-send` (when present), Windows a PowerShell
toast. Failures are logged and reported as False — never raised — so a
missing notifier can never break the scheduler. The Windows command
construction is unit-tested for shape/escaping but was not executed on
Windows hardware in this environment.
"""

import logging
import shutil
import subprocess
import sys
from xml.sax.saxutils import escape as xml_escape

logger = logging.getLogger(__name__)


def _applescript_quote(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def build_command(platform: str, title: str, body: str):
    """Return an argv list for the platform, or None if unsupported."""
    if platform == "darwin":
        script = (
            f"display notification {_applescript_quote(body)} "
            f"with title {_applescript_quote(title)}"
        )
        return ["osascript", "-e", script]
    if platform == "linux":
        if shutil.which("notify-send") is None:
            return None
        return ["notify-send", title, body]
    if platform == "win32":
        safe_title = xml_escape(title)
        safe_body = xml_escape(body)
        ps_script = (
            "[Windows.UI.Notifications.ToastNotificationManager, "
            "Windows.UI.Notifications, ContentType=WindowsRuntime] | Out-Null; "
            "$xml = [Windows.UI.Notifications.ToastNotificationManager]::"
            "GetTemplateContent("
            "[Windows.UI.Notifications.ToastTemplateType]::ToastText02); "
            "$xml.GetElementsByTagName('text')[0].AppendChild("
            "$xml.CreateTextNode('" + safe_title.replace("'", "''") + "')) | Out-Null; "
            "$xml.GetElementsByTagName('text')[1].AppendChild("
            "$xml.CreateTextNode('" + safe_body.replace("'", "''") + "')) | Out-Null; "
            "$toast = [Windows.UI.Notifications.ToastNotification]::new($xml); "
            "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("
            "'FRIDAY').Show($toast)"
        )
        return ["powershell.exe", "-NoProfile", "-Command", ps_script]
    return None


def notify(title: str, body: str, platform: str = None) -> bool:
    command = build_command(platform or sys.platform, title, body)
    if command is None:
        logger.info("No native notifier available for %s", platform or sys.platform)
        return False
    try:
        result = subprocess.run(
            command, shell=False, timeout=10, capture_output=True, check=False
        )
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired) as exc:
        logger.warning("Notification failed: %s", exc)
        return False
