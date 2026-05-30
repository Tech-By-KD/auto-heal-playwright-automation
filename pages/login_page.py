"""
pages/login_page.py
───────────────────────────────────────────────
Page Object for ParaBank login page.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pages.base_page import BasePage
from utils.logger import get_logger

if TYPE_CHECKING:
    from playwright.sync_api import Page

log = get_logger(__name__)


class LoginPage(BasePage):

    LOCATORS = {
        "login_username": {
            "description": "Username input on login form",
            "primary": {"type": "name", "value": "username"},
            "fallbacks": [
                {"type": "css", "value": "input[name='username']"},
                {"type": "css", "value": "form[name='login'] input[type='text']"},
                {"type": "xpath", "value": "//input[@name='username']"},
                {"type": "xpath", "value": "//form[@name='login']//input[@type='text']"},
            ],
        },
        "login_password": {
            "description": "Password input on login form",
            "primary": {"type": "name", "value": "password"},
            "fallbacks": [
                {"type": "css", "value": "input[name='password']"},
                {"type": "css", "value": "form[name='login'] input[type='password']"},
                {"type": "xpath", "value": "//input[@name='password']"},
                {"type": "xpath", "value": "//form[@name='login']//input[@type='password']"},
            ],
        },
        "login_button": {
            "description": "Log In submit button",
            "primary": {"type": "css", "value": "input[type='submit'][value='Log In']"},
            "fallbacks": [
                {"type": "css", "value": "input.button[value='Log In']"},
                {"type": "xpath", "value": "//input[@value='Log In']"},
                {"type": "xpath", "value": "//input[@type='submit']"},
                {"type": "text", "value": "Log In"},
            ],
        },
    }

    def __init__(self, page: "Page", test_name: str = "unknown"):
        super().__init__(page, test_name, self.LOCATORS)

    # ── Actions ──────────────────────────────────────────────────

    def open(self) -> "LoginPage":
        """Navigate to the ParaBank login page."""
        from utils.config_loader import settings
        self.navigate(settings.app_url)
        self.screenshot("opened")
        log.info("LoginPage opened  title='%s'", self.page_title)
        return self

    def enter_username(self, username: str) -> "LoginPage":
        log.info("Entering username: %s", username)
        self._fill("login_username", username)
        return self

    def enter_password(self, password: str) -> "LoginPage":
        log.info("Entering password: [HIDDEN]")
        self._fill("login_password", password)
        return self

    def click_login(self) -> "LoginPage":
        log.info("Clicking Log In button")
        self._click("login_button")
        return self

    def login(self, username: str, password: str) -> "LoginPage":
        """Convenience: fill credentials and submit."""
        self.enter_username(username)
        self.enter_password(password)
        self.screenshot("before_submit")
        self.click_login()
        return self

    # ── Queries ──────────────────────────────────────────────────

    def is_login_form_present(self) -> bool:
        return self._is_visible("login_username")
