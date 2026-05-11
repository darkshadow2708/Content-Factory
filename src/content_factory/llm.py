"""LLM client factory with tier-aware provider routing.

Two roles:
    - "reasoning" → script writer + fact checker (smarter, slower)
    - "fast"      → trend hunter + SEO + thumbnail prompt + analytics

Tier defaults:
    free    → Google Gemini (reasoning=gemini-1.5-pro, fast=gemini-1.5-flash)
    paid    → Anthropic Claude Opus 4.7 (reasoning) + OpenAI GPT-5.5 (fast)
    copilot → GitHub Copilot SDK (uses your Copilot subscription, no API keys).
              Defaults: reasoning=claude-opus-4.7, fast=gpt-5-mini

Override via env: LLM_REASONING_PROVIDER, LLM_FAST_PROVIDER ∈
    {anthropic, openai, google, copilot}.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from langchain_core.language_models import BaseChatModel

from .config import settings

Role = Literal["reasoning", "fast"]


@lru_cache(maxsize=8)
def get_llm(role: Role, temperature: float = 0.7) -> BaseChatModel:
    provider = settings.llm_provider(role)

    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        if not settings.anthropic_api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY missing. Set it, switch TIER=free|copilot, or set "
                f"LLM_{role.upper()}_PROVIDER to openai/google/copilot."
            )
        return ChatAnthropic(
            model=settings.anthropic_model,
            api_key=settings.anthropic_api_key,
            temperature=temperature,
            max_tokens=4096,
        )

    if provider == "openai":
        from langchain_openai import ChatOpenAI

        if not settings.openai_api_key:
            raise RuntimeError(
                "OPENAI_API_KEY missing. Set it, switch TIER=free|copilot, or set "
                f"LLM_{role.upper()}_PROVIDER to anthropic/google/copilot."
            )
        return ChatOpenAI(
            model=settings.openai_model,
            api_key=settings.openai_api_key,
            temperature=temperature,
        )

    if provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI

        if not settings.gemini_api_key:
            raise RuntimeError(
                "GEMINI_API_KEY missing. Get a free key at https://aistudio.google.com/apikey"
            )
        model = (
            settings.gemini_reasoning_model if role == "reasoning" else settings.gemini_fast_model
        )
        return ChatGoogleGenerativeAI(
            model=model,
            google_api_key=settings.gemini_api_key,
            temperature=temperature,
        )

    if provider == "copilot":
        # GitHub Copilot SDK — uses your Copilot subscription (no API keys).
        from .llm_copilot import CopilotChatLLM

        model = (
            settings.copilot_reasoning_model
            if role == "reasoning"
            else settings.copilot_fast_model
        )
        # Accept reasoning_effort if configured AND it's the reasoning role
        effort = settings.copilot_reasoning_effort if role == "reasoning" else None
        return CopilotChatLLM(  # type: ignore[return-value]
            model=model,
            temperature=temperature,
            reasoning_effort=effort or None,
        )

    raise ValueError(f"Unknown provider: {provider}")
