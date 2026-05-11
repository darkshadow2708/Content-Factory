"""Smoke test — runs the full graph in dry-run mode with mocked LLM calls.

We monkeypatch:
  - llm.get_llm        → returns a fake LLM that emits canned JSON per agent
  - tts                → handled by DRY_RUN inside the tool
  - stock_media        → handled by DRY_RUN
  - ai_image           → handled by DRY_RUN
  - tavily             → handled by DRY_RUN
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from types import SimpleNamespace

os.environ["DRY_RUN"] = "true"
os.environ.setdefault("ANTHROPIC_API_KEY", "stub")
os.environ.setdefault("OPENAI_API_KEY", "stub")
os.environ.setdefault("TAVILY_API_KEY", "stub")
os.environ.setdefault("ELEVENLABS_API_KEY", "")
os.environ.setdefault("PEXELS_API_KEY", "")


def _fake_resp(content: str):
    return SimpleNamespace(content=content)


class FakeLLM:
    def __init__(self, queue: list[str]):
        self.queue = queue

    def invoke(self, _messages):
        return _fake_resp(self.queue.pop(0))


def _trends_json():
    return json.dumps({
        "trends": [
            {
                "title": "Why everyone is talking about AI agents",
                "hook": "AI agents just changed everything.",
                "why_now": "Recent launches dominate timelines.",
                "search_volume_proxy": 88,
                "sources": ["https://example.com/1"],
            }
        ],
        "best_index": 0,
    })


def _script_json():
    return json.dumps({
        "hook": "AI agents just changed everything.",
        "scenes": [
            {"index": 0, "narration": "First, they read your screen.",
             "visual_prompt": "futuristic robot eye reading a screen, neon",
             "b_roll_query": "robot screen", "visual_kind": "ai_image",
             "target_duration_s": 4.0, "on_screen_text": "READ"},
            {"index": 1, "narration": "Then they take actions for you.",
             "visual_prompt": "hands typing on glowing keyboard",
             "b_roll_query": "typing keyboard", "visual_kind": "stock_video",
             "target_duration_s": 4.0, "on_screen_text": "ACT"},
            {"index": 2, "narration": "Finally, they learn from results.",
             "visual_prompt": "neural network nodes lighting up",
             "b_roll_query": "neural network", "visual_kind": "ai_image",
             "target_duration_s": 4.0, "on_screen_text": "LEARN"},
            {"index": 3, "narration": "And they get smarter every day.",
             "visual_prompt": "graph going up vibrant colors",
             "b_roll_query": "growth chart", "visual_kind": "stock_photo",
             "target_duration_s": 4.0, "on_screen_text": "GROW"},
        ],
        "cta": "Follow for more AI breakdowns.",
        "estimated_duration_s": 30.0,
    })


def _claims_json():
    return json.dumps({"claims": []})


def _seo_json():
    return json.dumps({
        "yt_title": "AI agents just changed everything #Shorts",
        "yt_description": "AI agents are taking over. Here's why...",
        "yt_tags": ["ai", "ai agents", "tech", "shorts"],
        "ig_caption": "AI agents just changed everything 🤖\n\nFollow for more.",
        "hashtags": [f"tag{i}" for i in range(25)],
    })


def _thumb_json():
    return json.dumps({
        "prompt": "Bold neon robot face, dramatic lighting, 'AI AGENTS' in huge impact text",
        "on_image_text": "AI AGENTS",
    })


def _bible_json():
    """Visual Director's style bible + per-scene cinematic prompts."""
    return json.dumps({
        "visual_identity": {
            "palette": ["cold cyan", "deep teal", "ink black"],
            "lighting": "low-key volumetric",
            "weather": "rain on glass",
            "camera_style": "anamorphic slow dolly",
            "lens": "35mm anamorphic",
            "film_stock": "Kodak Portra grain",
            "motifs": ["empty chairs", "flickering screens"],
            "mood": "haunting",
            "references": ["Blade Runner 2049"],
        },
        "scenes": [
            {"index": i, "cinematic_prompt": f"Cinematic shot {i}: empty server hall, rain outside glass, anamorphic 35mm"}
            for i in range(4)
        ],
    })


def _emo_judge_json():
    return json.dumps({
        "scores": {"curiosity": 4, "tension": 4, "cinematic": 4, "not_literal": 4, "emotional_weight": 4},
        "notes": [],
    })


def _hooks_text():
    return "Stop everything you think you know.\nYou're wrong about AI agents.\n90% of jobs change in 18 months."


