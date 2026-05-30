"""
conftest.py
───────────────────────────────────────────────────────────────────
Pytest fixtures:
  • browser / page lifecycle (Playwright)
  • automatic screenshot on failure
  • HTML report enrichment (pytest-html)
  • per-session failed-locator summary to console
"""

from __future__ import annotations

import base64
from pathlib import Path
from datetime import datetime

import pytest
from playwright.sync_api import sync_playwright, Browser, BrowserContext, Page

from utils.config_loader import settings
from utils.logger import get_logger
from utils.screenshot_manager import capture_on_failure

log = get_logger("conftest")

# ── Ensure output directories exist ─────────────────────────────
settings.report_dir.mkdir(parents=True, exist_ok=True)
settings.screenshot_dir.mkdir(parents=True, exist_ok=True)
settings.log_dir.mkdir(parents=True, exist_ok=True)


# ════════════════════════════════════════════════════════════════
# pytest-html — inject custom metadata into the report header
# ════════════════════════════════════════════════════════════════
def pytest_html_report_title(report):  # type: ignore[no-untyped-def]
    report.title = "ParaBank Self-Healing Automation Report"


def pytest_configure(config: pytest.Config) -> None:
    config._metadata = getattr(config, "_metadata", {})  # type: ignore[attr-defined]
    config._metadata.update(  # type: ignore[attr-defined]
        {
            "Project": "ParaBank Self-Healing Automation",
            "App URL": settings.app_url,
            "LLM Model": settings.llm.model,
            "Browser": settings.browser,
            "Headless": settings.headless,
            "Run Date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
    )


# ════════════════════════════════════════════════════════════════
# Playwright browser / page fixtures
# ════════════════════════════════════════════════════════════════
@pytest.fixture(scope="session")
def playwright_instance():
    with sync_playwright() as pw:
        yield pw


@pytest.fixture(scope="session")
def browser(playwright_instance) -> Browser:
    browser_type = getattr(playwright_instance, settings.browser)
    b = browser_type.launch(headless=settings.headless, slow_mo=settings.slow_mo)
    log.info("Browser launched: %s  headless=%s", settings.browser, settings.headless)
    yield b
    b.close()
    log.info("Browser closed.")


@pytest.fixture(scope="function")
def context(browser: Browser) -> BrowserContext:
    ctx = browser.new_context(
        viewport={"width": 1366, "height": 768},
        record_video_dir=str(settings.report_dir / "videos"),
    )
    yield ctx
    ctx.close()


@pytest.fixture(scope="function")
def page(context: BrowserContext) -> Page:
    p = context.new_page()
    yield p
    p.close()


# ════════════════════════════════════════════════════════════════
# Auto-screenshot on failure + attach to HTML report
# ════════════════════════════════════════════════════════════════
@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call):
    outcome = yield
    rep = outcome.get_result()

    if rep.when == "call" and rep.failed:
        page: Page | None = item.funcargs.get("page")  # type: ignore[assignment]
        if page:
            ss_path = capture_on_failure(page, item.name)
            # Attach to pytest-html report
            try:
                import pytest_html  # noqa: F401 — guard import
                extras = getattr(rep, "extras", [])
                if ss_path.exists():
                    with open(ss_path, "rb") as fh:
                        img_b64 = base64.b64encode(fh.read()).decode()
                    extras.append(
                        {
                            "name": "Screenshot on failure",
                            "format": "image",
                            "content": img_b64,
                            "mime_type": "image/png",
                        }
                    )
                    rep.extras = extras
            except Exception:  # noqa: BLE001
                pass
            log.error("Test FAILED — screenshot at: %s", ss_path)


# ════════════════════════════════════════════════════════════════
# Post-session: print failed-locators summary
# ════════════════════════════════════════════════════════════════
def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    csv_path = settings.failed_locators_csv
    if not csv_path.exists():
        return
    try:
        import pandas as pd  # type: ignore[import]
        from tabulate import tabulate  # type: ignore[import]

        df = pd.read_csv(csv_path)
        if df.empty:
            log.info("🟢  No locator failures recorded — perfect run!")
            return

        healed = df[df["healing_source"] != "none"]
        failed = df[df["healing_source"] == "none"]

        print("\n")
        print("═" * 70)
        print("  SELF-HEALING SUMMARY")
        print("═" * 70)
        if not healed.empty:
            print(f"\n✅  Healed locators ({len(healed)}):")
            print(
                tabulate(
                    healed[["locator_key", "failed_value", "healed_value", "healing_source"]],
                    headers="keys",
                    tablefmt="rounded_outline",
                    showindex=False,
                )
            )
        if not failed.empty:
            print(f"\n❌  Unrecoverable failures ({len(failed)}):")
            print(
                tabulate(
                    failed[["locator_key", "failed_value", "notes"]],
                    headers="keys",
                    tablefmt="rounded_outline",
                    showindex=False,
                )
            )
        print(f"\n📄  Full CSV → {csv_path.resolve()}\n")
    except Exception as exc:  # noqa: BLE001
        log.debug("Could not render summary: %s", exc)
