"""Visual Director — the missing taste layer.

Two responsibilities:
  1. Build a **VisualIdentity** style bible for the entire Reel (palette,
     lighting, weather, lens, motifs, mood, references). One unified universe
     so scenes don't look like a stock-photo collage.
  2. Rewrite each scene's literal `visual_prompt` into a **cinematic_prompt**
     — symbolic, atmospheric, mood-first — that stitches in the bible's
     identity. Stored on the Scene model and used preferentially at render time.

Runs after the script is finalized (post pattern_critic + hook_tester) and
before the editor/voiceover fan-out so prompts are ready by image-gen time.

Single LLM call (reasoning model). Cheap relative to image generation.
"""
from __future__ import annotations

import json
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from .. import formats as fmt
from ..llm import get_llm
from ..state import FactoryState, Script, VisualIdentity
from ..utils.json_extract import extract_json
from ..utils.logging import get_logger

log = get_logger(__name__)


_SYSTEM = """You are an award-winning cinematographer + art-director (think
Roger Deakins meets A24 visual identity). Your job is to turn a Reels script
into a cohesive cinematic universe.

You will:
  1. Define a single VISUAL IDENTITY (style bible) for the whole Reel.
  2. Rewrite each scene's literal visual prompt into a CINEMATIC, SYMBOLIC,
     EMOTIONALLY LOADED prompt that draws on the identity.

PRINCIPLES (apply ruthlessly):
- Show feeling, not subject. "AI replacing workers" → "vast empty corporate
  office at night, single chair under flickering fluorescent, rain on glass,
  Blade Runner 2049 atmosphere".
- Specificity > genericness. Name the lens, the time of day, the texture,
  the color temperature.
- One universe. Every prompt must reference the bible's palette, lighting,
  weather, and at least one motif — so the cuts feel like one film.
- 9:16 vertical composition. Subject placed for headroom + caption space
  at the bottom third.
- No anime / cartoon / illustration unless the script demands it.
- Hero scenes (hook, twist, payoff) get the strongest, most iconic imagery.

CONSTRAINTS:
- Format: __FORMAT_LABEL__
- Visual orientation target: __VISUAL_ORIENTATION__   (literal=show subject; symbolic=show feeling; balanced=mix)
- Reel mood (from script's emotional_arc): __ARC__

OUTPUT — STRICT JSON ONLY:
{
  "visual_identity": {
    "palette": ["cold cyan", "deep teal", "ink black", "warm sodium amber"],
    "lighting": "low-key volumetric, single hard rim, flickering practicals",
    "weather": "rain on glass, fog at ground level",
    "camera_style": "anamorphic slow dolly, shallow DoF, slight handheld breathing",
    "lens": "35mm anamorphic, T2.0",
    "film_stock": "Kodak Portra 400 grain, mild halation",
    "motifs": ["empty chairs", "flickering screens", "silhouettes against rain", "wet asphalt"],
    "mood": "haunting, melancholic, dread-soaked but quietly beautiful",
    "references": ["Villeneuve Blade Runner 2049", "Tarkovsky Stalker"]
  },
  "scenes": [
    {
      "index": 0,
      "cinematic_prompt": "40-60 word vivid cinematic shot description that uses the bible's palette/lighting/lens/motifs and lands the scene's emotional_beat — symbolic, NOT literal."
    }
  ]
}

You MUST return one scene entry per input scene, in the same order.
"""


def _scene_summary(script: Script) -> list[dict[str, Any]]:
    return [
        {
            "index": s.index,
            "narration": s.narration,
            "literal_prompt": s.visual_prompt,
            "emotional_beat": s.emotional_beat or "",
            "hero": s.hero,
        }
        for s in script.scenes
    ]


def run(state: FactoryState) -> FactoryState:
    script: Script = state["script"]
    format_spec = fmt.get(state.get("format"))
    out_dir = state["output_dir"]

    log.info("[visual_director] designing style bible for %d scenes", len(script.scenes))

    sys_prompt = (
        _SYSTEM
        .replace("__FORMAT_LABEL__", format_spec.label)
        .replace("__VISUAL_ORIENTATION__", format_spec.literal_vs_symbolic)
        .replace("__ARC__", " → ".join(script.emotional_arc) or format_spec.emotional_arc_template)
    )

    user_msg = (
        f"TOPIC: {state.get('topic') or state.get('chosen_trend').title}\n\n"
        f"FORMAT VISUAL DIRECTION (baseline):\n{format_spec.visual_style}\n\n"
        f"SCRIPT HOOK: {script.hook}\n"
        f"CTA: {script.cta}\n\n"
        f"SCENES:\n{json.dumps(_scene_summary(script), indent=2)}\n\n"
        "Now produce the JSON: visual_identity + one cinematic_prompt per scene."
    )

    llm = get_llm("reasoning", temperature=0.9)
    try:
        resp = llm.invoke([SystemMessage(content=sys_prompt), HumanMessage(content=user_msg)])
        data = extract_json(resp.content)
    except Exception as e:
        log.warning("[visual_director] LLM/parse failed (%s) — falling back to format defaults", e)
        return _fallback(state, script, format_spec, out_dir)

    try:
        identity = VisualIdentity(**(data.get("visual_identity") or {}))
    except Exception as e:
        log.warning("[visual_director] bad identity payload (%s) — using empty bible", e)
        identity = VisualIdentity()

    suffix = identity.style_suffix()
    out_scenes = {int(s["index"]): s.get("cinematic_prompt", "") for s in (data.get("scenes") or [])}

    for sc in script.scenes:
        cinematic = (out_scenes.get(sc.index) or "").strip()
        if not cinematic:
            # Fallback: compose from literal + bible
            cinematic = sc.visual_prompt
        # Always lock identity by appending the style suffix (idempotent enough)
        sc.cinematic_prompt = f"{cinematic}. {suffix}" if suffix else cinematic

    # Persist
    (out_dir / "style_bible.json").write_text(identity.model_dump_json(indent=2))
    (out_dir / "script.json").write_text(script.model_dump_json(indent=2))
    log.info(
        "[visual_director] palette=%s | motifs=%s | refs=%s",
        identity.palette[:3],
        identity.motifs[:3],
        identity.references[:2],
    )
    return {"visual_identity": identity, "script": script}


def _fallback(state: FactoryState, script: Script, format_spec, out_dir) -> FactoryState:
    """No-LLM bible: derive a minimal identity from the format's visual_style."""
    identity = VisualIdentity(
        mood=format_spec.label,
        camera_style=format_spec.visual_style[:200],
    )
    suffix = identity.style_suffix()
    for sc in script.scenes:
        sc.cinematic_prompt = f"{sc.visual_prompt}. {suffix}" if suffix else sc.visual_prompt
    (out_dir / "style_bible.json").write_text(identity.model_dump_json(indent=2))
    (out_dir / "script.json").write_text(script.model_dump_json(indent=2))
    return {"visual_identity": identity, "script": script}
