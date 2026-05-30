"""
utils/screenshot_manager.py
───────────────────────────────────────────────
Centralised screenshot capture with
  • timestamped filenames
  • full-page and element-level captures
  • automatic directory creation
  • attachment helpers for pytest-html
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from utils.config_loader import settings
from utils.logger import get_logger

if TYPE_CHECKING:
    from playwright.sync_api import Page, Locator

log = get_logger(__name__)

_SS_DIR = settings.screenshot_dir
_SS_DIR.mkdir(parents=True, exist_ok=True)


def _ts() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")


def capture(page: "Page", name: str, full_page: bool = True) -> Path:
    """
    Capture a full-page screenshot.

    Returns the Path to the saved file.
    """
    filename = _SS_DIR / f"{name}_{_ts()}.png"
    try:
        page.screenshot(path=str(filename), full_page=full_page)
        log.info("📸  Screenshot saved → %s", filename.name)
    except Exception as exc:  # noqa: BLE001
        log.warning("Screenshot failed for '%s': %s", name, exc)
    return filename


def capture_element(locator: "Locator", name: str) -> Path:
    """Capture a screenshot of a single element."""
    filename = _SS_DIR / f"element_{name}_{_ts()}.png"
    try:
        locator.screenshot(path=str(filename))
        log.info("📸  Element screenshot saved → %s", filename.name)
    except Exception as exc:  # noqa: BLE001
        log.warning("Element screenshot failed for '%s': %s", name, exc)
    return filename


def capture_on_failure(page: "Page", test_name: str) -> Path:
    """Always-called helper from fixtures on test failure."""
    return capture(page, f"FAILURE_{test_name}")