def test_graph_dry_run(monkeypatch, tmp_path: Path):
    # Reload settings so DRY_RUN=true takes effect
    from importlib import reload

    from content_factory import config as cfg_mod
    reload(cfg_mod)

    from content_factory import llm as llm_mod
    from content_factory.agents import (
        fact_checker,
        hook_tester,
        pattern_critic,
        script_writer,
        seo_hashtag,
        thumbnail_designer,
        trend_hunter,
    )

    # Patch get_llm everywhere it's used
    fakes = {
        "trend": FakeLLM([_trends_json()]),
        "script": FakeLLM([_script_json()]),
        # Critic structural rewrite (may not be consumed if score >= 7)
        "critic_rewrite": FakeLLM([_script_json()]),
        # Critic emotional judge (always called)
        "emo_judge": FakeLLM([_emo_judge_json()]),
        "hooks": FakeLLM([_hooks_text()]),
        "bible": FakeLLM([_bible_json()]),
        "fact_extract": FakeLLM([_claims_json()]),
        "seo": FakeLLM([_seo_json()]),
        "thumb": FakeLLM([_thumb_json()]),
    }

    def fake_get_llm(name, temperature=0.7):
        return fake_get_llm.router.pop(0)

    # Order: trend → script → critic_emo_judge → (rewrite?) → hooks → bible → fact → seo → thumb
    fake_get_llm.router = [
        fakes["trend"],
        fakes["script"],
        fakes["emo_judge"],
        fakes["critic_rewrite"],   # rewrite triggers because mock script has weak CTA / scene count
        FakeLLM([_emo_judge_json()]),  # post-rewrite emo judge
        fakes["hooks"],
        fakes["bible"],
        fakes["fact_extract"],
        fakes["seo"],
        fakes["thumb"],
    ]

    monkeypatch.setattr(llm_mod, "get_llm", fake_get_llm)
    from content_factory.agents import visual_director
    for mod in (trend_hunter, script_writer, pattern_critic, hook_tester,
                visual_director, fact_checker, seo_hashtag, thumbnail_designer):
        monkeypatch.setattr(mod, "get_llm", fake_get_llm, raising=False)

    # Redirect output dir to tmp
    out = tmp_path / "run01"
    (out / "images").mkdir(parents=True)
    (out / "broll").mkdir(parents=True)

    from content_factory.graph import build_graph

    graph = build_graph()
    state = graph.invoke({"niche": "AI agents", "run_id": "run01", "output_dir": out, "errors": []})

    # ffmpeg compose may fail if ffmpeg/binary missing; we still expect script + seo
    assert state["script"].scenes
    assert state["seo"].yt_title
    assert (out / "script.json").exists()
    assert (out / "seo.json").exists()


def test_topic_path_skips_trend_hunter(monkeypatch, tmp_path: Path):
    """When --topic is given, the topic_resolver runs (no LLM needed for trend) and
    Script Writer should still produce a valid script. Only 4 LLM calls expected:
    script, fact_extract, seo, thumb."""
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

    queue = [
        FakeLLM([_script_json()]),
        FakeLLM([_emo_judge_json()]),
        FakeLLM([_script_json()]),  # critic rewrite (may or may not be consumed)
        FakeLLM([_emo_judge_json()]),  # post-rewrite emo judge
        FakeLLM([_hooks_text()]),
        FakeLLM([_bible_json()]),
        FakeLLM([_claims_json()]),
        FakeLLM([_seo_json()]),
        FakeLLM([_thumb_json()]),
    ]

    def fake_get_llm(name, temperature=0.7):
        return queue.pop(0)

    from content_factory.agents import hook_tester, pattern_critic, visual_director
    for mod in (llm_mod, trend_hunter, script_writer, pattern_critic, hook_tester,
                visual_director, fact_checker, seo_hashtag, thumbnail_designer):
        monkeypatch.setattr(mod, "get_llm", fake_get_llm, raising=False)

    out = tmp_path / "topic_run"
    (out / "images").mkdir(parents=True)
    (out / "broll").mkdir(parents=True)

    from content_factory.graph import build_graph

    graph = build_graph()
    state = graph.invoke({
        "niche": "AI",
        "topic": "How to use Claude Code in 60 seconds",
        "context": "Mention the new SDK and the 200k context window.",
        "run_id": "topic_run",
        "output_dir": out,
        "errors": [],
    })

    assert state["chosen_trend"].title == "How to use Claude Code in 60 seconds"
    assert state["script"].scenes
    assert (out / "script.json").exists()
    # We may or may not consume the critic-rewrite slot depending on the
    # mocked script's score. The hook_tester always consumes one. Either
    # way: between 0 and 2 items left.
    assert len(queue) <= 2
