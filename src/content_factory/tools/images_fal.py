"""fal.ai Flux Pro image provider — premium escape hatch for hero scenes.

Uses fal.ai's REST API directly (no SDK dependency) so we don't bloat installs.
Auth: FAL_KEY env var (https://fal.ai/dashboard/keys).

Default model: fal-ai/flux-pro/v1.1-ultra — best-in-class composition + cinematic
output as of 2026 Q2. ~$0.04 / image at 9:16. Fallback chain handled by caller.
"""
from __future__ import annotations

import time
from pathlib import Path

import requests

from ..config import settings
from ..utils.logging import get_logger

log = get_logger(__name__)

_API_BASE = "https://queue.fal.run"


def generate(prompt: str, out_path: Path, w: int, h: int) -> Path:
    if not settings.fal_api_key:
        raise RuntimeError("FAL_KEY missing — cannot use fal_flux provider")

    model = settings.fal_image_model
    url = f"{_API_BASE}/{model}"
    headers = {
        "Authorization": f"Key {settings.fal_api_key}",
        "Content-Type": "application/json",
    }

    # flux-pro/v1.1-ultra accepts aspect_ratio rather than raw w/h.
    aspect = "9:16" if h > w else ("16:9" if w > h else "1:1")
    payload = {
        "prompt": prompt[:2000],
        "aspect_ratio": aspect,
        "num_images": 1,
        "enable_safety_checker": True,
        "output_format": "jpeg",
        "raw": False,
    }

    log.info("[image:fal] %s | %s", model, prompt[:80])
    sub = requests.post(url, headers=headers, json=payload, timeout=60)
    sub.raise_for_status()
    job = sub.json()
    status_url = job.get("status_url") or job.get("response_url")
    response_url = job.get("response_url")

    if not status_url:
        raise RuntimeError(f"fal: no status_url in response: {job}")

    deadline = time.time() + 180
    while time.time() < deadline:
        s = requests.get(status_url, headers=headers, timeout=30)
        s.raise_for_status()
        status = s.json().get("status")
        if status == "COMPLETED":
            break
        if status in ("FAILED", "ERROR"):
            raise RuntimeError(f"fal job failed: {s.json()}")
        time.sleep(1.5)
    else:
        raise TimeoutError("fal image generation timed out after 180s")

    final = requests.get(response_url, headers=headers, timeout=30)
    final.raise_for_status()
    data = final.json()
    images = data.get("images") or []
    if not images:
        raise RuntimeError(f"fal returned no images: {data}")
    img_url = images[0]["url"]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(requests.get(img_url, timeout=60).content)
    return out_path
