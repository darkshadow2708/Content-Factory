"""Centralized settings loaded from environment / .env.

Two-tier provider model:
    TIER=free  → Gemini + edge-tts + Pollinations.ai     (zero cost)
    TIER=paid  → Claude Opus + GPT-5.5 + ElevenLabs + DALL·E 3

Per-subsystem overrides (LLM_REASONING_PROVIDER, TTS_PROVIDER, IMAGE_PROVIDER, ...)
take precedence over TIER, so you can mix-and-match.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv

load_dotenv()

Tier = Literal["free", "paid", "copilot"]
LLMProvider = Literal["anthropic", "openai", "google", "copilot"]
TTSProvider = Literal["elevenlabs", "edge"]
ImageProvider = Literal["dalle", "pollinations", "none", "fal_flux"]


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _norm(v: str) -> str:
    return v.strip().lower()


@dataclass(frozen=True)
class Settings:
    # Tier
    tier: Tier = _norm(os.getenv("TIER", "free")) if _norm(os.getenv("TIER", "free")) in ("free", "paid", "copilot") else "free"  # type: ignore[assignment]

    # Per-subsystem overrides (empty string = use tier default)
    llm_reasoning_provider_override: str = _norm(os.getenv("LLM_REASONING_PROVIDER", ""))
    llm_fast_provider_override: str = _norm(os.getenv("LLM_FAST_PROVIDER", ""))
    tts_provider_override: str = _norm(os.getenv("TTS_PROVIDER", ""))
    image_provider_override: str = _norm(os.getenv("IMAGE_PROVIDER", ""))
    hero_image_provider_override: str = _norm(os.getenv("HERO_IMAGE_PROVIDER", ""))

    # LLMs
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    anthropic_model: str = os.getenv("ANTHROPIC_MODEL", "claude-opus-4-5-20250101")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-5.5")
    openai_image_model: str = os.getenv("OPENAI_IMAGE_MODEL", "dall-e-3")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", os.getenv("GOOGLE_API_KEY", ""))
    gemini_reasoning_model: str = os.getenv("GEMINI_REASONING_MODEL", "gemini-1.5-pro")
    gemini_fast_model: str = os.getenv("GEMINI_FAST_MODEL", "gemini-1.5-flash")

    # GitHub Copilot SDK (uses your Copilot subscription — no API keys)
    # Auth source priority: COPILOT_GITHUB_TOKEN > logged-in `copilot` CLI user
    copilot_github_token: str = os.getenv("COPILOT_GITHUB_TOKEN", "")
    copilot_reasoning_model: str = os.getenv("COPILOT_REASONING_MODEL", "claude-opus-4.7")
    copilot_fast_model: str = os.getenv("COPILOT_FAST_MODEL", "gpt-5-mini")
    copilot_reasoning_effort: str = os.getenv("COPILOT_REASONING_EFFORT", "")

    # Pollinations.ai (free image gen)
    pollinations_model: str = os.getenv("POLLINATIONS_MODEL", "flux-realism")

    # fal.ai (paid premium image gen — used for hero scenes)
    fal_api_key: str = os.getenv("FAL_KEY", os.getenv("FAL_API_KEY", ""))
    fal_image_model: str = os.getenv("FAL_IMAGE_MODEL", "fal-ai/flux-pro/v1.1-ultra")

    # TTS
    elevenlabs_api_key: str = os.getenv("ELEVENLABS_API_KEY", "")
    elevenlabs_voice_id: str = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")
    elevenlabs_model: str = os.getenv("ELEVENLABS_MODEL", "eleven_turbo_v2_5")
    edge_tts_voice: str = os.getenv("EDGE_TTS_VOICE", "en-US-AriaNeural")

    # Search & stock
    tavily_api_key: str = os.getenv("TAVILY_API_KEY", "")
    pexels_api_key: str = os.getenv("PEXELS_API_KEY", "")
    pixabay_api_key: str = os.getenv("PIXABAY_API_KEY", "")

    # Analytics
    youtube_api_key: str = os.getenv("YOUTUBE_API_KEY", "")
    ig_access_token: str = os.getenv("IG_ACCESS_TOKEN", "")
    ig_user_id: str = os.getenv("IG_USER_ID", "")

    # Pipeline
    target_duration_s: int = _int("TARGET_DURATION_S", 45)
    video_w: int = _int("VIDEO_W", 1080)
    video_h: int = _int("VIDEO_H", 1920)
    fps: int = _int("FPS", 30)
    bg_music_dir: str = os.getenv("BG_MUSIC_DIR", "")
    dry_run: bool = _bool("DRY_RUN", False)
    log_level: str = os.getenv("LOG_LEVEL", "INFO")

    # Paths
    project_root: Path = Path(__file__).resolve().parents[2]

    @property
    def runs_dir(self) -> Path:
        return self.project_root / "output" / "runs"

    # ─── Provider resolution (tier defaults + overrides) ────────────────────
    def llm_provider(self, role: Literal["reasoning", "fast"]) -> LLMProvider:
        override = (
            self.llm_reasoning_provider_override
            if role == "reasoning"
            else self.llm_fast_provider_override
        )
        if override in ("anthropic", "openai", "google", "copilot"):
            return override  # type: ignore[return-value]
        if self.tier == "copilot":
            return "copilot"
        if self.tier == "free":
            return "google"
        return "anthropic" if role == "reasoning" else "openai"

    def tts_provider(self) -> TTSProvider:
        if self.tts_provider_override in ("elevenlabs", "edge"):
            return self.tts_provider_override  # type: ignore[return-value]
        return "elevenlabs" if self.tier == "paid" else "edge"

    def image_provider(self) -> ImageProvider:
        if self.image_provider_override in ("dalle", "pollinations", "none", "fal_flux"):
            return self.image_provider_override  # type: ignore[return-value]
        if self.tier == "paid":
            return "dalle"
        return "pollinations"

    def hero_image_provider(self) -> ImageProvider:
        """Premium provider for `hero=True` scenes. Defaults to fal.ai if FAL key
        is configured, otherwise the regular image provider."""
        if self.hero_image_provider_override in ("dalle", "pollinations", "none", "fal_flux"):
            return self.hero_image_provider_override  # type: ignore[return-value]
        if self.fal_api_key:
            return "fal_flux"
        if self.openai_api_key and self.tier != "free":
            return "dalle"
        return self.image_provider()


settings = Settings()
