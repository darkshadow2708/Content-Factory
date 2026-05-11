"""Shared LangGraph state + Pydantic models passed between agents."""
from __future__ import annotations

from pathlib import Path
from typing import Annotated, TypedDict

from pydantic import BaseModel, Field


# ─── Domain models ──────────────────────────────────────────────────────────
class Trend(BaseModel):
    title: str
    hook: str
    why_now: str
    search_volume_proxy: int = Field(0, description="Heuristic 0-100 popularity score")
    sources: list[str] = []


class Scene(BaseModel):
    index: int
    narration: str
    visual_prompt: str = Field(..., description="Prompt for AI image generation")
    b_roll_query: str = Field(..., description="Stock-footage search query")
    visual_kind: str = Field(
        "ai_image", description="ai_image | stock_video | stock_photo"
    )
    target_duration_s: float = 5.0
    on_screen_text: str | None = None
    # Phase 3 — taste layer
    emotional_beat: str = Field(
        "",
        description="The emotion this scene must land: curiosity | tension | dread | discomfort | realization | awe | release | etc.",
    )
    hero: bool = Field(
        False,
        description="If True, this is a key scene (hook / twist / payoff) and may be routed to a premium image provider.",
    )
    cinematic_prompt: str = Field(
        "",
        description="Visual-Director-rewritten prompt: symbolic, atmospheric, includes style-bible motifs. Used in preference to visual_prompt at render time.",
    )


import re

class Script(BaseModel):
    hook: str
    scenes: list[Scene]
    cta: str
    estimated_duration_s: float
    # Phase 3 — overall emotional arc planned before scenes are written
    emotional_arc: list[str] = Field(
        default_factory=list,
        description="Ordered emotion labels per beat (e.g. ['curiosity','tension','dread','realization','release']).",
    )

    @staticmethod
    def _strip_emphasis(s: str) -> str:
        """Remove **emphasis** markers — they are for caption rendering, not TTS."""
        return re.sub(r"\*\*(.+?)\*\*", r"\1", s)

    @property
    def full_narration(self) -> str:
        # If scene[0] already begins with the hook (LLMs often duplicate it
        # because the prompt asks scene 0 to BE the opener), don't double it.
        parts: list[str] = []
        first_scene = self.scenes[0].narration if self.scenes else ""

        def _norm(s: str) -> str:
            s = self._strip_emphasis(s)
            return "".join(c for c in s.lower() if c.isalnum() or c.isspace()).strip()

        if not first_scene or not _norm(first_scene).startswith(_norm(self.hook)):
            parts.append(self.hook)
        parts.extend(s.narration for s in self.scenes)
        parts.append(self.cta)
        return self._strip_emphasis(" ".join(p for p in parts if p))

    @property
    def emphasized_words(self) -> set[str]:
        """All words that were wrapped in **bold** across hook/scenes/cta — lowercased, punctuation stripped."""
        words: set[str] = set()
        for s in [self.hook, *(sc.narration for sc in self.scenes), self.cta]:
            for m in re.findall(r"\*\*(.+?)\*\*", s or ""):
                for w in m.split():
                    w = "".join(c for c in w.lower() if c.isalnum())
                    if w:
                        words.add(w)
        return words


class FactClaim(BaseModel):
    claim: str
    verdict: str  # supported | refuted | unverifiable
    correction: str | None = None
    sources: list[str] = []


class FactCheckReport(BaseModel):
    claims: list[FactClaim]
    revised_narration: str | None = None
    safe_to_publish: bool = True


class Visual(BaseModel):
    scene_index: int
    kind: str  # ai_image | stock_video | stock_photo
    path: str  # local file path
    source: str = ""  # e.g. "pexels:12345"


class SeoMetadata(BaseModel):
    yt_title: str
    yt_description: str
    yt_tags: list[str]
    ig_caption: str
    hashtags: list[str]


class VisualIdentity(BaseModel):
    """The style bible — one universe shared across every scene's visual prompt."""

    palette: list[str] = Field(default_factory=list, description="3-5 dominant colors, e.g. ['cold cyan','deep teal','ink black','neon magenta','warm amber']")
    lighting: str = ""             # e.g. "low-key volumetric, single hard rim, flickering practicals"
    weather: str = ""              # e.g. "rain on glass, fog at ground level"
    camera_style: str = ""         # e.g. "anamorphic, slow dolly, shallow DoF, slight handheld"
    lens: str = ""                 # e.g. "35mm anamorphic, T2.0"
    film_stock: str = ""           # e.g. "Kodak Portra 400 grain, mild halation"
    motifs: list[str] = Field(default_factory=list, description="Recurring symbolic objects: ['empty chairs','flickering screens','silhouettes','wet asphalt']")
    mood: str = ""                 # e.g. "haunting, melancholic, dread-soaked but quietly beautiful"
    references: list[str] = Field(default_factory=list, description="Director / film references: ['Villeneuve Blade Runner 2049','Tarkovsky Stalker','A24 Lighthouse']")

    def style_suffix(self) -> str:
        """One-liner appended to every scene image prompt to lock identity."""
        bits: list[str] = []
        if self.palette:
            bits.append("palette: " + ", ".join(self.palette))
        if self.lighting:
            bits.append("lighting: " + self.lighting)
        if self.lens:
            bits.append(self.lens)
        if self.film_stock:
            bits.append(self.film_stock)
        if self.camera_style:
            bits.append(self.camera_style)
        if self.weather:
            bits.append(self.weather)
        if self.references:
            bits.append("in the style of " + " / ".join(self.references))
        bits.append("9:16 vertical, cinematic composition, ultra-detailed, photoreal")
        return ", ".join(bits)


class CaptionCue(BaseModel):
    start_s: float
    end_s: float
    text: str
    emphasis: bool = False


# ─── LangGraph state ────────────────────────────────────────────────────────
def _merge_errors(left: list[str], right: list[str]) -> list[str]:
    return [*left, *right]


class FactoryState(TypedDict, total=False):
    niche: str
    topic: str        # optional explicit topic — when set, Trend Hunter is skipped
    context: str      # optional freeform extra context for Script Writer
    format: str       # viral format key: pov | tier_rank | horror | transformation | hot_take
    run_id: str
    output_dir: Path

    trends: list[Trend]
    chosen_trend: Trend

    script: Script
    script_critique: dict  # {score:int, issues:list[str], passed:bool, emotional:dict}
    alt_hooks: list[str]   # extra hook variants saved for manual A/B
    visual_identity: VisualIdentity  # style bible — populated by Visual Director
    fact_check: FactCheckReport

    voiceover_path: Path
    voiceover_duration_s: float
    captions: list[CaptionCue]

    visuals: list[Visual]
    thumbnail_path: Path

    seo: SeoMetadata
    final_video_path: Path

    errors: Annotated[list[str], _merge_errors]
