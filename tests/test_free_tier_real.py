"""End-to-end test using ONLY free, keyless services.

LLMs are mocked (no Gemini key needed in CI), but:
  - edge-tts  → real network call
  - pollinations.ai → real network call
  - ffmpeg    → real composition

Skip if offline.
"""
from __future__ import annotations

import json
import socket
from pathlib import Path
from types import SimpleNamespace

import pytest


def _online() -> bool:
    try:
        socket.create_connection(("8.8.8.8", 53), timeout=2).close()
        return True
    except OSError:
        return False


pytestmark = pytest.mark.skipif(not _online(), reason="offline")


def _resp(content: str):
    return SimpleNamespace(content=content)


class FakeLLM:
    def __init__(self, queue): self.queue = list(queue)
    def invoke(self, _msgs):    return _resp(self.queue.pop(0))


def _trends():
    return json.dumps({
        "trends": [{
            "title": "Why Pollinations beats DALL·E for free",
            "hook": "Free AI images are now this good.",
            "why_now": "Pollinations runs Flux for $0.",
            "search_volume_proxy": 70,
            "sources": ["https://example.com"],
        }],
        "best_index": 0,
    })


def _script():
    return json.dumps({
        "hook": "Free AI images are now this good.",
        "scenes": [
            {"index": 0, "narration": "Pollinations runs Flux for free.",
             "visual_prompt": "neon vector flower with glowing petals on black",
             "b_roll_query": "neon flower", "visual_kind": "ai_image",
             "target_duration_s": 4.0},
            {"index": 1, "narration": "No API key. Just a URL.",
             "visual_prompt": "abstract URL concept, vibrant cyan",
             "b_roll_query": "url internet", "visual_kind": "ai_image",
             "target_duration_s": 3.5},
        ],
        "cta": "Follow for more zero-cost AI tips.",
        "estimated_duration_s": 12.0,
    })


def _no_claims():
    return json.dumps({"claims": []})


def _seo():
    return json.dumps({
        "yt_title": "Free AI images that beat DALL·E #Shorts",
        "yt_description": "Pollinations.ai runs Flux for $0. Here's how. #ai #shorts",
        "yt_tags": ["ai", "free ai", "pollinations"],
        "ig_caption": "Free AI images that beat DALL·E 🌻\n\nFollow for more.",
        "hashtags": [f"t{i}" for i in range(25)],
    })


def _thumb():
    return json.dumps({
        "prompt": "Glowing neon flower on jet-black, dramatic, 'FREE AI' bold text",
        "on_image_text": "FREE AI",
    })


def test_free_tier_real_run(monkeypatch, tmp_path: Path):
    # Force free tier; provide no LLM keys but do allow real network for tts/images
    monkeypatch.setenv("TIER", "free")
    monkeypatch.setenv("DRY_RUN", "false")
    monkeypatch.setenv("GEMINI_API_KEY", "stub")  # llm.py won't be called anyway (we mock)
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.delenv("PIXABAY_API_KEY", raising=False)

    # Reload settings so envs take effect
    from importlib import reload

    from content_factory import config as cfg_mod
    reload(cfg_mod)

    from content_factory import llm as llm_mod
    from content_factory.agents import (
        fact_checker,
        script_writer,
        seo_hashtag,
        thumbnail_designer,
        trend_hunter,
    )

    queue = [FakeLLM([_trends()]), FakeLLM([_script()]), FakeLLM([_no_claims()]),
             FakeLLM([_seo()]), FakeLLM([_thumb()])]

    def fake_get_llm(role, temperature=0.7):
        return queue.pop(0)

    for mod in (llm_mod, trend_hunter, script_writer, fact_checker, seo_hashtag, thumbnail_designer):
        monkeypatch.setattr(mod, "get_llm", fake_get_llm, raising=False)

    out = tmp_path / "free_run"
    (out / "images").mkdir(parents=True)
    (out / "broll").mkdir(parents=True)

    from content_factory.graph import build_graph

    state = build_graph().invoke({"niche": "free AI", "run_id": "free_run", "output_dir": out, "errors": []})

    final = out / "final.mp4"
    assert final.exists() and final.stat().st_size > 1000, "final.mp4 not produced"
    assert (out / "voiceover.mp3").exists() or (out / "voiceover.wav").exists()
    assert (out / "thumbnail.png").exists()
    assert state["seo"].yt_title
    print(f"\n✅ Free-tier real run produced {final} ({final.stat().st_size // 1024} KB)")
