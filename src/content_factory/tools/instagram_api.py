"""Instagram Graph API — read-only insights for the Analytics agent.

Requires an IG Business/Creator account, a long-lived access token, and the
IG user id. Permissions needed: instagram_basic, instagram_manage_insights.
"""
from __future__ import annotations

import requests

from ..config import settings
from ..utils.logging import get_logger

log = get_logger(__name__)

_BASE = "https://graph.facebook.com/v21.0"


def media_insights(media_id: str) -> dict | None:
    if not settings.ig_access_token:
        log.warning("[ig] IG_ACCESS_TOKEN missing")
        return None

    metrics = "plays,reach,likes,comments,saved,shares,total_interactions"
    r = requests.get(
        f"{_BASE}/{media_id}/insights",
        params={"metric": metrics, "access_token": settings.ig_access_token},
        timeout=30,
    )
    if not r.ok:
        log.error("[ig] insights failed: %s", r.text[:500])
        return None
    out = {"media_id": media_id}
    for entry in r.json().get("data", []):
        name = entry.get("name")
        values = entry.get("values", [{}])
        out[name] = values[0].get("value")
    return out
