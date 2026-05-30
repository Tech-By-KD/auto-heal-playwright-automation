"""
tests/test_locator_self_healing.py
───────────────────────────────────────────────────────────────────
Self-Healing Verification Tests
════════════════════════════════
Deliberately injects broken primary locators to prove the engine
heals via YAML fallbacks (and Gemini LLM when reachable).

Tests:
  1. test_heal_login_username   — broken username locator heals
  2. test_heal_login_password   — broken password locator heals
  3. test_heal_login_button     — broken login button locator heals
  4. test_heal_header_panel     — broken header_panel locator heals
  5. test_heal_nav_links        — broken nav locators heal in bulk
"""

from __future__ import annotations

import copy
import pytest
from playwright.sync_api import Page

from pages.login_page import LoginPage
from pages.dashboard_page import DashboardPage
from utils.config_loader import settings
from utils.logger import get_logger
from utils.self_healer import SelfHealer

log = get_logger(__name__)

USERNAME = settings.username
PASSWORD = settings.password


def _broken(locators: dict, key: str) -> dict:
    """Return a copy of locators with the primary for *key* deliberately broken."""
    patched = copy.deepcopy(locators)
    patched[key]["primary"] = {"type": "css", "value": "#DOES_NOT_EXIST_broken_primary"}
    return patched


def _do_login(page: Page, test_name: str) -> DashboardPage:
    LoginPage(page, test_name).open().login(USERNAME, PASSWORD)
    dashboard = DashboardPage(page, test_name)
    dashboard.wait_for_dashboard()
    return dashboard


# ════════════════════════════════════════════════════════════════
# Login-page locator healing
# ════════════════════════════════════════════════════════════════

@pytest.mark.smoke
@pytest.mark.healing
def test_heal_login_username(page: Page):
    """Primary username locator is broken → healer finds it via fallback."""
    log.info("▶  test_heal_login_username")
    LoginPage(page, "test_heal_login_username").open()

    broken_locators = _broken(LoginPage.LOCATORS, "login_username")
    healer = SelfHealer(page, "test_heal_login_username", broken_locators)

    loc = healer.find("login_username")
    assert loc is not None, "Self-healer could NOT recover login_username"
    assert loc.is_visible(), "Healed login_username locator is not visible"
    log.info("✔  login_username healed successfully")


@pytest.mark.smoke
@pytest.mark.healing
def test_heal_login_password(page: Page):
    """Primary password locator is broken → healer finds it via fallback."""
    log.info("▶  test_heal_login_password")
    LoginPage(page, "test_heal_login_password").open()

    broken_locators = _broken(LoginPage.LOCATORS, "login_password")
    healer = SelfHealer(page, "test_heal_login_password", broken_locators)

    loc = healer.find("login_password")
    assert loc is not None, "Self-healer could NOT recover login_password"
    assert loc.is_visible(), "Healed login_password locator is not visible"
    log.info("✔  login_password healed successfully")


@pytest.mark.smoke
@pytest.mark.healing
def test_heal_login_button(page: Page):
    """Primary login button locator is broken → healer finds it via fallback."""
    log.info("▶  test_heal_login_button")
    LoginPage(page, "test_heal_login_button").open()

    broken_locators = _broken(LoginPage.LOCATORS, "login_button")
    healer = SelfHealer(page, "test_heal_login_button", broken_locators)

    loc = healer.find("login_button")
    assert loc is not None, "Self-healer could NOT recover login_button"
    assert loc.is_visible(), "Healed login_button locator is not visible"
    log.info("✔  login_button healed successfully")


# ════════════════════════════════════════════════════════════════
# Dashboard locator healing
# ════════════════════════════════════════════════════════════════

@pytest.mark.regression
@pytest.mark.healing
def test_heal_header_panel(page: Page):
    """Primary header_panel locator is broken → healer finds it via fallback."""
    log.info("▶  test_heal_header_panel")
    _do_login(page, "test_heal_header_panel")

    broken_locators = _broken(DashboardPage.LOCATORS, "header_panel")
    healer = SelfHealer(page, "test_heal_header_panel", broken_locators)

    loc = healer.find("header_panel")
    assert loc is not None, "Self-healer could NOT recover header_panel"
    assert loc.is_visible(), "Healed header_panel locator is not visible"
    log.info("✔  header_panel healed successfully")


@pytest.mark.regression
@pytest.mark.healing
def test_heal_nav_links(page: Page):
    """All nav locators have broken primaries → every one heals via fallback."""
    log.info("▶  test_heal_nav_links")
    _do_login(page, "test_heal_nav_links")

    nav_keys = ["nav_about_us", "nav_services", "nav_admin",
                "button_menu_home", "button_menu_about", "button_menu_contact"]

    failed = []
    for key in nav_keys:
        broken_locators = _broken(DashboardPage.LOCATORS, key)
        healer = SelfHealer(page, "test_heal_nav_links", broken_locators)
        try:
            loc = healer.find(key)
            if not loc.is_visible():
                failed.append(f"{key} (not visible after heal)")
        except RuntimeError:
            failed.append(f"{key} (all strategies exhausted)")

    assert not failed, f"Nav locators that failed to heal: {failed}"
    log.info("✔  All %d nav locators healed successfully", len(nav_keys))
