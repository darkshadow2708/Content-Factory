"""Per-run filesystem layout helpers."""
from __future__ import annotations

import uuid
from pathlib import Path

from ..config import settings


def new_run_id() -> str:
    return uuid.uuid4().hex[:12]


def run_dir(run_id: str) -> Path:
    p = settings.runs_dir / run_id
    (p / "images").mkdir(parents=True, exist_ok=True)
    (p / "broll").mkdir(parents=True, exist_ok=True)
    return p


def ensure_dir(p: Path) -> Path:
    p.mkdir(parents=True, exist_ok=True)
    return p
