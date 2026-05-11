"""Thumbnail Designer — GPT-5.5 writes a high-CTR image prompt; DALL·E 3 renders it."""
from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from ..llm import get_llm
from ..state import FactoryState
from ..tools.ai_image import generate
from ..utils.logging import get_logger

log = get_logger(__name__)

_SYSTEM = """You craft prompts for click-through-optimized 9:16 vertical thumbnails.
Best-performing thumbnails:
  - One clear focal subject, dramatic lighting, high contrast
  - Bold expressive faces or single iconic object
  - 2-4 word HUGE on-image text in a heavy sans-serif (Impact-style)
  - Saturated colors with strong color blocking
  - Minimal background clutter

Return STRICT JSON:
{
  "prompt": "<final DALL·E 3 prompt — describe scene, subject, lighting, composition, the exact on-image text in quotes, color palette>",
  "on_image_text": "<2-4 words>"
}
"""


def run(state: FactoryState) -> FactoryState:
    script = state["script"]
    trend = state["chosen_trend"]
    log.info("[thumb] designing")

    llm = get_llm("fast", temperature=0.85)
    resp = llm.invoke(
        [
            SystemMessage(content=_SYSTEM),
            HumanMessage(
                content=(
                    f"VIDEO TITLE: {trend.title}\n"
                    f"HOOK: {script.hook}\n"
                    f"NICHE: {state['niche']}\n\n"
                    "Return JSON now."
                )
            ),
        ]
    )
    from ..utils.json_extract import extract_json

    data = extract_json(resp.content)
    out = state["output_dir"] / "thumbnail.png"
    generate(data["prompt"], out)
    log.info("[thumb] wrote %s", out.name)
    return {"thumbnail_path": out}
