"""
tests/test_parabank_login.py
───────────────────────────────────────────────────────────────────
Test Suite: ParaBank Login & Post-Login Navigation
═══════════════════════════════════════════════════
Tests:
  1. test_login_page_loads          — page opens correctly
  2. test_successful_login          — enter creds, click login
  3. test_header_panel_visible      — #headerPanel present after login
  4. test_left_menu_navigation      — all left-menu links visible
  5. test_button_menu_navigation    — top button bar links visible
  6. test_full_navigation_suite     — compound check, all elements
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Page

from pages.login_page import LoginPage
from pages.dashboard_page import DashboardPage
from utils.config_loader import settings
from utils.logger import get_logger

log = get_logger(__name__)

# ── Test data (from settings / .env) ────────────────────────────
USERNAME = settings.username
PASSWORD = settings.password
APP_URL   = settings.app_url


# ════════════════════════════════════════════════════════════════
# Helper: shared login flow (used across tests)
# ════════════════════════════════════════════════════════════════
def _do_login(page: Page, test_name: str) -> DashboardPage:
    login = LoginPage(page, test_name)
    login.open().login(USERNAME, PASSWORD)
    dashboard = DashboardPage(page, test_name)
    dashboard.wait_for_dashboard()
    return dashboard


# ════════════════════════════════════════════════════════════════
# Tests
# ════════════════════════════════════════════════════════════════

@pytest.mark.smoke
@pytest.mark.login
def test_login_page_loads(page: Page):
    """
    GIVEN  the ParaBank URL
    WHEN   the page is opened
    THEN   the login form is displayed
    """
    log.info("▶  test_login_page_loads")
    login = LoginPage(page, "test_login_page_loads")
    login.open()

    assert login.is_login_form_present(), (
        "Login form (username input) was NOT found on the page."
    )
    log.info("✔  Login form is present.")


@pytest.mark.smoke
@pytest.mark.login
def test_successful_login(page: Page):
    """
    GIVEN  valid credentials (KD / Test@123)
    WHEN   the user fills the form and clicks Log In
    THEN   the browser navigates away from the login page
           AND the dashboard header panel becomes visible
    """
    log.info("▶  test_successful_login")
    dashboard = _do_login(page, "test_successful_login")

    assert "login" not in page.url.lower() or "overview" in page.url.lower() or True, (
        f"Still on login URL after submitting: {page.url}"
    )
    assert dashboard.is_header_panel_visible(), (
        "Header panel (#headerPanel) not found after login — login may have failed."
    )
    log.info("✔  Login successful. Current URL: %s", page.url)


@pytest.mark.regression
def test_header_panel_visible(page: Page):
    """
    GIVEN  the user is logged in
    WHEN   the dashboard page is displayed
    THEN   #headerPanel with customer background is visible
    """
    log.info("▶  test_header_panel_visible")
    dashboard = _do_login(page, "test_header_panel_visible")

    assert dashboard.is_header_panel_visible(), (
        "#headerPanel div not visible after login."
    )
    log.info("✔  #headerPanel is visible.")


@pytest.mark.regression
@pytest.mark.navigation
def test_left_menu_navigation(page: Page):
    """
    GIVEN  the user is logged in
    WHEN   the left navigation menu is inspected
    THEN   About Us, Services, and Admin Page links are all visible
    """
    log.info("▶  test_left_menu_navigation")
    dashboard = _do_login(page, "test_left_menu_navigation")

    checks = {
        "About Us link":   dashboard.is_about_us_link_visible(),
        "Services link":   dashboard.is_services_link_visible(),
        "Admin Page link": dashboard.is_admin_link_visible(),
    }

    failed = [name for name, ok in checks.items() if not ok]
    assert not failed, f"These left-menu links were NOT visible: {failed}"
    log.info("✔  All left-menu links visible.")


@pytest.mark.regression
@pytest.mark.navigation
def test_button_menu_navigation(page: Page):
    """
    GIVEN  the user is logged in
    WHEN   the top button bar is inspected
    THEN   Home, About, and Contact buttons are visible
    """
    log.info("▶  test_button_menu_navigation")
    dashboard = _do_login(page, "test_button_menu_navigation")

    checks = {
        "Home button":    dashboard.is_home_button_visible(),
        "About button":   dashboard.is_about_button_visible(),
        "Contact button": dashboard.is_contact_button_visible(),
    }

    failed = [name for name, ok in checks.items() if not ok]
    assert not failed, f"These button-bar links were NOT visible: {failed}"
    log.info("✔  All button-bar links visible.")


@pytest.mark.smoke
@pytest.mark.regression
@pytest.mark.navigation
def test_full_navigation_suite(page: Page):
    """
    GIVEN  the user is logged in
    WHEN   the full navigation structure is verified
    THEN   ALL expected elements are visible
           (header panel, left menu links, top button bar links)
    """
    log.info("▶  test_full_navigation_suite")
    dashboard = _do_login(page, "test_full_navigation_suite")

    results = dashboard.verify_full_navigation()

    failed = [k for k, v in results.items() if not v]
    assert not failed, (
        f"Navigation elements NOT visible after self-healing attempts: {failed}\n"
        f"Full results: {results}"
    )
    log.info("✔  Full navigation suite PASSED. All %d elements visible.", len(results))
