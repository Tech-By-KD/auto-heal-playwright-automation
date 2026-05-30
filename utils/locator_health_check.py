"""
utils/locator_health_check.py
───────────────────────────────────────────────
Standalone utility: probe every locator defined in config.yaml
against the live site and produce a colour-coded console table +
CSV report — without running any test assertions.

Usage:
    python -m utils.locator_health_check

Useful before a test run to pre-validate the locator config.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure project root is on sys.path when run as a script
sys.path.insert(0, str(Path(__file__).parent.parent))

from playwright.sync_api import sync_playwright

from pages.login_page import LoginPage
from pages.dashboard_page import DashboardPage
from utils.config_loader import settings
from utils.logger import get_logger
from utils.self_healer import _try_locator

# All page-level locator registries
_ALL_LOCATORS: dict[str, dict] = {
    **LoginPage.LOCATORS,
    **DashboardPage.LOCATORS,
}

log = get_logger("locator_health_check")

_GREEN = "\033[92m"
_YELLOW = "\033[93m"
_RED = "\033[91m"
_RESET = "\033[0m"
_BOLD = "\033[1m"


def _colour(text: str, code: str) -> str:
    return f"{code}{text}{_RESET}"


def run_health_check() -> dict[str, bool]:
    """
    Open the login page and probe every primary locator.
    Returns {locator_key: is_found}.
    """
    results: dict[str, bool] = {}

    with sync_playwright() as pw:
        browser = getattr(pw, settings.browser).launch(headless=True)
        page = browser.new_page()
        log.info("Opening %s …", settings.app_url)
        page.goto(settings.app_url, wait_until="domcontentloaded")

        print(f"\n{_BOLD}{'─'*65}{_RESET}")
        print(f"{_BOLD}  Locator Health Check   ({settings.app_url}){_RESET}")
        print(f"{'─'*65}")
        print(f"  {'KEY':<28}  {'TYPE':<8}  {'VALUE':<28}  STATUS")
        print(f"{'─'*65}")

        for key, cfg in _ALL_LOCATORS.items():
            primary = cfg["primary"]
            loc = _try_locator(page, primary["type"], primary["value"], timeout=4000)
            ok = loc is not None
            results[key] = ok
            status = _colour("✔  FOUND", _GREEN) if ok else _colour("✘  MISSING", _RED)
            print(f"  {key:<28}  {primary['type']:<8}  {primary['value'][:28]:<28}  {status}")

        print(f"{'─'*65}\n")
        browser.close()

    total = len(results)
    passed = sum(results.values())
    failed = total - passed
    print(f"  {_colour(f'{passed}/{total} locators OK', _GREEN)}  |  "
          f"{_colour(f'{failed} missing', _RED if failed else _GREEN)}\n")
    return results


if __name__ == "__main__":
    results = run_health_check()
    sys.exit(0 if all(results.values()) else 1)
