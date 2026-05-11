"""Fact Checker — Claude Opus 4.7 + Tavily.

Verifies factual claims in the script, corrects narration if needed, and
attaches a FactCheckReport. Mutates `state.script` if corrections are made.
"""
from __future__ import annotations

import re

from langchain_core.messages import HumanMessage, SystemMessage

from ..llm import get_llm
from ..state import FactCheckReport, FactClaim, FactoryState, Scene, Script
from ..tools.web_search import search
from ..utils.json_extract import extract_json
from ..utils.logging import get_logger

log = get_logger(__name__)

_EXTRACT_SYS = """Extract every distinct factual claim from this short-video narration.
Return JSON: {"claims": ["<claim 1>", "<claim 2>", ...]}.
Skip opinions, calls-to-action, and rhetorical lines. Keep claims atomic and verifiable.
"""

_VERIFY_SYS = """You are a meticulous fact-checker. For each claim, decide:
  - "supported"     → evidence in sources confirms it
  - "refuted"       → evidence contradicts it
  - "unverifiable"  → no clear evidence either way

For refuted claims, propose a `correction` that preserves the narrative flow.
Then produce `revised_narration` that is the original narration with all
refuted claims replaced by their corrections (keep tone and rhythm).
Mark `safe_to_publish=false` only if a refuted claim cannot be safely corrected
without harming the message.

OUTPUT — STRICT JSON ONLY:
{
  "claims": [{"claim": "...", "verdict": "supported|refuted|unverifiable",
              "correction": "..." | null, "sources": ["url"]}],
  "revised_narration": "<full revised narration text or null>",
  "safe_to_publish": true
}
"""


def _extract_claims(narration: str) -> list[str]:
    llm = get_llm("reasoning", temperature=0.0)
    r = llm.invoke([SystemMessage(content=_EXTRACT_SYS), HumanMessage(content=narration)])
    return list(extract_json(r.content).get("claims", []))


def _gather_evidence(claims: list[str]) -> str:
    chunks = []
    for c in claims[:8]:  # cap to keep context tight
        try:
            for r in search(c, max_results=3, depth="advanced"):
                chunks.append(f"[{c}] {r['title']} — {r['url']}\n{r['content'][:400]}")
        except Exception as e:
            log.warning("search failed: %s", e)
    return "\n\n".join(chunks)


def _redistribute_revised(script: Script, revised: str) -> Script:
    """Best-effort: if revised text is given, replace per-scene narrations
    proportionally to original lengths so timing stays aligned."""
    sentences = re.split(r"(?<=[.!?])\s+", revised.strip())
    # keep hook + cta unchanged; redistribute middle scene narrations
    if len(sentences) < len(script.scenes):
        return script  # not enough to redistribute; leave original
    new_scenes = []
    per = max(1, len(sentences) // len(script.scenes))
    for i, s in enumerate(script.scenes):
        chunk = sentences[i * per : (i + 1) * per] if i < len(script.scenes) - 1 else sentences[i * per :]
        new_scenes.append(
            Scene(
                index=s.index,
                narration=" ".join(chunk).strip() or s.narration,
                visual_prompt=s.visual_prompt,
                b_roll_query=s.b_roll_query,
                visual_kind=s.visual_kind,
                target_duration_s=s.target_duration_s,
                on_screen_text=s.on_screen_text,
            )
        )
    return Script(
        hook=script.hook,
        scenes=new_scenes,
        cta=script.cta,
        estimated_duration_s=script.estimated_duration_s,
    )


def run(state: FactoryState) -> FactoryState:
    script: Script = state["script"]
    narration = script.full_narration
    log.info("[fact-check] verifying script (%d chars)", len(narration))

    claims = _extract_claims(narration)
    if not claims:
        report = FactCheckReport(claims=[], safe_to_publish=True)
        return {"fact_check": report}

    evidence = _gather_evidence(claims)
    llm = get_llm("reasoning", temperature=0.0)
    resp = llm.invoke(
        [
            SystemMessage(content=_VERIFY_SYS),
            HumanMessage(
                content=(
                    f"NARRATION:\n{narration}\n\n"
                    f"CLAIMS TO VERIFY:\n- " + "\n- ".join(claims) + f"\n\n"
                    f"EVIDENCE:\n{evidence}\n\nReturn JSON now."
                )
            ),
        ]
    )
    data = extract_json(resp.content)
    report = FactCheckReport(
        claims=[FactClaim(**c) for c in data["claims"]],
        revised_narration=data.get("revised_narration"),
        safe_to_publish=bool(data.get("safe_to_publish", True)),
    )

    updated_script = script
    if report.revised_narration and any(c.verdict == "refuted" for c in report.claims):
        log.info("[fact-check] applying corrections")
        updated_script = _redistribute_revised(script, report.revised_narration)
        (state["output_dir"] / "script.json").write_text(updated_script.model_dump_json(indent=2))

    (state["output_dir"] / "fact_check.json").write_text(report.model_dump_json(indent=2))
    return {"fact_check": report, "script": updated_script}
