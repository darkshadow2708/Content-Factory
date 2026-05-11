"""LangChain-compatible adapter for the GitHub Copilot SDK.

Wraps the async `copilot.CopilotClient` as a sync `invoke(messages)` interface
that returns an object with a `.content` string — matching the duck-typed
contract our agents already use against `langchain_*` chat models.

Auth: by default uses the user's logged-in Copilot CLI session
      (~/.copilot/...). No API keys required. Set COPILOT_GITHUB_TOKEN in
      .env to override.

Each `invoke()` call:
  1. Lazily starts (and caches) a single CopilotClient + its CLI subprocess.
  2. Creates a fresh ephemeral session with the configured model and a
     `replace`-mode system message built from any SystemMessages.
  3. Sends the concatenated user/assistant text and waits for SessionIdle.
  4. Returns the final assistant text.

A long-lived background asyncio loop bridges sync→async so each agent's
existing `llm.invoke([...])` call works unchanged.
"""
from __future__ import annotations

import asyncio
import atexit
import threading
from dataclasses import dataclass
from typing import Iterable, Optional

from langchain_core.messages import BaseMessage, SystemMessage

from .config import settings
from .utils.logging import get_logger

log = get_logger(__name__)


@dataclass
class _Response:
    """Minimal duck-type matching `BaseMessage` (only `.content` is read)."""
    content: str


# ─── Background event loop (sync→async bridge) ─────────────────────────────
_BG_LOOP: Optional[asyncio.AbstractEventLoop] = None
_BG_THREAD: Optional[threading.Thread] = None
_BG_LOCK = threading.Lock()


def _get_bg_loop() -> asyncio.AbstractEventLoop:
    global _BG_LOOP, _BG_THREAD
    with _BG_LOCK:
        if _BG_LOOP is not None and _BG_LOOP.is_running():
            return _BG_LOOP
        loop = asyncio.new_event_loop()
        thread = threading.Thread(
            target=loop.run_forever, name="copilot-sdk-loop", daemon=True
        )
        thread.start()
        _BG_LOOP = loop
        _BG_THREAD = thread
        return loop


def _run(coro):
    loop = _get_bg_loop()
    fut = asyncio.run_coroutine_threadsafe(coro, loop)
    return fut.result()


# ─── Cached CopilotClient (one CLI subprocess per process) ────────────────
_CLIENT = None
_CLIENT_LOCK = threading.Lock()


async def _ensure_client():
    """Lazily start a single shared CopilotClient."""
    global _CLIENT
    from copilot import CopilotClient, SubprocessConfig

    if _CLIENT is not None:
        return _CLIENT

    cfg_kwargs = {}
    if settings.copilot_github_token:
        cfg_kwargs["github_token"] = settings.copilot_github_token
    config = SubprocessConfig(**cfg_kwargs) if cfg_kwargs else None

    client = CopilotClient(config) if config else CopilotClient()
    await client.start()
    _CLIENT = client
    log.info("[copilot] CLI subprocess started (auth: %s)",
             "github_token" if settings.copilot_github_token else "logged-in user")
    return client


@atexit.register
def _shutdown_client():
    global _CLIENT
    if _CLIENT is None:
        return
    try:
        _run(_CLIENT.stop())
    except Exception:
        pass
    _CLIENT = None


# ─── Adapter ──────────────────────────────────────────────────────────────
class CopilotChatLLM:
    """Sync, LangChain-compatible chat model backed by GitHub Copilot SDK.

    Note: Copilot's SDK does not expose a `temperature` knob. The constructor
    accepts it for API parity with langchain chat models, but it is ignored.
    Reasoning depth is instead controlled via `reasoning_effort` for models
    that support it.
    """

    def __init__(
        self,
        model: str,
        temperature: float = 0.7,
        reasoning_effort: Optional[str] = None,
    ) -> None:
        self.model = model
        self.temperature = temperature  # accepted, unused (Copilot picks)
        self.reasoning_effort = reasoning_effort

    def invoke(self, messages: Iterable[BaseMessage]) -> _Response:
        msgs = list(messages)
        system_parts = [str(m.content) for m in msgs if isinstance(m, SystemMessage)]
        user_parts = [str(m.content) for m in msgs if not isinstance(m, SystemMessage)]
        system_text = "\n\n".join(system_parts).strip() or None
        user_text = "\n\n".join(user_parts).strip()
        return _Response(content=_run(self._async_invoke(system_text, user_text)))

    async def _async_invoke(self, system_text: Optional[str], user_text: str) -> str:
        from copilot.generated.session_events import (
            AssistantMessageData,
            SessionErrorData,
            SessionIdleData,
        )
        from copilot.session import PermissionHandler

        client = await _ensure_client()

        session_kwargs: dict = {
            "model": self.model,
            "on_permission_request": PermissionHandler.approve_all,
        }
        if system_text:
            session_kwargs["system_message"] = {
                "mode": "replace",
                "content": system_text,
            }
        if self.reasoning_effort:
            session_kwargs["reasoning_effort"] = self.reasoning_effort

        async with await client.create_session(**session_kwargs) as session:
            done = asyncio.Event()
            messages: list[str] = []
            errors: list[str] = []

            def on_event(event):
                data = event.data
                if isinstance(data, AssistantMessageData):
                    if data.content:
                        messages.append(data.content)
                elif isinstance(data, SessionErrorData):
                    errors.append(getattr(data, "message", "") or repr(data))
                    done.set()
                elif isinstance(data, SessionIdleData):
                    done.set()

            session.on(on_event)
            await session.send(user_text)
            await done.wait()

            if errors and not messages:
                raise RuntimeError(f"Copilot session error: {errors[0]}")

            # Last assistant message is the final answer
            return messages[-1] if messages else ""
