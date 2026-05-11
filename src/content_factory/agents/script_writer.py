"""Script Writer — Claude Opus 4.7.

Produces a tight, scene-by-scene Short script with hook, body, and CTA,
shaped by a viral format blueprint (POV / Tier-rank / Horror / Transformation /
Hot-take). Pacing is forced to Reels-native rhythm: 8-14 scenes of 1.5-3s each.
"""
from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from .. import formats as fmt
from ..config import settings
from ..llm import get_llm
from ..state import FactoryState, Scene, Script
from ..utils.json_extract import extract_json
from ..utils.logging import get_logger

log = get_logger(__name__)

_SYSTEM = """You are a top-1% short-form (Instagram Reels / TikTok / YouTube Shorts)
scriptwriter who has produced multiple 10M+ view videos. You write punchy,
retention-optimized vertical-video scripts that follow proven viral patterns.

Above all else you understand that **viewers feel before they think**. You plan
the EMOTIONAL CURVE of a Reel before you write a single word.

NON-NEGOTIABLE RULES
1. FORMAT: __FORMAT_LABEL__
   Hook style: __HOOK_STYLE__
   Structure (follow exactly):
__STRUCTURE__
   CTA style: __CTA_STYLE__
   Visual direction (apply to every visual_prompt):
   __VISUAL_STYLE__
   Information density target: __INFO_DENSITY__   (low = mood/vibes; high = stacked facts)
   Visual orientation: __VISUAL_ORIENTATION__   (literal = show subject; symbolic = show feeling)
   Suggested emotional arc shape: __ARC_TEMPLATE__

2. EMOTIONAL ARC (do this FIRST, before writing scenes):
   Plan a 4-7 step emotion sequence that the viewer should feel from scene 1
   to the CTA. Each scene is then *engineered* to land its assigned emotion.
   Emotion words must be specific (curiosity, dread, ache, awe, recognition,
   defiance, release) — never generic ("interesting", "cool", "good").

3. PACING (the #1 reason most AI Reels die):
   - Total runtime <= __MAX_S__ seconds (~__MAX_WORDS__ words at ~165 WPM).
   - __SCENE_COUNT__ scenes total. Each scene __MIN_S__-__MAX_SCENE_S__s of narration.
   - For low-density formats (horror/POV) lines can be shorter (3-6 words);
     for high-density (hot_take/tier_rank) up to 9 words.
   - The first scene's narration IS the hook — do not duplicate the hook field.

4. HOOK (first 1.5s — kills 80% of viewers if weak):
   - Use ONE proven pattern: Confession | Contradiction | HotTake | OpenLoop | NumberTease.
   - <= 12 words. Conversational. Banned: "Stop scrolling", "Did you know",
     "In this video", "Watch till the end".
   - Must create a knowledge gap, emotional spike, or visual curiosity.

5. TWIST: place an unexpected reveal / contrarian beat at ~60% of runtime.
   Mark which scene index is the twist in the JSON.

6. HERO SCENES: mark exactly 3 scenes as `"hero": true` — the **hook scene**,
   the **twist scene**, and the **final payoff/CTA scene**. These will be
   rendered with a premium image model. All others should be `"hero": false`.

7. CTA: must bait a comment (question, opinion split, keyword reply). No
   generic "follow for more". Apply the CTA style above.

8. EMPHASIS: in each narration line, wrap 1-2 KEY words in **double asterisks**.
   These will be visually emphasized in burned-in captions. At least 60% of
   scenes must have emphasis.

9. EVERY scene needs:
   - `visual_prompt`: 1-sentence image direction. Lean __VISUAL_ORIENTATION__.
     SYMBOLIC means: don't show the literal subject ("AI replacing workers")
     — show the *feeling* of it ("a vast empty office, single chair under
     flickering fluorescent, rain on glass at night"). LITERAL means show
     the actual subject clearly.
   - `b_roll_query`: 3-5 keyword stock-footage query.
   - `visual_kind`: "ai_image" | "stock_video" | "stock_photo".
   - `target_duration_s`: __MIN_S__-__MAX_SCENE_S__.
   - `on_screen_text`: short bold overlay (3-6 words) — punchier than the narration.
   - `emotional_beat`: the single emotion this scene must land (from your arc).
   - `hero`: true ONLY for hook / twist / final.

OUTPUT — STRICT JSON ONLY (no prose, no markdown fences):
{
  "hook": "...",
  "hook_pattern": "Confession|Contradiction|HotTake|OpenLoop|NumberTease",
  "twist_scene_index": 7,
  "emotional_arc": ["curiosity","tension","dread","realization","release"],
  "scenes": [
    {
      "index": 0,
      "narration": "5-9 words with **emphasis** on key terms",
      "visual_prompt": "...",
      "b_roll_query": "...",
      "visual_kind": "ai_image|stock_video|stock_photo",
      "target_duration_s": 2.0,
      "on_screen_text": "PUNCHY OVERLAY",
      "emotional_beat": "curiosity",
      "hero": true
    }
  ],
  "cta": "comment-bait one-liner",
  "estimated_duration_s": 28.0
}
"""


