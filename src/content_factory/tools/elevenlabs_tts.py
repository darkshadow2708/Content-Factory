"""ElevenLabs TTS — synthesize narration and return mp3 + char-level timings.

Char-level timings let us emit ASS subtitles that are tightly synced to the
voiceover, which is critical for short-form retention.
"""
from __future__ import annotations

import json
import wave
from dataclasses import dataclass
from pathlib import Path

from ..config import settings
from ..utils.logging import get_logger

log = get_logger(__name__)


@dataclass
class TtsResult:
    audio_path: Path
    duration_s: float
    # Aligned char timings: list of {char, start_s, end_s}
    char_timings: list[dict]


def _mp3_duration_seconds(path: Path) -> float:
    try:
        from mutagen.mp3 import MP3  # type: ignore

        return float(MP3(path).info.length)
    except Exception:
        # Fallback: estimate from words at 165 wpm
        return 0.0


def synthesize(text: str, out_path: Path, voice_id: str | None = None) -> TtsResult:
    voice_id = voice_id or settings.elevenlabs_voice_id
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if settings.dry_run or not settings.elevenlabs_api_key:
        log.warning("[tts] dry-run / no ELEVENLABS_API_KEY → writing 1s silent wav as stub")
        wav = out_path.with_suffix(".wav")
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(44100)
            w.writeframes(b"\x00\x00" * 44100)
        # synthesize a fake even time distribution
        duration = max(2.0, len(text) / 15.0)  # ~15 chars/sec ≈ 165wpm
        per_char = duration / max(len(text), 1)
        timings = [
            {"char": ch, "start_s": i * per_char, "end_s": (i + 1) * per_char}
            for i, ch in enumerate(text)
        ]
        return TtsResult(audio_path=wav, duration_s=duration, char_timings=timings)

    from elevenlabs.client import ElevenLabs  # lazy import

    client = ElevenLabs(api_key=settings.elevenlabs_api_key)
    log.info("[tts] synthesizing %d chars with voice=%s", len(text), voice_id)

    resp = client.text_to_speech.convert_with_timestamps(
        voice_id=voice_id,
        model_id=settings.elevenlabs_model,
        text=text,
        output_format="mp3_44100_128",
    )

    # Audio is base64-encoded in `audio_base64`; alignment in `alignment`.
    import base64

    audio_bytes = base64.b64decode(resp.audio_base64)
    out_path.write_bytes(audio_bytes)

    align = resp.alignment  # has characters + character_start/end_times_seconds
    char_timings = []
    if align is not None:
        chars = align.characters or []
        starts = align.character_start_times_seconds or []
        ends = align.character_end_times_seconds or []
        for ch, s, e in zip(chars, starts, ends, strict=False):
            char_timings.append({"char": ch, "start_s": float(s), "end_s": float(e)})

    duration = char_timings[-1]["end_s"] if char_timings else _mp3_duration_seconds(out_path)
    log.info("[tts] done → %s (%.2fs)", out_path.name, duration)

    # Persist timings alongside mp3 for debugging
    (out_path.with_suffix(".timings.json")).write_text(json.dumps(char_timings))

    return TtsResult(audio_path=out_path, duration_s=duration, char_timings=char_timings)
