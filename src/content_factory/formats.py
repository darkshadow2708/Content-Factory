"""Viral format blueprints.

Each format is a proven Reels/Shorts shape with its own pacing, hook style,
visual palette, and CTA pattern. The Script Writer reads the chosen format
and bakes its rules straight into the prompt so the LLM produces something
native to that format — not a generic documentary VO.

Reference (2026 viral playbook):
- POV: first-person confession / diary scroll, handheld feel, intimate.
- Tier-rank: countdown #5 → #1 with visual rank bar; high curiosity loop.
- Horror: "this happened to me" / urban legend; whisper open, payoff twist.
- Transformation: before → process → after big reveal.
- Hot-take: contrarian opinion stated boldly, evidence stacked, mic-drop CTA.

If the user (or auto-picker) doesn't choose, we default to "hot_take" since
it tends to win on shareability for opinion/commentary niches.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FormatSpec:
    key: str
    label: str
    hook_style: str          # one-line guidance fed to LLM
    structure: str           # narrative arc the script must follow
    cta_style: str           # how the CTA should read
    visual_style: str        # global art-direction note for visual_prompt
    scene_min_s: float = 1.5
    scene_max_s: float = 3.0
    target_scene_count: int = 12  # for ~30s
    # Phase 3 — taste levers per format
    information_density: str = "medium"   # "low" (vibes) | "medium" | "high" (facts/argument)
    literal_vs_symbolic: str = "balanced" # "literal" | "balanced" | "symbolic"
    emotional_arc_template: str = "curiosity → tension → realization → release"


FORMATS: dict[str, FormatSpec] = {
    "pov": FormatSpec(
        key="pov",
        label="POV / Confession",
        hook_style=(
            "Write in first person. Open with a relatable, slightly embarrassing "
            "confession or contradiction (Weaponized Confession pattern), e.g. "
            "'I'm 30 and I just realized…' or 'Nobody talks about this but…'. "
            "<= 10 words. Must feel intimate, not promotional."
        ),
        structure=(
            "Beat 1 (hook, 1 scene): confession.\n"
            "Beat 2 (setup, 2-3 scenes): the situation that led here, sensory detail.\n"
            "Beat 3 (escalation, 3-4 scenes): why it matters / the realization.\n"
            "Beat 4 (twist at ~60%, 1-2 scenes): the unexpected angle nobody sees.\n"
            "Beat 5 (CTA, 1 scene): comment-bait question."
        ),
        cta_style=(
            "Ask a question that forces a side: 'Am I the only one?' or "
            "'Is this just me or is this everyone?'."
        ),
        visual_style=(
            "Cinematic 9:16, shallow depth of field, soft natural lighting, "
            "muted desaturated palette, intimate handheld feel, real human subjects. "
            "Avoid stock-photo cleanliness."
        ),
        target_scene_count=10,
        information_density="low",
        literal_vs_symbolic="balanced",
        emotional_arc_template="intimacy → recognition → ache → quiet defiance",
    ),
    "tier_rank": FormatSpec(
        key="tier_rank",
        label="Tier-Rank Countdown",
        hook_style=(
            "Open with: 'Ranking the [N] [things] from worst to best — #1 will "
            "shock you.' Use Open Loop pattern: tease #1 in the hook. <= 12 words."
        ),
        structure=(
            "Beat 1 (hook): premise + tease #1.\n"
            "Beat 2-N (one scene per rank, descending): #5 → #4 → #3 → #2.\n"
            "Beat 6 (twist): #1 is unexpected (the controversial pick).\n"
            "Beat 7 (CTA): 'Disagree? Drop your #1 below.'"
        ),
        cta_style=(
            "Bait disagreement: 'Disagree? Drop your real #1 in the comments.'"
        ),
        visual_style=(
            "Bold 9:16 product/object shots on solid color backgrounds, "
            "dramatic studio lighting, high saturation, rim light. Each scene "
            "shows the ranked subject clearly with space for a big rank number overlay."
        ),
        target_scene_count=8,
        information_density="high",
        literal_vs_symbolic="literal",
        emotional_arc_template="curiosity → competitive anticipation → surprise at #1 → debate energy",
    ),
    "horror": FormatSpec(
        key="horror",
        label="Horror / Urban Legend",
        hook_style=(
            "Open with a whispered, unsettling statement of fact: "
            "'They never tell you what's behind…' or 'In [year], [N] people went missing from…' "
            "Use Open Loop. <= 12 words. Must create dread."
        ),
        structure=(
            "Beat 1 (hook, 1): unsettling statement.\n"
            "Beat 2 (setup, 1-2): location + normal life detail.\n"
            "Beat 3 (escalation, 3): clues + dread builds, short staccato lines.\n"
            "Beat 4 (twist at 70%, 1-2): the reveal — what was actually happening.\n"
            "Beat 5 (CTA, 1): unresolved hook for replay ('look closely at scene 3')."
        ),
        cta_style=(
            "Leave it unresolved. Ask viewers to rewatch and spot the clue: "
            "'Watch it again — did you see what was in the window at 0:08?'"
        ),
        visual_style=(
            "Dark cinematic 9:16, low-key lighting, deep shadows, teal-and-orange "
            "color grade, slight film grain, fog/mist, eerie environmental detail. "
            "Photoreal, no cartoon style."
        ),
        target_scene_count=8,         # fewer, longer scenes — let dread breathe
        scene_min_s=2.0,
        scene_max_s=4.0,
        information_density="low",
        literal_vs_symbolic="symbolic",
        emotional_arc_template="unease → creeping dread → wrongness → reveal → lingering chill",
    ),
    "transformation": FormatSpec(
        key="transformation",
        label="Transformation / Before-After",
        hook_style=(
            "Open with the END state and tease the start: 'I built this in 7 days "
            "with $0 — here's the before.' <= 12 words. Promise a satisfying reveal."
        ),
        structure=(
            "Beat 1 (hook + after-tease, 1).\n"
            "Beat 2 (the BEFORE, 2): show the rough starting point.\n"
            "Beat 3 (the process, 4-5): one step per scene, fast cuts.\n"
            "Beat 4 (the AFTER reveal, 1-2): big payoff shot.\n"
            "Beat 5 (CTA, 1): 'Want the full breakdown? Comment HOW.'"
        ),
        cta_style=(
            "Comment-keyword bait: 'Comment HOW and I'll send you the steps.'"
        ),
        visual_style=(
            "Bright 9:16, high contrast, clean composition, satisfying symmetry, "
            "process shots from above (overhead), reveal shots front-on."
        ),
        target_scene_count=9,
        information_density="medium",
        literal_vs_symbolic="literal",
        emotional_arc_template="skepticism → progress satisfaction → anticipation → payoff awe",
    ),
    "hot_take": FormatSpec(
        key="hot_take",
        label="Hot Take / Contrarian Opinion",
        hook_style=(
            "Open with a bold contrarian claim that violates conventional wisdom: "
            "'[Common belief] is wrong, and here's why' or "
            "'Stop [doing X]. It's making you [bad outcome].' <= 12 words. "
            "Must feel like a punch in the face."
        ),
        structure=(
            "Beat 1 (hook, 1): contrarian claim.\n"
            "Beat 2 (concession, 1): 'I know how this sounds, but…'\n"
            "Beat 3 (evidence stack, 4-5): 3 specific reasons / examples, one per scene.\n"
            "Beat 4 (twist at 60%, 1-2): the deeper insight nobody sees.\n"
            "Beat 5 (CTA, 1): 'Agree or fight me in the comments?'"
        ),
        cta_style=(
            "Bait debate: 'Agree, or am I wrong? Fight me in the comments.'"
        ),
        visual_style=(
            "Cinematic 9:16, dramatic lighting, high contrast, slightly desaturated, "
            "real-world photoreal subjects matching each example. Avoid stock cleanliness."
        ),
        target_scene_count=12,
        information_density="high",
        literal_vs_symbolic="balanced",
        emotional_arc_template="provocation → resistance → mounting evidence → realization → defiant CTA",
    ),
}


DEFAULT_FORMAT = "hot_take"


def get(name: str | None) -> FormatSpec:
    if not name:
        return FORMATS[DEFAULT_FORMAT]
    key = name.lower().replace("-", "_").strip()
    return FORMATS.get(key, FORMATS[DEFAULT_FORMAT])


def list_keys() -> list[str]:
    return list(FORMATS.keys())
