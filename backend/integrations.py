"""External integrations registry (Phase 9) — status only, by design.

Live OAuth connectors (GitHub/Gmail/Calendar/Drive) require the user's own
OAuth client credentials and interactive consent; they cannot be built or
verified inside this repo without them, and no code path here pretends
otherwise. This module declares each integration's requested scopes and
reports configuration state from environment variables. Actual token
exchange/storage is a later, separately-reviewed increment (secrets belong
in OS credential storage, never in SQLite plaintext or the repo).
"""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Integration:
    name: str
    scopes: tuple
    client_id_env: str
    client_secret_env: str
    description: str


INTEGRATIONS = [
    Integration(
        "github",
        ("repo:read", "user:email"),
        "FRIDAY_GITHUB_CLIENT_ID",
        "FRIDAY_GITHUB_CLIENT_SECRET",
        "Read-only repository and profile access",
    ),
    Integration(
        "gmail",
        ("https://www.googleapis.com/auth/gmail.readonly",),
        "FRIDAY_GOOGLE_CLIENT_ID",
        "FRIDAY_GOOGLE_CLIENT_SECRET",
        "Read-only mail search (sending always requires approval)",
    ),
    Integration(
        "google-calendar",
        ("https://www.googleapis.com/auth/calendar.readonly",),
        "FRIDAY_GOOGLE_CLIENT_ID",
        "FRIDAY_GOOGLE_CLIENT_SECRET",
        "Read-only calendar listing",
    ),
    Integration(
        "google-drive",
        ("https://www.googleapis.com/auth/drive.readonly",),
        "FRIDAY_GOOGLE_CLIENT_ID",
        "FRIDAY_GOOGLE_CLIENT_SECRET",
        "Read-only file listing/search",
    ),
]

_BY_NAME = {i.name: i for i in INTEGRATIONS}


def status(integration: Integration) -> dict:
    configured = bool(
        os.environ.get(integration.client_id_env, "").strip()
        and os.environ.get(integration.client_secret_env, "").strip()
    )
    return {
        "name": integration.name,
        "description": integration.description,
        "scopes": list(integration.scopes),
        "configured": configured,
        "state": "configured" if configured else "not_configured",
        "note": (
            "OAuth consent flow not yet implemented"
            if not configured
            else "credentials present; consent flow pending implementation"
        ),
    }


def list_statuses() -> list:
    return [status(i) for i in INTEGRATIONS]


def get_status(name: str):
    integration = _BY_NAME.get(name)
    return status(integration) if integration else None
