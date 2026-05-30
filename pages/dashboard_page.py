"""
pages/dashboard_page.py
───────────────────────────────────────────────
Page Object for the post-login ParaBank dashboard.
Verifies the header panel and navigation elements.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pages.base_page import BasePage
from utils.logger import get_logger

if TYPE_CHECKING:
    from playwright.sync_api import Page

log = get_logger(__name__)


class DashboardPage(BasePage):

    LOCATORS = {
        "header_panel": {
            "description": "Customer header panel after login",
            "primary": {"type": "id", "value": "headerPanel"},
            "fallbacks": [
                {"type": "css", "value": "div#headerPanel"},
                {"type": "xpath", "value": "//div[@id='headerPanel']"},
                {"type": "css", "value": "div[style*='header-customer']"},
            ],
        },
        "left_menu": {
            "description": "Left navigation menu",
            "primary": {"type": "css", "value": "ul.leftmenu"},
            "fallbacks": [
                {"type": "xpath", "value": "//ul[@class='leftmenu']"},
                {"type": "css", "value": "#headerPanel ul:first-of-type"},
            ],
        },
        "nav_about_us": {
            "description": "About Us link in left menu",
            "primary": {"type": "css", "value": "ul.leftmenu a[href='about.htm']"},
            "fallbacks": [
                {"type": "xpath", "value": "//ul[@class='leftmenu']//a[text()='About Us']"},
                {"type": "text", "value": "About Us"},
            ],
        },
        "nav_services": {
            "description": "Services link in left menu",
            "primary": {"type": "css", "value": "ul.leftmenu a[href='services.htm']"},
            "fallbacks": [
                {"type": "xpath", "value": "//ul[@class='leftmenu']//a[text()='Services']"},
                {"type": "text", "value": "Services"},
            ],
        },
        "nav_admin": {
            "description": "Admin Page link",
            "primary": {"type": "css", "value": "ul.leftmenu a[href='admin.htm']"},
            "fallbacks": [
                {"type": "xpath", "value": "//ul[@class='leftmenu']//a[text()='Admin Page']"},
                {"type": "text", "value": "Admin Page"},
            ],
        },
        "button_menu_home": {
            "description": "Home button in top button bar",
            "primary": {"type": "css", "value": "ul.button li.home a"},
            "fallbacks": [
                {"type": "xpath", "value": "//ul[@class='button']//li[@class='home']/a"},
                {"type": "css", "value": "ul.button a[href='index.htm']"},
            ],
        },
        "button_menu_about": {
            "description": "About Us button in top button bar",
            "primary": {"type": "css", "value": "ul.button li.aboutus a"},
            "fallbacks": [
                {"type": "xpath", "value": "//ul[@class='button']//a[@href='about.htm']"},
            ],
        },
        "button_menu_contact": {
            "description": "Contact button in top button bar",
            "primary": {"type": "css", "value": "ul.button li.contact a"},
            "fallbacks": [
                {"type": "xpath", "value": "//ul[@class='button']//a[@href='contact.htm']"},
            ],
        },
    }

    def __init__(self, page: "Page", test_name: str = "unknown"):
        super().__init__(page, test_name, self.LOCATORS)

    # ── Verification helpers ─────────────────────────────────────

    def wait_for_dashboard(self) -> "DashboardPage":
        """Wait until the customer header panel is present."""
        log.info("Waiting for dashboard header panel…")
        self._page.wait_for_selector(
            "#headerPanel",
            state="visible",
            timeout=self._timeout,
        )
        self.screenshot("dashboard_loaded")
        log.info("Dashboard loaded  url='%s'", self.current_url)
        return self

    def is_header_panel_visible(self) -> bool:
        visible = self._is_visible("header_panel")
        log.info("Header panel visible: %s", visible)
        return visible

    def is_left_menu_visible(self) -> bool:
        return self._is_visible("left_menu")

    # ── Left-menu link presence ──────────────────────────────────

    def is_about_us_link_visible(self) -> bool:
        return self._is_visible("nav_about_us")

    def is_services_link_visible(self) -> bool:
        return self._is_visible("nav_services")

    def is_admin_link_visible(self) -> bool:
        return self._is_visible("nav_admin")

    # ── Top button bar ───────────────────────────────────────────

    def is_home_button_visible(self) -> bool:
        return self._is_visible("button_menu_home")

    def is_about_button_visible(self) -> bool:
        return self._is_visible("button_menu_about")

    def is_contact_button_visible(self) -> bool:
        return self._is_visible("button_menu_contact")

    # ── Compound assertions ──────────────────────────────────────

    def verify_full_navigation(self) -> dict[str, bool]:
        """
        Checks all expected navigation elements and returns a dict
        { element_name: is_visible }.
        """
        results = {
            "header_panel": self.is_header_panel_visible(),
            "left_menu": self.is_left_menu_visible(),
            "nav_about_us": self.is_about_us_link_visible(),
            "nav_services": self.is_services_link_visible(),
            "nav_admin": self.is_admin_link_visible(),
            "btn_home": self.is_home_button_visible(),
            "btn_about": self.is_about_button_visible(),
            "btn_contact": self.is_contact_button_visible(),
        }
        log.info("Navigation verification results:")
        for key, val in results.items():
            status = "✔" if val else "✘"
            log.info("  %s  %s", status, key)
        self.screenshot("navigation_verified")
        return results

    # ── Text content readers ─────────────────────────────────────

    def get_welcome_text(self) -> str:
        """Return the inner text of the header panel."""
        try:
            return self._text("header_panel")
        except Exception:  # noqa: BLE001
            return ""
