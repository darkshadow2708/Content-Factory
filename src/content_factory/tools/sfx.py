"""SFX picker + ffmpeg mix helper.

Bundles a set of free whoosh / impact stings under ``assets/sfx/``. The video
editor mixes one onto every scene cut to add perceived production value
(the trick top creators use on every Reel).
"""
from __future__ import annotations

import random
from pathlib import Path

from ..config import settings


def _sfx_dir() -> Path:
    return settings.project_root / "assets" / "sfx"


def whooshes() -> list[Path]:
    d = _sfx_dir()
    if not d.exists():
        return []
    return sorted(p for p in d.glob("*.mp3") if p.stem.lower().startswith("whoosh"))


def impacts() -> list[Path]:
    d = _sfx_dir()
    if not d.exists():
        return []
    return sorted(p for p in d.glob("*.mp3") if p.stem.lower().startswith("impact"))


def pick_sfx_per_cut(n_cuts: int, seed: int | None = None) -> list[Path]:
    """Pick one SFX file per cut, alternating whooshes with occasional impacts."""
    rng = random.Random(seed)
    pool_w = whooshes()
    pool_i = impacts()
    if not pool_w and not pool_i:
        return []
    picks: list[Path] = []
    for i in range(n_cuts):
        # Every 4th cut uses an impact for variety; rest are whooshes
        pool = pool_i if (i and i % 4 == 0 and pool_i) else (pool_w or pool_i)
        picks.append(rng.choice(pool))
    return picks
