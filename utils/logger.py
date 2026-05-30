"""
utils/logger.py
───────────────────────────────────────────────
Centralised, coloured, dual-output (console + file) logger.
All modules import `get_logger(__name__)`.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime
from pathlib import Path

import colorlog

_LOG_DIR = Path(os.getenv("LOG_DIR", "logs"))
_LOG_DIR.mkdir(parents=True, exist_ok=True)

_SESSION_LOG = _LOG_DIR / f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

_CONSOLE_FMT = (
    "%(log_color)s%(asctime)s [%(levelname)-8s]%(reset)s "
    "%(cyan)s%(name)s%(reset)s — %(message)s"
)
_FILE_FMT = "%(asctime)s [%(levelname)-8s] %(name)s — %(message)s  (%(filename)s:%(lineno)d)"
_DATE_FMT = "%Y-%m-%d %H:%M:%S"

_LOG_COLORS = {
    "DEBUG": "white",
    "INFO": "green",
    "WARNING": "yellow",
    "ERROR": "red",
    "CRITICAL": "bold_red",
}

_initialised: set[str] = set()


def get_logger(name: str, level: int = logging.DEBUG) -> logging.Logger:
    """Return a named logger with console + file handlers (idempotent)."""
    logger = logging.getLogger(name)
    if name in _initialised:
        return logger

    logger.setLevel(level)
    logger.propagate = False

    # ── Console handler (coloured) ──────────────────────────────
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(
        colorlog.ColoredFormatter(_CONSOLE_FMT, datefmt=_DATE_FMT, log_colors=_LOG_COLORS)
    )

    # ── File handler (plain text, DEBUG) ────────────────────────
    file_handler = logging.FileHandler(_SESSION_LOG, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(_FILE_FMT, datefmt=_DATE_FMT))

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)
    _initialised.add(name)
    return logger
