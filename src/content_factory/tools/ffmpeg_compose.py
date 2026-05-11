"""FFmpeg-based video composer.

Builds a 9:16 1080×1920 video from per-scene visuals (image or video),
overlays burn-in captions from a generated ASS subtitle file (when libass
is available — otherwise gracefully falls back to no burn-in and only emits
the SRT file the caller can upload manually), mixes the ElevenLabs voiceover,
and optionally ducks a background music track.
"""
from __future__ import annotations

import shutil
import subprocess
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path

from ..config import settings
from ..state import CaptionCue, Visual
from ..utils.logging import get_logger

log = get_logger(__name__)


@lru_cache(maxsize=1)
def _ffmpeg_bin() -> str:
    """Prefer project-local libass-enabled ffmpeg; fall back to system ffmpeg."""
    local = settings.project_root / ".bin" / "ffmpeg"
    if local.exists() and local.is_file():
        return str(local)
    return shutil.which("ffmpeg") or "ffmpeg"


@lru_cache(maxsize=1)
def _ffprobe_bin() -> str:
    local = settings.project_root / ".bin" / "ffprobe"
    if local.exists() and local.is_file():
        return str(local)
    return shutil.which("ffprobe") or "ffprobe"


@lru_cache(maxsize=1)
def _has_subtitles_filter() -> bool:
    """Detect whether the chosen ffmpeg was built with libass / subtitles filter."""
    ffbin = _ffmpeg_bin()
    try:
        out = subprocess.run(
            [ffbin, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=10
        ).stdout
    except Exception:
        return False
    return any(name in out for name in (" subtitles ", " ass "))


# ─── ASS subtitle generation ────────────────────────────────────────────────
# Big, bold, TikTok-style karaoke captions: 1-2 words per cue, pop-in scale,
# emphasized words flash yellow.
_ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
ScaledBorderAndShadow: yes
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Impact,108,&H00FFFFFF,&H0000FFFF,&H00000000,&HA0000000,1,0,0,0,100,100,2,0,1,9,5,2,60,60,720,1
Style: Pop,Impact,118,&H0000F0FF,&H0000FFFF,&H00000000,&HA0000000,1,0,0,0,100,100,2,0,1,9,5,2,60,60,720,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

# Per-cue ASS override: pop-in scale animation for engagement (TikTok karaoke).
_CUE_OVERRIDE = r"{\fad(50,50)\t(0,120,\fscx118\fscy118)\t(120,200,\fscx100\fscy100)}"
# Stronger pop for emphasized words.
_EMPH_OVERRIDE = r"{\fad(40,60)\t(0,140,\fscx135\fscy135)\t(140,260,\fscx108\fscy108)}"


def _fmt_ts(s: float) -> str:
    h = int(s // 3600)
    m = int((s % 3600) // 60)
    sec = s - h * 3600 - m * 60
    return f"{h:01d}:{m:02d}:{sec:05.2f}"


def _fmt_srt_ts(s: float) -> str:
    h = int(s // 3600)
    m = int((s % 3600) // 60)
    sec = s - h * 3600 - m * 60
    ms = int((sec - int(sec)) * 1000)
    return f"{h:02d}:{m:02d}:{int(sec):02d},{ms:03d}"


def write_srt(cues: Sequence[CaptionCue], out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    blocks = []
    for i, c in enumerate(cues, start=1):
        blocks.append(f"{i}\n{_fmt_srt_ts(c.start_s)} --> {_fmt_srt_ts(c.end_s)}\n{c.text}\n")
    out.write_text("\n".join(blocks))
    return out


def _ass_escape(text: str) -> str:
    """Escape text for an ASS Dialogue Text field.

    ASS interprets `{...}` as override blocks and `\\` as control. Commas
    inside the Text field do NOT need escaping (the format is comma-separated
    only up to the Text field, which is the remainder of the line).
    """
    return (
        text.replace("\\", r"\\")
            .replace("{", r"\{")
            .replace("}", r"\}")
            .replace("\n", r"\N")
    )


def write_ass(cues: Sequence[CaptionCue], out: Path, w: int, h: int) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = [_ASS_HEADER.format(w=w, h=h)]
    for c in cues:
        text = _ass_escape(c.text.upper())
        if getattr(c, "emphasis", False):
            style = "Pop"
            override = _EMPH_OVERRIDE
        else:
            style = "Default"
            override = _CUE_OVERRIDE
        body = f"{override}{text}"
        lines.append(f"Dialogue: 0,{_fmt_ts(c.start_s)},{_fmt_ts(c.end_s)},{style},,0,0,0,,{body}")
    out.write_text("\n".join(lines))
    return out


# ─── Per-scene clip preprocessing ───────────────────────────────────────────
# Cinematic color grade applied after Ken Burns: lift contrast + saturation,
# subtle vignette for focus.
_GRADE = "eq=contrast=1.10:saturation=1.30:gamma=0.96,vignette=PI/5"


def _scene_clip(visual: Visual, duration: float, idx: int, work_dir: Path) -> Path:
    """Normalize a visual to a 1080x1920 mp4 of `duration` seconds."""
    out = work_dir / f"scene_{idx:02d}.mp4"
    src = Path(visual.path)
    w, h, fps = settings.video_w, settings.video_h, settings.fps
    frames = max(1, int(duration * fps))

    if visual.kind in {"ai_image", "stock_photo"}:
        # Stronger Ken Burns: alternate zoom-in / zoom-out and pan across scenes
        # so consecutive shots feel different.
        if idx % 3 == 0:
            # zoom in, slight pan right
            z = "min(zoom+0.0030,1.35)"
            x = "iw/2-(iw/zoom/2)+(in/{f})*60".format(f=frames)
            y = "ih/2-(ih/zoom/2)"
        elif idx % 3 == 1:
            # zoom out from 1.30 → 1.05, slight pan left
            z = "max(1.05,if(eq(in,0),1.30,zoom-0.0028))"
            x = "iw/2-(iw/zoom/2)-(in/{f})*60".format(f=frames)
            y = "ih/2-(ih/zoom/2)"
        else:
            # zoom in, drift down
            z = "min(zoom+0.0025,1.30)"
            x = "iw/2-(iw/zoom/2)"
            y = "ih/2-(ih/zoom/2)+(in/{f})*40".format(f=frames)

        zp = (
            f"scale=8000:-1,zoompan=z='{z}':d={frames}:"
            f"x='{x}':y='{y}':s={w}x{h}:fps={fps}"
        )
        vf = f"{zp},{_GRADE},format=yuv420p"
        cmd = [
            _ffmpeg_bin(), "-y", "-loop", "1", "-i", str(src),
            "-t", f"{duration:.3f}",
            "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-r", str(fps),
            str(out),
        ]
    else:  # stock_video
        vf = (
            f"scale={w}:{h}:force_original_aspect_ratio=increase,"
            f"crop={w}:{h},fps={fps},{_GRADE},format=yuv420p"
        )
        cmd = [
            _ffmpeg_bin(), "-y", "-i", str(src),
            "-t", f"{duration:.3f}",
            "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-an",
            str(out),
        ]
    _run(cmd)
    return out


def _run(cmd: list[str]) -> None:
    log.debug("[ffmpeg] %s", " ".join(cmd))
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        log.error("ffmpeg failed: %s", res.stderr[-2000:])
        raise RuntimeError(f"ffmpeg failed (exit {res.returncode})")


def _concat(clips: Sequence[Path], out: Path) -> Path:
    listf = out.with_suffix(".concat.txt")
    listf.write_text("\n".join(f"file '{c.resolve()}'" for c in clips))
    _run([_ffmpeg_bin(), "-y", "-f", "concat", "-safe", "0", "-i", str(listf), "-c", "copy", str(out)])
    return out


def _ass_path_arg(p: Path) -> str:
    """Escape an ASS file path for use inside the ffmpeg subtitles= filter."""
    s = str(p)
    for ch, esc in (("\\", "\\\\"), ("'", "\\'"), (":", "\\:"), (",", "\\,")):
        s = s.replace(ch, esc)
    return f"'{s}'"


def _drawtext_escape(text: str) -> str:
    # Escape characters that have meaning in the drawtext filter expression.
    return (
        text.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\u2019")
        .replace("%", "\\%")
    )


# ─── Public API ─────────────────────────────────────────────────────────────
def compose(
    *,
    visuals: Sequence[Visual],
    scene_durations: Sequence[float],
    voiceover: Path,
    captions: Sequence[CaptionCue],
    out_path: Path,
    bg_music: Path | None = None,
    hook: str | None = None,
    sfx_cuts: Sequence[tuple[float, Path]] | None = None,
) -> Path:
    work = out_path.parent / "_work"
    work.mkdir(parents=True, exist_ok=True)
    w, h = settings.video_w, settings.video_h

    # 1. per-scene normalized clips
    clips = [
        _scene_clip(v, d, i, work) for i, (v, d) in enumerate(zip(visuals, scene_durations, strict=False))
    ]
    silent = work / "silent.mp4"
    _concat(clips, silent)

    # 2. captions: always write an SRT next to final.mp4 (manual upload backup)
    srt = out_path.with_suffix(".srt")
    write_srt(captions, srt)

    burn_in = _has_subtitles_filter() and len(captions) > 0
    if burn_in:
        ass = write_ass(captions, work / "captions.ass", w, h)
        ass_arg = _ass_path_arg(ass)
    else:
        log.warning(
            "[ffmpeg] subtitles filter unavailable (libass) — burn-in disabled. "
            "SRT file written for manual upload: %s",
            srt.name,
        )

    # 3. assemble audio inputs and filter graph
    inputs: list[str] = ["-i", str(silent), "-i", str(voiceover)]
    next_idx = 2
    bg_idx: int | None = None
    if bg_music and bg_music.exists():
        inputs += ["-i", str(bg_music)]
        bg_idx = next_idx
        next_idx += 1
    sfx_idx_list: list[tuple[int, float, Path]] = []  # (input_idx, cut_time_ms, path)
    if sfx_cuts:
        for cut_t, sfx_path in sfx_cuts:
            inputs += ["-i", str(sfx_path)]
            sfx_idx_list.append((next_idx, cut_t, sfx_path))
            next_idx += 1

    af_parts: list[str] = [
        "[1:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,volume=1.05[vo]"
    ]
    mix_inputs: list[str] = ["[vo]"]
    if bg_idx is not None:
        af_parts.append(
            f"[{bg_idx}:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,volume=0.16[bg]"
        )
        # Sidechain duck the bg under VO first, then we'll mix in SFX on top.
        af_parts.append("[vo][bg]sidechaincompress=threshold=0.04:ratio=10:attack=5:release=300[voducked]")
        mix_inputs = ["[voducked]"]
    for in_idx, cut_t, _ in sfx_idx_list:
        delay_ms = max(0, int(cut_t * 1000) - 80)  # fire SFX ~80ms BEFORE the cut
        label = f"sfx{in_idx}"
        af_parts.append(
            f"[{in_idx}:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
            f"volume=0.55,adelay={delay_ms}|{delay_ms}[{label}]"
        )
        mix_inputs.append(f"[{label}]")
    if len(mix_inputs) > 1:
        af_parts.append(
            "".join(mix_inputs) + f"amix=inputs={len(mix_inputs)}:duration=first:dropout_transition=0[mix]"
        )
        a_map = "[mix]"
    else:
        # Only the voiceover (or voducked) — alias to a final label
        a_map = mix_inputs[0]

    audio_filter = ";".join(af_parts)

    # 4. video filter chain: optional hook overlay → optional burn-in subs.
    v_chain: list[str] = []
    if hook:
        hook_text = _drawtext_escape(hook.upper())
        v_chain.append(
            "drawtext="
            "fontfile=/System/Library/Fonts/Supplemental/Impact.ttf:"
            f"text='{hook_text}':"
            "fontcolor=white:fontsize=120:borderw=10:bordercolor=black:"
            "x=(w-text_w)/2:y=h*0.18:line_spacing=8:"
            "box=1:boxcolor=black@0.35:boxborderw=24:"
            "enable='between(t,0,2.2)':"
            "alpha='if(lt(t,0.25),t/0.25,if(gt(t,1.95),max(0,(2.2-t)/0.25),1))'"
        )
    if burn_in:
        v_chain.append(f"subtitles={ass_arg}")
    if not v_chain:
        video_filter = "[0:v]copy[v]"
    else:
        video_filter = "[0:v]" + ",".join(v_chain) + "[v]"

    cmd = [
        _ffmpeg_bin(), "-y",
        *inputs,
        "-filter_complex",
        f"{video_filter};{audio_filter}",
        "-map", "[v]", "-map", a_map,
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",
        str(out_path),
    ]
    _run(cmd)
    log.info("[ffmpeg] wrote %s", out_path)
    return out_path
