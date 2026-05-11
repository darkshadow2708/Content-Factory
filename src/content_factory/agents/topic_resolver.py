"""Topic resolver — used when the user provides an explicit `--topic`.

Skips Trend Hunter entirely. Builds a synthetic `Trend` from the user's
topic + optional context so downstream agents (Script Writer, Fact Checker,
SEO) work unchanged.
"""
from __future__ import annotations

from ..state import FactoryState, Trend
from ..utils.logging import get_logger

log = get_logger(__name__)


def run(state: FactoryState) -> FactoryState:
    topic = state.get("topic", "").strip()
    context = state.get("context", "").strip()
    niche = state["niche"]

    log.info("[topic] using user-supplied topic: %s", topic)

    hook = topic if len(topic) <= 80 else topic[:77] + "..."
    why_now = (
        context.split("\n", 1)[0][:200]
        if context
        else f"User-specified topic in the {niche} niche."
    )

    trend = Trend(
        title=topic,
        hook=hook,
        why_now=why_now,
        search_volume_proxy=0,
        sources=[],
    )
    return {"trends": [trend], "chosen_trend": trend}
