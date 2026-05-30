"""
pages/base_page.py
───────────────────────────────────────────────
Abstract base for all Page Objects.
Every method uses self._find() which delegates to SelfHealer
so every interaction is automatically self-healing.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from utils.config_loader import settings
from utils.logger import get_logger
from utils.screenshot_manager import capture
from utils.self_healer import SelfHealer

if TYPE_CHECKING:
    from playwright.sync_api import Page, Locator

log = get_logger(__name__)


class BasePage:
    """
    All Page-Object classes inherit from this.

    Sub-classes receive a live SelfHealer and helper wrappers for
    click, fill, wait, screenshot, etc.
    """

    def __init__(self, page: "Page", test_name: str = "unknown", locators: dict | None = None):
        self._page = page
        self._test_name = test_name
        self._healer = SelfHealer(page, test_name, locators or {})
        self._timeout = settings.timeouts.get("default", 10000)

    # ── Core: self-healing locator resolution ────────────────────
    def _find(self, locator_key: str) -> "Locator":
        return self._healer.find(locator_key)

    # ── High-level helpers ───────────────────────────────────────
    def _click(self, locator_key: str) -> None:
        log.debug("click → %s", locator_key)
        self._find(locator_key).click()

    def _fill(self, locator_key: str, value: str) -> None:
        log.debug("fill  → %s = '%s'", locator_key, value)
        element = self._find(locator_key)
        element.clear()
        element.fill(value)

    def _text(self, locator_key: str) -> str:
        return self._find(locator_key).inner_text()

    def _is_visible(self, locator_key: str) -> bool:
        try:
            return self._find(locator_key).is_visible()
        except Exception:  # noqa: BLE001
            return False

    def _wait_for_url(self, pattern: str, timeout: int | None = None) -> None:
        self._page.wait_for_url(f"**{pattern}**", timeout=timeout or self._timeout)

    def screenshot(self, name: str) -> None:
        capture(self._page, f"{self.__class__.__name__}_{name}", full_page=True)

    def navigate(self, url: str) -> None:
        log.info("Navigating → %s", url)
        self._page.goto(url, wait_until="domcontentloaded", timeout=settings.timeouts.get("navigation", 30000))

    @property
    def page_title(self) -> str:
        return self._page.title()

    @property
    def current_url(self) -> str:
        return self._page.url
