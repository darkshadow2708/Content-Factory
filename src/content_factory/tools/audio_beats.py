"""Beat detection — snaps scene boundaries to nearest beat in the bg music.

Uses librosa if installed; otherwise no-op (returns the original durations).
We only nudge a boundary by up to ±tolerance seconds so narration sync
doesn't drift.
"""
from __future__ import annotations

from pathlib import Path

from ..utils.logging import get_logger

log = get_logger(__name__)


def beat_times(audio_path: Path) -> list[float] | None:
    """Return beat onset times in seconds, or None if librosa unavailable."""
    try:
        import librosa  # type: ignore
    except Exception:
        log.debug("[beats] librosa not installed — skipping beat-sync")
        return None
    try:
        y, sr = librosa.load(str(audio_path), sr=None, mono=True)
        tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
        # tempo is sometimes returned as a 0-d ndarray, sometimes a 1-element array.
        try:
            tempo_val = float(tempo)
        except (TypeError, ValueError):
            tempo_val = float(getattr(tempo, "item", lambda: tempo[0])())
        times = librosa.frames_to_time(beats, sr=sr).tolist()
        log.info("[beats] %s: tempo=%.1f BPM, %d beats", audio_path.name, tempo_val, len(times))
        return times
    except Exception as e:
        log.warning("[beats] detection failed: %s", e)
        return None


def snap_durations_to_beats(
    durations: list[float],
    beats: list[float] | None,
    tolerance_s: float = 0.25,
) -> list[float]:
    """Adjust each scene boundary to the nearest beat within `tolerance_s`.

    Scene boundaries are cumulative sums. We only move a boundary if a beat
    lies within the tolerance window — otherwise we keep it.
    """
    if not beats or len(durations) < 2:
        return durations

    out = list(durations)
    cum = 0.0
    boundaries: list[float] = []
    for d in out[:-1]:
        cum += d
        boundaries.append(cum)

    # Snap each boundary independently
    new_boundaries: list[float] = []
    for b in boundaries:
        nearest = min(beats, key=lambda x: abs(x - b))
        if abs(nearest - b) <= tolerance_s:
            new_boundaries.append(nearest)
        else:
            new_boundaries.append(b)

    # Reconstruct durations from adjusted boundaries
    new_dur: list[float] = []
    prev = 0.0
    for nb in new_boundaries:
        new_dur.append(max(0.5, nb - prev))
        prev = nb
    # Last scene keeps its tail length
    new_dur.append(max(0.5, sum(out) - prev))
    return new_dur
