"""YouTube Data API v3 — read-only metric pulls for the Analytics agent."""
from __future__ import annotations

from ..config import settings
from ..utils.logging import get_logger

log = get_logger(__name__)


def video_stats(video_id: str) -> dict | None:
    if not settings.youtube_api_key:
        log.warning("[yt] YOUTUBE_API_KEY missing")
        return None

    from googleapiclient.discovery import build  # lazy

    yt = build("youtube", "v3", developerKey=settings.youtube_api_key)
    resp = (
        yt.videos()
        .list(part="snippet,statistics,contentDetails", id=video_id)
        .execute()
    )
    items = resp.get("items", [])
    if not items:
        return None
    it = items[0]
    return {
        "video_id": video_id,
        "title": it["snippet"]["title"],
        "published_at": it["snippet"]["publishedAt"],
        "duration": it["contentDetails"]["duration"],
        "views": int(it["statistics"].get("viewCount", 0)),
        "likes": int(it["statistics"].get("likeCount", 0)),
        "comments": int(it["statistics"].get("commentCount", 0)),
    }
