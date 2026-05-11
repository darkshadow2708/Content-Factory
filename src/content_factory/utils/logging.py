"""Rich-powered logger."""
from __future__ import annotations

import logging

from rich.logging import RichHandler

from ..config import settings

_configured = False


def get_logger(name: str) -> logging.Logger:
    global _configured
    if not _configured:
        logging.basicConfig(
            level=settings.log_level.upper(),
            format="%(message)s",
            datefmt="[%X]",
            handlers=[RichHandler(rich_tracebacks=True, markup=True)],
        )
        _configured = True
    return logging.getLogger(name)
