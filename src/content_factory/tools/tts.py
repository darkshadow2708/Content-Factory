"""TTS dispatcher — free vs paid voiceover provider.

Providers:
  - "elevenlabs" → premium quality, char-level timings native
  - "edge"       → Microsoft Edge voices, $0, no API key, decent quality

Both return a unified TtsResult with mp3 path + char-level timings (so the
caption builder works identically downstream).
"""
from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from pathlib import Path

from ..config import settings
from ..utils.logging import get_logger

log = get_logger(__name__)


@dataclass
class TtsResult:
    audio_path: Path
    duration_s: float
    char_timings: list[dict]  # [{char, start_s, end_s}, ...]


# ─── edge-tts (free) ────────────────────────────────────────────────────────
async def _edge_synthesize(text: str, out_path: Path, voice: str) -> TtsResult:
    import edge_tts  # lazy

    communicate = edge_tts.Communicate(text, voice)
    word_boundaries: list[dict] = []  # {offset_s, duration_s, text}
    with out_path.open("wb") as f:
        async for chunk in communicate.stream():
            t = chunk.get("type")
            if t == "audio":
                f.write(chunk["data"])
            elif t == "WordBoundary":
                word_boundaries.append(
                    {
                        "offset_s": chunk["offset"] / 1e7,  # 100ns ticks → seconds
                        "duration_s": chunk["duration"] / 1e7,
                        "text": chunk["text"],
                    }
                )

    # Expand word-level → char-level by linear interpolation within each word.
    # We walk the original `text` and align each word boundary to the first
    # matching unconsumed occurrence of `wb["text"]`.
    char_timings: list[dict] = []
    cursor = 0
    for wb in word_boundaries:
        idx = text.find(wb["text"], cursor)
        if idx == -1:
            continue
        # Emit any "gap" chars (whitespace/punctuation) at the previous timing
        gap = text[cursor:idx]
        last_t = char_timings[-1]["end_s"] if char_timings else wb["offset_s"]
        for ch in gap:
            char_timings.append({"char": ch, "start_s": last_t, "end_s": last_t})

        # Emit each char of the word linearly interpolated
        n = max(len(wb["text"]), 1)
        per = wb["duration_s"] / n
        for i, ch in enumerate(wb["text"]):
            s = wb["offset_s"] + i * per
            char_timings.append({"char": ch, "start_s": s, "end_s": s + per})
        cursor = idx + len(wb["text"])

    # Tail
    if cursor < len(text) and char_timings:
        tail_t = char_timings[-1]["end_s"]
        for ch in text[cursor:]:
            char_timings.append({"char": ch, "start_s": tail_t, "end_s": tail_t})

    duration = char_timings[-1]["end_s"] if char_timings else 0.0
    return TtsResult(audio_path=out_path, duration_s=duration, char_timings=char_timings)


def _edge_run(text: str, out_path: Path, voice: str) -> TtsResult:
    res = asyncio.run(_edge_synthesize(text, out_path, voice))

    # ── Hardening ─────────────────────────────────────────────────────────
    # edge-tts sometimes does not emit WordBoundary events (depending on
    # voice / network conditions). When that happens we end up with an empty
    # `char_timings` list and `duration_s == 0.0`, which downstream code in
    # the video editor interprets as "use 3s defaults", cutting the final
    # video to a fraction of the actual audio length.
    #
    # Always trust the actual MP3 duration read off disk, and synthesize
    # uniform char timings across it if needed. This guarantees the video
    # composer always sees realistic numbers.
    real_duration = _probe_audio_duration_s(out_path)
    if real_duration > 0 and (res.duration_s <= 0.5 or not res.char_timings):
        log.warning(
            "[tts] edge-tts produced no word boundaries — synthesizing uniform "
            "char timings over actual audio duration (%.2fs)",
            real_duration,
        )
        n = max(len(text), 1)
        per = real_duration / n
        timings = [
            {"char": ch, "start_s": i * per, "end_s": (i + 1) * per}
            for i, ch in enumerate(text)
        ]
        res = TtsResult(audio_path=out_path, duration_s=real_duration, char_timings=timings)
    elif real_duration > 0 and abs(res.duration_s - real_duration) > 1.0:
        # Word boundaries were emitted but disagree with mp3 length (>1s drift)
        # → trust the mp3, scale timings to match.
        log.warning(
            "[tts] timing drift: word-boundary=%.2fs, mp3=%.2fs — rescaling",
            res.duration_s,
            real_duration,
        )
        scale = real_duration / res.duration_s
        for ct in res.char_timings:
            ct["start_s"] *= scale
            ct["end_s"] *= scale
        res = TtsResult(audio_path=out_path, duration_s=real_duration, char_timings=res.char_timings)
    return res


def _probe_audio_duration_s(path: Path) -> float:
    """Read true audio duration from the file, no matter what TTS reported."""
    try:
        from mutagen import File as MutagenFile
        f = MutagenFile(str(path))
        if f is not None and f.info is not None:
            return float(f.info.length)
    except Exception as e:
        log.debug("[tts] mutagen probe failed: %s", e)
    # ffprobe fallback
    import shutil
    import subprocess
    from ..config import settings as _s
    _local_ffprobe = _s.project_root / ".bin" / "ffprobe"
    ffprobe = str(_local_ffprobe) if _local_ffprobe.exists() else shutil.which("ffprobe")
    if ffprobe:
        try:
            out = subprocess.run(
                [
                    ffprobe, "-v", "error", "-show_entries", "format=duration",
                    "-of", "default=nw=1:nk=1", str(path),
                ],
                capture_output=True, text=True, timeout=10,
            )
            return float(out.stdout.strip() or 0.0)
        except Exception:
            return 0.0
    return 0.0


# ─── ElevenLabs (paid) ──────────────────────────────────────────────────────
def _eleven_run(text: str, out_path: Path) -> TtsResult:
    from ..tools.elevenlabs_tts import synthesize as _eleven_synth  # type: ignore

    res = _eleven_synth(text, out_path)
    return TtsResult(audio_path=res.audio_path, duration_s=res.duration_s, char_timings=res.char_timings)


# ─── Dry-run stub ───────────────────────────────────────────────────────────
def _stub(text: str, out_path: Path) -> TtsResult:
    import wave

    wav = out_path.with_suffix(".wav")
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * 44100)
    duration = max(2.0, len(text) / 15.0)
    per = duration / max(len(text), 1)
    timings = [
        {"char": ch, "start_s": i * per, "end_s": (i + 1) * per} for i, ch in enumerate(text)
    ]
    return TtsResult(audio_path=wav, duration_s=duration, char_timings=timings)


# ─── Public API ─────────────────────────────────────────────────────────────
def synthesize(text: str, out_path: Path) -> TtsResult:
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if settings.dry_run:
        log.warning("[tts] dry-run → silent stub")
        return _stub(text, out_path)

    provider = settings.tts_provider()
    log.info("[tts] provider=%s, %d chars", provider, len(text))

    # Strip emoji/markdown that some TTS engines mispronounce
    clean = re.sub(r"[\u2700-\u27bf\U0001f300-\U0001faff]", "", text).strip()

    if provider == "edge":
        return _edge_run(clean, out_path, settings.edge_tts_voice)

    if provider == "elevenlabs":
        if not settings.elevenlabs_api_key:
            log.warning("[tts] elevenlabs selected but no key — falling back to edge-tts")
            return _edge_run(clean, out_path, settings.edge_tts_voice)
        return _eleven_run(clean, out_path)

    raise ValueError(f"Unknown TTS provider: {provider}")
