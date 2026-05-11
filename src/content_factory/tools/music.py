"""Background music picker — randomly selects an mp3 from BG_MUSIC_DIR if configured."""
from __future__ import annotations

import random
from pathlib import Path

from ..config import settings


def _candidate_dirs() -> list[Path]:
    dirs: list[Path] = []
    if settings.bg_music_dir:
        dirs.append(Path(settings.bg_music_dir))
    dirs.append(settings.project_root / "assets" / "music")
    return dirs


def pick_track() -> Path | None:
    for d in _candidate_dirs():
        if not d.exists():
            continue
        candidates = [*d.glob("*.mp3"), *d.glob("*.wav"), *d.glob("*.m4a")]
        if candidates:
            return random.choice(candidates)
    return None
