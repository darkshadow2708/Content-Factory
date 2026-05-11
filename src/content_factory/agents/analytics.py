"""Analytics Agent — summarizes platform metrics into actionable insights.

Run via the separate `analyze` CLI command after you've uploaded a video.
"""
from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from ..llm import get_llm
from ..tools.instagram_api import media_insights
from ..tools.youtube_api import video_stats
from ..utils.logging import get_logger

log = get_logger(__name__)

_SYSTEM = """You are a short-form analytics expert.
Given raw metrics (views, likes, comments, shares, saves, reach, etc.) for a
single short video, produce:
  1. A 2-line executive summary
  2. A list of 3-5 specific, actionable improvements for the *next* video
  3. One A/B test hypothesis worth running

Respond in concise markdown. No fluff. No restating the metrics back."""


def analyze(*, youtube_id: str | None = None, instagram_id: str | None = None) -> str:
    metrics: dict = {}
    if youtube_id:
        yt = video_stats(youtube_id)
        if yt:
            metrics["youtube"] = yt
    if instagram_id:
        ig = media_insights(instagram_id)
        if ig:
            metrics["instagram"] = ig
    if not metrics:
        return "No metrics available — check API keys / IDs."

    llm = get_llm("fast", temperature=0.4)
    resp = llm.invoke(
        [SystemMessage(content=_SYSTEM), HumanMessage(content=f"METRICS:\n{metrics}")]
    )
    return resp.content