def run(state: FactoryState) -> FactoryState:
    trend = state["chosen_trend"]
    context = state.get("context", "").strip()
    format_spec = fmt.get(state.get("format"))
    max_s = settings.target_duration_s
    max_words = int(max_s * 165 / 60)

    log.info(
        "[script] format=%s | writing for: %s%s",
        format_spec.key,
        trend.title,
        " (with extra context)" if context else "",
    )
    llm = get_llm("reasoning", temperature=0.85)

    sys_prompt = (
        _SYSTEM
        .replace("__MAX_S__", str(max_s))
        .replace("__MAX_WORDS__", str(max_words))
        .replace("__SCENE_COUNT__", str(format_spec.target_scene_count))
        .replace("__MIN_S__", f"{format_spec.scene_min_s:g}")
        .replace("__MAX_SCENE_S__", f"{format_spec.scene_max_s:g}")
        .replace("__FORMAT_LABEL__", format_spec.label)
        .replace("__HOOK_STYLE__", format_spec.hook_style)
        .replace("__STRUCTURE__", "   " + format_spec.structure.replace("\n", "\n   "))
        .replace("__CTA_STYLE__", format_spec.cta_style)
        .replace("__VISUAL_STYLE__", format_spec.visual_style)
        .replace("__INFO_DENSITY__", format_spec.information_density)
        .replace("__VISUAL_ORIENTATION__", format_spec.literal_vs_symbolic)
        .replace("__ARC_TEMPLATE__", format_spec.emotional_arc_template)
    )

    user_msg = (
        f"TREND TITLE: {trend.title}\n"
        f"HOOK SEED: {trend.hook}\n"
        f"WHY NOW: {trend.why_now}\n"
        f"SOURCES: {trend.sources}\n"
    )
    if context:
        user_msg += (
            "\nEXTRA CONTEXT FROM USER — incorporate naturally, follow any "
            "specific facts/angles/style notes provided:\n"
            f"{context}\n"
        )
    user_msg += (
        f"\nWrite the {format_spec.label} script now as JSON. "
        f"Remember: {format_spec.target_scene_count} scenes, 1.5-3s each, "
        f"twist at scene ~{int(format_spec.target_scene_count * 0.6)}, "
        f"emphasis with **bold** on key words. JSON only."
    )
    resp = llm.invoke(
        [
            SystemMessage(content=sys_prompt),
            HumanMessage(content=user_msg),
        ]
    )
    data = extract_json(resp.content)
    scenes = [Scene(**s) for s in data["scenes"]]
    # Safety: if the model didn't mark heroes, auto-flag hook/twist/last
    if not any(sc.hero for sc in scenes) and scenes:
        twist = int(data.get("twist_scene_index", max(0, int(len(scenes) * 0.6))))
        twist = max(0, min(twist, len(scenes) - 1))
        for i in (0, twist, len(scenes) - 1):
            scenes[i].hero = True
    script = Script(
        hook=data["hook"],
        scenes=scenes,
        cta=data["cta"],
        estimated_duration_s=float(data.get("estimated_duration_s", max_s)),
        emotional_arc=list(data.get("emotional_arc", [])),
    )
    # Persist
    out = state["output_dir"] / "script.json"
    out.write_text(script.model_dump_json(indent=2))
    log.info(
        "[script] %d scenes, ~%.1fs (pattern=%s, twist@%s, hero=%d, arc=%s)",
        len(scenes),
        script.estimated_duration_s,
        data.get("hook_pattern", "?"),
        data.get("twist_scene_index", "?"),
        sum(1 for sc in scenes if sc.hero),
        " → ".join(script.emotional_arc) or "?",
    )
    return {"script": script}

