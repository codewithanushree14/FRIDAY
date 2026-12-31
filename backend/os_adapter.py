"""OS adapter layer (Phase 6): the only place platform specifics live.

Capabilities are deliberately narrow and allow-listed:
- open a path with the OS handler (never via a shell);
- enumerate the approved home folders;
- check a path is contained in approved roots after canonicalisation,
  with symlinks refused.

Clipboard, screenshots, shell execution and arbitrary app launching are
PRIVILEGED capabilities and are intentionally NOT implemented here.
"""

import subprocess
import sys
from pathlib import Path


def open_path(path) -> bool:
    """Open a folder/file with the OS handler. Returns success."""
    try:
        if sys.platform.startswith("win"):
            import os

            os.startfile(str(path))  # noqa: S606 - fixed local path, no shell
            return True
        opener = "open" if sys.platform == "darwin" else "xdg-open"
        subprocess.Popen([opener, str(path)], shell=False)
        return True
    except (OSError, AttributeError):
        return False


def allowed_home_folders(home: Path = None) -> dict:
    home = home or Path.home()
    return {
        "desktop": home / "OneDrive" / "Desktop",
        "documents": home / "Documents",
        "downloads": home / "Downloads",
        "pictures": home / "Pictures",
        "music": home / "Music",
        "videos": home / "Videos",
    }


def is_within_allowed_roots(path, roots) -> bool:
    """True iff `path` exists, is not a symlink, and resolves inside a root."""
    candidate = Path(path)
    if candidate.is_symlink() or not candidate.exists():
        return False
    resolved = candidate.resolve()
    return any(
        resolved == root.resolve() or resolved.is_relative_to(root.resolve())
        for root in roots
        if root.is_dir()
    )
