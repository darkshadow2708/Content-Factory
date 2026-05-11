"""Video Editor Agent — deterministic ffmpeg pipeline.

For each scene:
  1. Pick visual based on Scene.visual_kind:
       ai_image     → DALL·E 3
       stock_video  → Pexels/Pixabay video
       stock_photo  → Pexels/Pixabay photo
     With graceful fallback ai_image → stock_video → stock_photo.
  2. Compute per-scene duration from voiceover timing (char-aligned).
  3. Snap scene boundaries to bg-music beats (if librosa + music available).
  4. Compose final 9:16 mp4 with karaoke captions, hook overlay, SFX whooshes
     on each cut, and ducked bg music.
"""
from __future__ import annotations

from pathlib import Path

from ..state import CaptionCue, FactoryState, Scene, Visual
from ..tools.ai_image import generate as ai_generate
from ..tools.audio_beats import beat_times, snap_durations_to_beats
from ..tools.ffmpeg_compose import compose
from ..tools.music import pick_track
from ..tools.sfx import pick_sfx_per_cut
from ..tools.stock_media import fetch_photo, fetch_video
from ..utils.logging import get_logger

log = get_logger(__name__)


def _pick_visual(scene: Scene, run_dir: Path) -> Visual:
    images_dir = run_dir / "images"
    broll_dir = run_dir / "broll"
    kind = scene.visual_kind
    # Prefer the Visual-Director cinematic prompt when present
    prompt = scene.cinematic_prompt or scene.visual_prompt

    chain = {
        "ai_image": ["ai_image", "stock_video", "stock_photo"],
        "stock_video": ["stock_video", "ai_image", "stock_photo"],
        "stock_photo": ["stock_photo", "stock_video", "ai_image"],
    }.get(kind, ["ai_image", "stock_video", "stock_photo"])

    for k in chain:
        try:
            if k == "ai_image":
                p = ai_generate(
                    prompt,
                    images_dir / f"scene_{scene.index:02d}.png",
                    hero=scene.hero,
                )
                src = "ai:hero" if scene.hero else "ai:default"
                return Visual(scene_index=scene.index, kind="ai_image", path=str(p), source=src)
            if k == "stock_video":
                p = fetch_video(scene.b_roll_query, broll_dir, scene.index)
                if p:
                    return Visual(scene_index=scene.index, kind="stock_video", path=str(p), source="pexels|pixabay")
            if k == "stock_photo":
                p = fetch_photo(scene.b_roll_query, broll_dir, scene.index)
                if p:
                    return Visual(scene_index=scene.index, kind="stock_photo", path=str(p), source="pexels|pixabay")
        except Exception as e:
            log.warning("[editor] fallback after %s failed: %s", k, e)

    p = ai_generate(prompt, images_dir / f"scene_{scene.index:02d}.png", hero=scene.hero)
    return Visual(scene_index=scene.index, kind="ai_image", path=str(p), source="ai:fallback")


def _strip_emph(s: str) -> str:
    # Match Script._strip_emphasis without importing the model
    import re
    return re.sub(r"\*\*(.+?)\*\*", r"\1", s)


def _scene_durations_from_captions(
    cues: list[CaptionCue], hook_chars: int, scene_char_lens: list[int], total_duration: float
) -> list[float]:
    """Map char-level VO timing to per-scene durations.

    Narration order: hook + scene_0 + scene_1 + ... + cta
    We allocate VO time proportionally to each scene's char count, plus we
    fold the hook into scene 0 and the CTA into the last scene so visuals
    line up with what's being said.
    """
    n = len(scene_char_lens)
    if n == 0 or total_duration <= 0:
        return [3.0] * max(n, 1)

    weights = scene_char_lens.copy()
    weights[0] += hook_chars
    total_w = sum(weights) or 1
    durations = [total_duration * (w / total_w) for w in weights]
    return durations


def _cut_times(durations: list[float]) -> list[float]:
    """Cumulative scene-end times — one per cut (excluding the final end)."""
    out: list[float] = []
    cum = 0.0
    for d in durations[:-1]:
        cum += d
        out.append(cum)
    return out


def run(state: FactoryState) -> FactoryState:
    script = state["script"]
    run_dir: Path = state["output_dir"]
    log.info("[editor] composing %d scenes", len(script.scenes))

    visuals = [_pick_visual(s, run_dir) for s in script.scenes]

    # Use clean (no-asterisk) char counts so duration weighting matches the
    # actual spoken text the TTS engine produced.
    scene_char_lens = [len(_strip_emph(s.narration)) for s in script.scenes]
    durations = _scene_durations_from_captions(
        state.get("captions", []),
        hook_chars=len(_strip_emph(script.hook)),
        scene_char_lens=scene_char_lens,
        total_duration=state.get("voiceover_duration_s", 0.0),
    )

    bg = pick_track()
    if bg is not None:
        beats = beat_times(bg)
        if beats:
            snapped = snap_durations_to_beats(durations, beats, tolerance_s=0.30)
            log.info(
                "[editor] beat-snapped durations: orig=%s → snap=%s",
                [f"{d:.2f}" for d in durations],
                [f"{d:.2f}" for d in snapped],
            )
            durations = snapped

    cuts = _cut_times(durations)
    sfx = pick_sfx_per_cut(len(cuts), seed=hash(script.hook) & 0xFFFF)

    final = run_dir / "final.mp4"
    compose(
        visuals=visuals,
        scene_durations=durations,
        voiceover=state["voiceover_path"],
        captions=state.get("captions", []),
        out_path=final,
        bg_music=bg,
        hook=script.hook,
        sfx_cuts=list(zip(cuts, sfx)) if sfx else None,
    )
    log.info("[editor] final → %s", final)
    return {"visuals": visuals, "final_video_path": final}

