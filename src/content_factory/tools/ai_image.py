"""Image generation dispatcher.

Providers:
  - "dalle"        → OpenAI DALL·E 3 (paid, ~$0.08/image @ 1024×1792 HD)
  - "pollinations" → pollinations.ai free public API, no key required
  - "none"         → placeholder PNG (forces stock-only video composition)

All providers write a 9:16 portrait PNG to the requested path.
"""
from __future__ import annotations

from pathlib import Path

import requests

from ..config import settings
from ..utils.logging import get_logger

log = get_logger(__name__)


def _placeholder(path: Path, w: int = 1024, h: int = 1792, color=(20, 20, 30)) -> Path:
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (w, h), color)
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 48)
    except Exception:
        font = ImageFont.load_default()
    draw.text((40, h // 2 - 24), "[placeholder image]", fill="white", font=font)
    img.save(path, "PNG")
    return path


def _dalle(prompt: str, out_path: Path, size: str) -> Path:
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY missing — switch IMAGE_PROVIDER to pollinations or none")
    log.info("[image:dalle] %s", prompt[:80])
    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key)
    resp = client.images.generate(
        model=settings.openai_image_model,
        prompt=prompt,
        size=size,
        n=1,
        quality="hd",
    )
    url = resp.data[0].url
    out_path.write_bytes(requests.get(url, timeout=60).content)
    return out_path


def _pollinations(prompt: str, out_path: Path, w: int, h: int) -> Path:
    """Free public API — https://image.pollinations.ai/prompt/<prompt>?width=&height=

    No key required. We use the higher-quality `flux-realism` (or user-chosen)
    model and append cinematic style hints to the prompt for better output —
    Pollinations' default is otherwise quite stylized.
    """
    log.info("[image:pollinations] %s", prompt[:80])
    import urllib.parse

    # Boost: append style hints unless the prompt already specifies a style
    style_boost = (
        ", cinematic, photorealistic, ultra detailed, dramatic lighting, "
        "high contrast, 8k, sharp focus, depth of field"
    )
    if not any(k in prompt.lower() for k in ("cinematic", "photorealistic", "8k", "anime", "cartoon", "illustration")):
        prompt = prompt + style_boost

    safe_prompt = urllib.parse.quote(prompt[:1500])
    model = settings.pollinations_model or "flux"
    # Use a deterministic seed per prompt for stability across re-runs
    seed = abs(hash(prompt)) % 1_000_000
    url = (
        f"https://image.pollinations.ai/prompt/{safe_prompt}"
        f"?width={w}&height={h}&nologo=true&enhance=true&model={model}&seed={seed}"
    )
    r = requests.get(url, timeout=180)
    r.raise_for_status()
    out_path.write_bytes(r.content)
    return out_path


def generate(prompt: str, out_path: Path, *, size: str = "1024x1792", hero: bool = False) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if settings.dry_run:
        log.warning("[image] dry-run → placeholder for: %s", prompt[:60])
        return _placeholder(out_path)

    provider = settings.hero_image_provider() if hero else settings.image_provider()
    if hero and provider != settings.image_provider():
        log.info("[image] hero scene → routing to %s", provider)
    w, h = (int(x) for x in size.split("x"))

    try:
        if provider == "dalle":
            return _dalle(prompt, out_path, size)
        if provider == "pollinations":
            return _pollinations(prompt, out_path, w, h)
        if provider == "fal_flux":
            from . import images_fal
            return images_fal.generate(prompt, out_path, w, h)
        if provider == "none":
            return _placeholder(out_path, w, h)
    except Exception as e:
        log.warning("[image] %s failed (%s) — falling back", provider, e)
        # Hero failure → try the regular provider; regular failure → placeholder
        if hero and provider != settings.image_provider():
            try:
                return generate(prompt, out_path, size=size, hero=False)
            except Exception:
                pass
        try:
            if provider != "pollinations":
                return _pollinations(prompt, out_path, w, h)
        except Exception as e2:
            log.warning("[image] pollinations fallback also failed: %s", e2)
        return _placeholder(out_path, w, h)

    raise ValueError(f"Unknown image provider: {provider}")
