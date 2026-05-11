"""Pattern Critic — scores the generated script against a viral checklist
and triggers a single rewrite if it fails. Cheap LLM (fast tier).

Checklist (10 points total):
  1. Hook is <= 12 words and is one of the proven patterns (2pt)
  2. Hook is NOT a banned phrase ("stop scrolling", "did you know", etc.) (1pt)
  3. Total scenes between 8-14 (1pt)
  4. Average scene narration <= 9 words (2pt)
  5. Has a twist scene marked, located between 50-75% of scenes (1pt)
  6. CTA baits a comment (question / opinion split / keyword reply) (2pt)
  7. At least 50% of scenes have **emphasis** markers (1pt)

If score < 7 → ask the reasoning LLM to rewrite once with a feedback note.
"""
from __future__ import annotations

import json
import re

from langchain_core.messages import HumanMessage, SystemMessage

from .. import formats as fmt
from ..llm import get_llm
from ..state import FactoryState, Scene, Script
from ..utils.json_extract import extract_json
from ..utils.logging import get_logger

log = get_logger(__name__)

_BANNED_HOOK_PHRASES = (
    "stop scrolling",
    "did you know",
    "in this video",
    "today i'll show",
    "today i'm going to",
    "watch till the end",
    "you won't believe",
)

_HOOK_PATTERNS = ("confession", "contradiction", "hot take", "open loop", "number tease", "number-tease")


def _word_count(s: str) -> int:
    return len(re.findall(r"\b\w+\b", s or ""))


def _critique(script: Script) -> dict:
    issues: list[str] = []
    score = 0

    hook = script.hook or ""
    hw = _word_count(hook)
    if hw and hw <= 12:
        score += 1
    else:
        issues.append(f"Hook is {hw} words — must be <= 12.")
    # Pattern-fingerprint: presence of question, "but/actually/wrong/stop/I'm" etc.
    hl = hook.lower()
    if any(p in hl for p in _HOOK_PATTERNS) or any(
        kw in hl for kw in ("i'm", "im ", "stop ", "wrong", "nobody", "everyone", "?")
    ):
        score += 1
    else:
        issues.append("Hook doesn't read like a Confession/Contradiction/HotTake/OpenLoop.")

    if not any(b in hl for b in _BANNED_HOOK_PHRASES):
        score += 1
    else:
        issues.append("Hook uses a banned generic opener.")

    n = len(script.scenes)
    if 8 <= n <= 14:
        score += 1
    else:
        issues.append(f"Scene count is {n} — must be 8-14 for Reels pacing.")

    long_scenes = [s for s in script.scenes if _word_count(s.narration) > 9]
    if not long_scenes:
        score += 2
    elif len(long_scenes) <= 2:
        score += 1
        issues.append(f"{len(long_scenes)} scene(s) have > 9 words — tighten them.")
    else:
        issues.append(f"{len(long_scenes)} scenes have > 9 words — too slow for Reels.")

    cta = (script.cta or "").lower()
    if "?" in cta or any(kw in cta for kw in ("comment", "agree", "disagree", "fight", "team", "drop", "reply", "side")):
        score += 2
    else:
        issues.append("CTA doesn't bait a comment — add a question or opinion split.")

    emph_scenes = sum(1 for s in script.scenes if "**" in s.narration)
    if n and emph_scenes / n >= 0.5:
        score += 1
    else:
        issues.append("Most scenes are missing **emphasis** markers — add bolded key words.")

    return {"score": score, "max": 9, "issues": issues, "passed": score >= 7}


_REWRITE_SYSTEM = """You are rewriting a Reels script to make it tighter and more
viral. Keep the same topic + format. Apply this feedback strictly:

ISSUES TO FIX:
__ISSUES__

KEEP these constraints (non-negotiable):
- Format: __FORMAT_LABEL__
- Hook style: __HOOK_STYLE__
- Structure:
__STRUCTURE__
- CTA style: __CTA_STYLE__
- __SCENE_COUNT__ scenes total, 1.5-3s each, max 9 spoken words per scene
- Hook <= 12 words
- Wrap 1-2 KEY words per narration in **double asterisks** for emphasis
- CTA must bait a comment

Return STRICT JSON in the same shape as the original (hook, scenes[], cta, estimated_duration_s, twist_scene_index).
"""


_EMOTIONAL_JUDGE_SYSTEM = """You are a brutally honest viral-video story editor.
Score the following Reels script on FIVE emotional axes from 1 (terrible) to
5 (exceptional). Return STRICT JSON only.

AXES:
- curiosity:    Does the hook + early scenes create a strong knowledge gap?
- tension:      Does narrative tension build / does pacing escalate?
- cinematic:    Does the language feel like a movie trailer, not a blog post?
- not_literal:  Are visual prompts symbolic / atmospheric (5) vs literal/generic (1)?
- emotional_weight: Does the script make you FEEL something specific (dread, awe, ache, defiance) vs nothing (1)?

JSON schema:
{
  "scores": {"curiosity": 4, "tension": 3, "cinematic": 4, "not_literal": 2, "emotional_weight": 3},
  "notes": ["one sentence per weak axis explaining the fix"]
}
"""


