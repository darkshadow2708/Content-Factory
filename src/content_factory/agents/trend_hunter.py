"""Trend Hunter — GPT-5.5 + Tavily web search.

Surfaces 5 trending angles for the niche, picks the best one as `chosen_trend`.
"""
from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from ..llm import get_llm
from ..state import FactoryState, Trend
from ..tools.web_search import search
from ..utils.json_extract import extract_json
from ..utils.logging import get_logger

log = get_logger(__name__)

_SYSTEM = """You are an expert short-form content trend hunter.
Given a niche and a set of fresh web search results, you identify 5 distinct,
genuinely *trending* video angles optimized for YouTube Shorts and Instagram Reels.
Each angle must be specific, hook-driven, and feel "of the moment".

Return STRICT JSON only:
{
  "trends": [
    {
      "title": "...",
      "hook": "first 3 seconds of narration that stops the scroll",
      "why_now": "1-2 sentence justification grounded in the search results",
      "search_volume_proxy": 0-100,
      "sources": ["url", "..."]
    }
  ],
  "best_index": 0
}
"""


def _gather(niche: str) -> list[dict]:
    queries = [
        f"{niche} trending this week",
        f"{niche} viral short video",
        f"{niche} news today",
        f"new {niche} 2025",
    ]
    results: list[dict] = []
    for q in queries:
        try:
            results.extend(search(q, max_results=3))
        except Exception as e:
            log.warning("search failed for %s: %s", q, e)
    # de-dup by url
    seen, dedup = set(), []
    for r in results:
        if r["url"] in seen:
            continue
        seen.add(r["url"])
        dedup.append(r)
    return dedup[:15]


def run(state: FactoryState) -> FactoryState:
    niche = state["niche"]
    context = state.get("context", "").strip()
    log.info("[trend-hunter] niche=%s%s", niche, " (with extra context)" if context else "")

    findings = _gather(niche)
    snippets = "\n\n".join(
        f"- {r['title']}\n  {r['url']}\n  {r['content'][:300]}" for r in findings
    )

    user_msg = f"NICHE: {niche}\n\nSEARCH RESULTS:\n{snippets}\n"
    if context:
        user_msg += (
            f"\nEXTRA CONTEXT FROM USER (steer trends to align with this):\n{context}\n"
        )
    user_msg += "\nReturn JSON now."

    llm = get_llm("fast", temperature=0.6)
    resp = llm.invoke(
        [
            SystemMessage(content=_SYSTEM),
            HumanMessage(content=user_msg),
        ]
    )
    data = extract_json(resp.content)
    trends = [Trend(**t) for t in data["trends"]]
    best = trends[int(data.get("best_index", 0))]
    log.info("[trend-hunter] picked: %s", best.title)
    return {"trends": trends, "chosen_trend": best}
