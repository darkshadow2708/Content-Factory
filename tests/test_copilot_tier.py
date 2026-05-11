"""Live integration test for the Copilot SDK adapter.

Skips automatically if the Copilot CLI binary or auth isn't available.
Hits real Copilot endpoints — counts toward your premium-request quota
(one tiny request per test).
"""
from __future__ import annotations

import os

import pytest
from langchain_core.messages import HumanMessage, SystemMessage


@pytest.fixture(autouse=True)
def _force_copilot_tier(monkeypatch):
    monkeypatch.setenv("TIER", "copilot")
    monkeypatch.setenv("COPILOT_FAST_MODEL", "gpt-5-mini")  # 0× multiplier
    monkeypatch.setenv("COPILOT_REASONING_MODEL", "gpt-5-mini")
    # Reload settings so env takes effect
    from importlib import reload

    from content_factory import config as cfg_mod
    reload(cfg_mod)
    from content_factory import llm as llm_mod
    reload(llm_mod)


def _copilot_available() -> bool:
    try:
        import copilot  # noqa: F401
    except Exception:
        return False
    # If the user has neither logged-in CLI session nor a token, skip
    if os.getenv("COPILOT_GITHUB_TOKEN"):
        return True
    home = os.path.expanduser("~/.copilot")
    return os.path.isdir(home)


@pytest.mark.skipif(not _copilot_available(), reason="Copilot SDK / auth not available")
def test_copilot_chat_llm_returns_text():
    from content_factory.llm import get_llm

    llm = get_llm("fast", temperature=0.0)
    resp = llm.invoke([
        SystemMessage(content="You are terse. Reply with exactly one word."),
        HumanMessage(content="Say the word 'pong'."),
    ])
    text = resp.content.strip().lower()
    assert "pong" in text, f"expected 'pong' in response, got: {resp.content!r}"