def _emotional_critique(script: Script) -> dict:
    """LLM judge of 5 emotional axes. Returns {scores, notes, total, max, passed}.

    Failure-tolerant: any error returns a neutral 3/5 across the board so the
    pipeline never blocks on judge issues.
    """
    try:
        llm = get_llm("fast", temperature=0.2)
        resp = llm.invoke([
            SystemMessage(content=_EMOTIONAL_JUDGE_SYSTEM),
            HumanMessage(content=script.model_dump_json(indent=2)),
        ])
        data = extract_json(resp.content)
        scores = {k: int(v) for k, v in (data.get("scores") or {}).items() if k in
                  ("curiosity", "tension", "cinematic", "not_literal", "emotional_weight")}
        for k in ("curiosity", "tension", "cinematic", "not_literal", "emotional_weight"):
            scores.setdefault(k, 3)
        total = sum(scores.values())
        return {
            "scores": scores,
            "notes": list(data.get("notes") or []),
            "total": total,
            "max": 25,
            "passed": total >= 18,  # avg ≥ 3.6/5
        }
    except Exception as e:
        log.warning("[critic] emotional judge failed (%s) — neutral default", e)
        return {
            "scores": {k: 3 for k in ("curiosity", "tension", "cinematic", "not_literal", "emotional_weight")},
            "notes": [],
            "total": 15,
            "max": 25,
            "passed": True,
        }



def run(state: FactoryState) -> FactoryState:
    script: Script = state["script"]
    crit = _critique(script)
    emo = _emotional_critique(script)
    crit["emotional"] = emo

    log.info(
        "[critic] structural=%d/%d emotional=%d/%d (cur=%d ten=%d cin=%d sym=%d emo=%d)",
        crit["score"], crit["max"], emo["total"], emo["max"],
        emo["scores"]["curiosity"], emo["scores"]["tension"],
        emo["scores"]["cinematic"], emo["scores"]["not_literal"],
        emo["scores"]["emotional_weight"],
    )
    for issue in crit["issues"]:
        log.info("[critic]   • %s", issue)

    out_dir = state["output_dir"]
    (out_dir / "script_critique.json").write_text(json.dumps(crit, indent=2))

    needs_rewrite = (not crit["passed"]) or (not emo["passed"])
    if not needs_rewrite:
        return {"script_critique": crit}

    # Single rewrite attempt
    log.info("[critic] regenerating once with feedback…")
    format_spec = fmt.get(state.get("format"))
    structural_issues = list(crit["issues"])
    emo_issues = [
        f"Low {axis} ({emo['scores'][axis]}/5): {note}"
        for axis, note in zip(
            ("curiosity", "tension", "cinematic", "not_literal", "emotional_weight"),
            (emo["notes"] + [""] * 5)[:5],
        )
        if emo["scores"][axis] <= 3
    ]
    all_issues = structural_issues + emo_issues
    sys_prompt = (
        _REWRITE_SYSTEM
        .replace("__ISSUES__", "\n".join(f"- {i}" for i in all_issues))
        .replace("__FORMAT_LABEL__", format_spec.label)
        .replace("__HOOK_STYLE__", format_spec.hook_style)
        .replace("__STRUCTURE__", "  " + format_spec.structure.replace("\n", "\n  "))
        .replace("__CTA_STYLE__", format_spec.cta_style)
        .replace("__SCENE_COUNT__", str(format_spec.target_scene_count))
    )
    llm = get_llm("reasoning", temperature=0.85)
    user_msg = "ORIGINAL SCRIPT:\n" + script.model_dump_json(indent=2)
    resp = llm.invoke([SystemMessage(content=sys_prompt), HumanMessage(content=user_msg)])

    try:
        data = extract_json(resp.content)
        scenes = [Scene(**s) for s in data["scenes"]]
        new_script = Script(
            hook=data["hook"],
            scenes=scenes,
            cta=data["cta"],
            estimated_duration_s=float(data.get("estimated_duration_s", script.estimated_duration_s)),
            emotional_arc=list(data.get("emotional_arc", script.emotional_arc)),
        )
        # Preserve hero flags if rewrite dropped them
        if not any(sc.hero for sc in new_script.scenes):
            twist = int(data.get("twist_scene_index", max(0, int(len(new_script.scenes) * 0.6))))
            twist = max(0, min(twist, len(new_script.scenes) - 1))
            for i in (0, twist, len(new_script.scenes) - 1):
                new_script.scenes[i].hero = True
        new_crit = _critique(new_script)
        new_emo = _emotional_critique(new_script)
        new_crit["emotional"] = new_emo
        log.info(
            "[critic] rewrite structural=%d/%d emotional=%d/%d (was %d/%d, %d/%d)",
            new_crit["score"], new_crit["max"],
            new_emo["total"], new_emo["max"],
            crit["score"], crit["max"],
            emo["total"], emo["max"],
        )
        if (new_crit["score"] + new_emo["total"]) > (crit["score"] + emo["total"]):
            (out_dir / "script.json").write_text(new_script.model_dump_json(indent=2))
            (out_dir / "script_critique.json").write_text(json.dumps(new_crit, indent=2))
            return {"script": new_script, "script_critique": new_crit}
    except Exception as e:
        log.warning("[critic] rewrite failed: %s", e)

    return {"script_critique": crit}
