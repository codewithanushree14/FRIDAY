import ctypes
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# The tray uses the Windows mutex API and PowerShell launchers; on other
# platforms pystray backends differ, so fail loudly instead of crashing
# at import time with AttributeError (ctypes.WinDLL).
if sys.platform != "win32":
    print("friday_tray.py is Windows-only (Win32 mutex + PowerShell launcher).")
    print("On macOS/Linux, start the backend/frontend with the commands in README.md.")
    sys.exit(1)

import pystray
from PIL import Image

# Prevent duplicate FRIDAY tray instances
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

kernel32.CreateMutexW.restype = ctypes.c_void_p
kernel32.CreateMutexW.argtypes = [
    ctypes.c_void_p,
    ctypes.c_int,
    ctypes.c_wchar_p
]

mutex = kernel32.CreateMutexW(
    None, False, "Local\\FRIDAY_Tray_SingleInstance"
)

error = ctypes.get_last_error()

if not mutex:
    sys.exit(1)

if error == 183:
    sys.exit(0)

listener = None

image = Image.open(
    ROOT / "frontend" / "public" / "FRIDAY.ico"
)


def is_listening():
    return listener is not None and listener.poll() is None


def open_friday(icon, item):
    subprocess.Popen(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "RemoteSigned",
            "-WindowStyle",
            "Minimized",
            "-File",
            str(ROOT / "Start_FRIDAY.ps1")
        ],
        cwd=str(ROOT)
    )


def start_listening(icon, item):
    global listener

    if not is_listening():
        listener = subprocess.Popen(
            [
                sys.executable,
                str(ROOT / "wake_word.py")
            ],
            cwd=str(ROOT),
            creationflags=subprocess.CREATE_NO_WINDOW
        )

    icon.title = "FRIDAY - Listener started"
    icon.update_menu()


def stop_listening(icon, item):
    global listener

    if is_listening():
        listener.terminate()
        listener.wait()

    listener = None
    icon.title = "FRIDAY - Microphone OFF"
    icon.update_menu()

def shutdown_friday(icon, item):
    stop_listening(icon, item)

    subprocess.Popen(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "RemoteSigned",
            "-WindowStyle",
            "Minimized",
            "-File",
            str(ROOT / "Stop_FRIDAY.ps1")
        ],
        cwd=str(ROOT)
    )
def exit_friday(icon, item):
    stop_listening(icon, item)
    icon.stop()


menu = pystray.Menu(
    pystray.MenuItem(
        "Open FRIDAY",
        open_friday,
        default=True
    ),
    pystray.MenuItem(
        "Enable microphone",
        start_listening,
        enabled=lambda item: not is_listening()
    ),
    pystray.MenuItem(
        "Disable microphone",
        stop_listening,
        enabled=lambda item: is_listening()
    ),
    pystray.Menu.SEPARATOR,
    pystray.MenuItem(
    "Shut down FRIDAY",
    shutdown_friday
),
    pystray.MenuItem(
        "Exit listener",
        exit_friday
    )
)

icon = pystray.Icon(
    "FRIDAY",
    image,
    "FRIDAY - Microphone OFF",
    menu
)

icon.run()