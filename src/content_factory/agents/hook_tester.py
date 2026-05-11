"""Hook Tester — generates 3 alternative hook variations for the chosen script
so the user can A/B test them when posting (Instagram supports caption swaps,
and you can repost the same Reel with a different first 1-2 seconds).

Cheap call. Saves to alt_hooks.txt next to the script.
"""
from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from .. import formats as fmt
from ..llm import get_llm
from ..state import FactoryState
from ..utils.logging import get_logger

log = get_logger(__name__)

_SYSTEM = """Generate 3 ALTERNATIVE hooks for the same Reels script.
Each must:
- Be <= 12 words
- Use a DIFFERENT proven viral pattern than the others (Confession, Contradiction,
  Hot Take, Open Loop, Number-Tease)
- Match this format's hook style: __HOOK_STYLE__
- Avoid banned generic openers (no "stop scrolling", "did you know", "in this
  video", "watch till the end")
- Punch hard in the first 5 words

Output 3 lines, one hook per line, no numbering, no explanations."""


def run(state: FactoryState) -> FactoryState:
    script = state.get("script")
    if not script:
        return {}
    format_spec = fmt.get(state.get("format"))
    llm = get_llm("fast", temperature=0.95)
    sys_prompt = _SYSTEM.replace("__HOOK_STYLE__", format_spec.hook_style)
    user_msg = (
        f"TOPIC: {script.scenes[0].narration if script.scenes else script.hook}\n"
        f"CURRENT HOOK (do NOT repeat or paraphrase): {script.hook}\n"
        f"CTA: {script.cta}\n\n"
        f"Give me 3 stronger alternatives."
    )
    try:
        resp = llm.invoke([SystemMessage(content=sys_prompt), HumanMessage(content=user_msg)])
        lines = [ln.strip(" -•\t") for ln in (resp.content or "").splitlines() if ln.strip()]
        # Filter: <=12 words, different from current
        alts: list[str] = []
        cur_norm = script.hook.lower().strip()
        for ln in lines:
            ln = ln.lstrip("0123456789.) ").strip().strip('"').strip("'")
            if not ln or ln.lower().strip() == cur_norm:
                continue
            if len(ln.split()) > 14:
                continue
            alts.append(ln)
            if len(alts) == 3:
                break
        if alts:
            out = state["output_dir"] / "alt_hooks.txt"
            out.write_text(
                "# Alternative hooks for A/B testing\n"
                "# Repost the Reel with one of these as the first overlay/voiceover line.\n\n"
                f"CURRENT: {script.hook}\n\n"
                + "\n".join(f"ALT {i+1}: {a}" for i, a in enumerate(alts))
                + "\n"
            )
            log.info("[hooks] saved %d alternatives → alt_hooks.txt", len(alts))
        return {"alt_hooks": alts}
    except Exception as e:
        log.warning("[hooks] generation failed: %s", e)
        return {"alt_hooks": []}
