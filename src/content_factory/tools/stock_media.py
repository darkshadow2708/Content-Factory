"""Stock media fetcher — Pexels primary, Pixabay fallback.

Returns a local file path on disk inside the per-run `broll/` folder.
Vertical orientation is strongly preferred for Shorts/Reels.
"""
from __future__ import annotations

from pathlib import Path

import requests

from ..config import settings
from ..utils.logging import get_logger

log = get_logger(__name__)

_TIMEOUT = 30


def _download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=_TIMEOUT) as r:
        r.raise_for_status()
        with dest.open("wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 15):
                f.write(chunk)
    return dest


# ── Pexels ─────────────────────────────────────────────────────────────────
def _pexels_video(query: str, out: Path) -> Path | None:
    if not settings.pexels_api_key:
        return None
    headers = {"Authorization": settings.pexels_api_key}
    params = {"query": query, "orientation": "portrait", "per_page": 5}
    r = requests.get("https://api.pexels.com/videos/search", headers=headers, params=params, timeout=_TIMEOUT)
    r.raise_for_status()
    for v in r.json().get("videos", []):
        # pick highest-res portrait file
        files = sorted(
            (f for f in v.get("video_files", []) if f.get("height", 0) >= f.get("width", 0)),
            key=lambda f: f.get("height", 0),
            reverse=True,
        )
        if files:
            url = files[0]["link"]
            return _download(url, out)
    return None


def _pexels_photo(query: str, out: Path) -> Path | None:
    if not settings.pexels_api_key:
        return None
    headers = {"Authorization": settings.pexels_api_key}
    params = {"query": query, "orientation": "portrait", "per_page": 5}
    r = requests.get("https://api.pexels.com/v1/search", headers=headers, params=params, timeout=_TIMEOUT)
    r.raise_for_status()
    for p in r.json().get("photos", []):
        url = p.get("src", {}).get("large2x") or p.get("src", {}).get("original")
        if url:
            return _download(url, out)
    return None


# ── Pixabay (fallback) ─────────────────────────────────────────────────────
def _pixabay_video(query: str, out: Path) -> Path | None:
    if not settings.pixabay_api_key:
        return None
    params = {"key": settings.pixabay_api_key, "q": query, "per_page": 5, "video_type": "all"}
    r = requests.get("https://pixabay.com/api/videos/", params=params, timeout=_TIMEOUT)
    r.raise_for_status()
    for v in r.json().get("hits", []):
        videos = v.get("videos", {})
        for size in ("large", "medium", "small"):
            url = videos.get(size, {}).get("url")
            if url:
                return _download(url, out)
    return None


def _pixabay_photo(query: str, out: Path) -> Path | None:
    if not settings.pixabay_api_key:
        return None
    params = {"key": settings.pixabay_api_key, "q": query, "per_page": 5, "orientation": "vertical"}
    r = requests.get("https://pixabay.com/api/", params=params, timeout=_TIMEOUT)
    r.raise_for_status()
    for p in r.json().get("hits", []):
        url = p.get("largeImageURL")
        if url:
            return _download(url, out)
    return None


# ── Public API ─────────────────────────────────────────────────────────────
def fetch_video(query: str, out_dir: Path, scene_index: int) -> Path | None:
    out = out_dir / f"scene_{scene_index:02d}_video.mp4"
    if settings.dry_run:
        log.warning("[stock] dry-run → no download for '%s'", query)
        return None
    log.info("[stock] video search '%s'", query)
    return _pexels_video(query, out) or _pixabay_video(query, out)


def fetch_photo(query: str, out_dir: Path, scene_index: int) -> Path | None:
    out = out_dir / f"scene_{scene_index:02d}_photo.jpg"
    if settings.dry_run:
        log.warning("[stock] dry-run → no download for '%s'", query)
        return None
    log.info("[stock] photo search '%s'", query)
    return _pexels_photo(query, out) or _pixabay_photo(query, out)
