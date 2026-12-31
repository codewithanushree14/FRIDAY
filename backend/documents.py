"""Local document search (Phase 9, local-first slice).

Searches approved home folders for plain-text documents containing a
query and returns path + line citations. Safety bounds: top-level files
only (no recursion into arbitrary trees), symlinks skipped, text
extensions only, per-file size cap, capped result count/snippet length.
No content leaves the machine; the endpoint is token-gated like the rest
of the API when FRIDAY_API_TOKEN is set.
"""

from pathlib import Path

from backend.os_adapter import allowed_home_folders

TEXT_EXTENSIONS = {
    ".txt", ".md", ".py", ".json", ".csv", ".log",
    ".js", ".jsx", ".html", ".css", ".ts", ".tsx",
}
MAX_FILE_BYTES = 256 * 1024
MAX_RESULTS = 10
MAX_SNIPPET_CHARS = 200
_SEARCH_KEYS = ("documents", "downloads", "desktop")


def search_documents(query: str, home: Path = None, max_results: int = MAX_RESULTS) -> list:
    needle = query.strip().lower()
    if not needle:
        return []
    folders = allowed_home_folders(home)
    results = []
    for key in _SEARCH_KEYS:
        folder = folders[key]
        if not folder.is_dir():
            continue
        try:
            entries = list(folder.iterdir())
        except OSError:
            continue
        for entry in entries:
            if len(results) >= max_results:
                return results
            if (
                entry.is_symlink()
                or not entry.is_file()
                or entry.suffix.lower() not in TEXT_EXTENSIONS
            ):
                continue
            try:
                if entry.stat().st_size > MAX_FILE_BYTES:
                    continue
                text = entry.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for line_no, line in enumerate(text.splitlines(), start=1):
                if needle in line.lower():
                    results.append(
                        {
                            "path": str(entry),
                            "line": line_no,
                            "snippet": line.strip()[:MAX_SNIPPET_CHARS],
                        }
                    )
                    break
    return results
