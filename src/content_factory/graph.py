"""LangGraph wiring of the content-factory pipeline.

Two entry paths:
  - With  --topic → topic_resolver (skips trending search)
  - Without       → trend_hunter (auto-discovers trending angles)

Both converge to:
    → script_writer → fact_checker → fan-out(seo, voiceover, thumbnail) → editor → END
"""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from .agents import (
    fact_checker,
    hook_tester,
    pattern_critic,
    script_writer,
    seo_hashtag,
    thumbnail_designer,
    topic_resolver,
    trend_hunter,
    video_editor,
    visual_director,
    voiceover,
)
from .state import FactoryState


def _route_entry(state: FactoryState) -> str:
    """Choose the first node based on whether the user supplied --topic."""
    return "topic_resolver" if state.get("topic", "").strip() else "trend_hunter"


def build_graph():
    g = StateGraph(FactoryState)
    g.add_node("topic_resolver", topic_resolver.run)
    g.add_node("trend_hunter", trend_hunter.run)
    g.add_node("script_writer", script_writer.run)
    g.add_node("pattern_critic", pattern_critic.run)
    g.add_node("hook_tester", hook_tester.run)
    g.add_node("visual_director", visual_director.run)
    g.add_node("fact_checker", fact_checker.run)
    g.add_node("seo_hashtag", seo_hashtag.run)
    g.add_node("voiceover", voiceover.run)
    g.add_node("thumbnail_designer", thumbnail_designer.run)
    g.add_node("video_editor", video_editor.run)

    # Conditional entry: explicit topic OR auto-discovered trend
    g.add_conditional_edges(
        START,
        _route_entry,
        {"topic_resolver": "topic_resolver", "trend_hunter": "trend_hunter"},
    )
    g.add_edge("topic_resolver", "script_writer")
    g.add_edge("trend_hunter", "script_writer")

    # Critic + hook A/B + visual director between script and fact check
    g.add_edge("script_writer", "pattern_critic")
    g.add_edge("pattern_critic", "hook_tester")
    g.add_edge("hook_tester", "visual_director")
    g.add_edge("visual_director", "fact_checker")

    # fan-out: three independent producers
    g.add_edge("fact_checker", "seo_hashtag")
    g.add_edge("fact_checker", "voiceover")
    g.add_edge("fact_checker", "thumbnail_designer")

    # fan-in: editor waits for all three
    g.add_edge("seo_hashtag", "video_editor")
    g.add_edge("voiceover", "video_editor")
    g.add_edge("thumbnail_designer", "video_editor")

    g.add_edge("video_editor", END)
    return g.compile()
