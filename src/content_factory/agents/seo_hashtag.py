"""SEO / Hashtag Agent — GPT-5.5.

Generates platform-tuned metadata for both YouTube and Instagram.
"""
from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from ..llm import get_llm
from ..state import FactoryState, SeoMetadata
from ..utils.json_extract import extract_json
from ..utils.logging import get_logger

log = get_logger(__name__)

_SYSTEM = """You are an SEO expert for short-form video.
Produce metadata optimized for both YouTube Shorts and Instagram Reels.

CONSTRAINTS
- yt_title: <= 60 chars, click-driven, no clickbait lies. Use #Shorts at the end.
- yt_description: <= 1500 chars, opening sentence is a strong hook, includes 3-5
  relevant hashtags inline, ends with a CTA.
- yt_tags: 15-25 lowercase tags, ordered most → least specific.
- ig_caption: <= 2200 chars, opens with a hook line, uses line breaks, ends with
  a CTA + hashtags grouped on the last lines.
- hashtags: 25-30 hashtags total (without the # symbol), mix of broad/niche/long-tail.

OUTPUT — STRICT JSON ONLY:
{
  "yt_title": "...",
  "yt_description": "...",
  "yt_tags": ["..."],
  "ig_caption": "...",
  "hashtags": ["..."]
}
"""


def run(state: FactoryState) -> FactoryState:
    script = state["script"]
    trend = state["chosen_trend"]
    log.info("[seo] generating metadata")

    llm = get_llm("fast", temperature=0.7)
    resp = llm.invoke(
        [
            SystemMessage(content=_SYSTEM),
            HumanMessage(
                content=(
                    f"NICHE: {state['niche']}\n"
                    f"TREND: {trend.title}\n"
                    f"HOOK: {script.hook}\n"
                    f"FULL NARRATION:\n{script.full_narration}\n\n"
                    "Return JSON now."
                )
            ),
        ]
    )
    data = extract_json(resp.content)
    seo = SeoMetadata(**data)
    (state["output_dir"] / "seo.json").write_text(seo.model_dump_json(indent=2))
    log.info("[seo] title='%s'", seo.yt_title)
    return {"seo": seo}
