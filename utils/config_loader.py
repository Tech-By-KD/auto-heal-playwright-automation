"""
utils/config_loader.py
───────────────────────────────────────────────
Loads .env + config/config.yaml and exposes a
typed `Settings` singleton used across the project.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from dotenv import load_dotenv

# Load .env first so YAML can reference env-overrides if needed
load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env", override=True)

_CONFIG_PATH = Path(__file__).parent.parent / "config" / "config.yaml"


def _load_yaml() -> dict:
    with open(_CONFIG_PATH, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


@dataclass(frozen=True)
class LLMConfig:
    api_key: str
    model: str
    timeout: int


@dataclass(frozen=True)
class Settings:
    # App
    app_url: str
    username: str
    password: str

    # Browser
    browser: str
    headless: bool
    slow_mo: int

    # LLM
    llm: LLMConfig

    # Paths
    report_dir: Path
    screenshot_dir: Path
    log_dir: Path
    failed_locators_csv: Path

    # Raw locators dict (for BasePage)
    locators: dict

    # Timeouts (ms)
    timeouts: dict

    # Raw full YAML (escape hatch)
    _raw: dict = field(repr=False)


def load_settings() -> Settings:
    raw = _load_yaml()
    llm_cfg = raw.get("llm", {})
    timeouts = raw.get("timeouts", {})

    return Settings(
        app_url=os.getenv("APP_URL", raw["app"]["url"]),
        username=os.getenv("APP_USERNAME", raw["credentials"]["username"]),
        password=os.getenv("APP_PASSWORD", raw["credentials"]["password"]),
        browser=os.getenv("BROWSER", "chromium"),
        headless=os.getenv("HEADLESS", "false").lower() == "true",
        slow_mo=int(os.getenv("SLOW_MO", "100")),
        llm=LLMConfig(
            api_key=os.getenv("GEMINI_API_KEY", ""),
            model=os.getenv("GEMINI_MODEL", llm_cfg.get("model", "gemini-2.0-flash")),
            timeout=int(os.getenv("GEMINI_TIMEOUT", str(llm_cfg.get("timeout", 60)))),
        ),
        report_dir=Path(os.getenv("REPORT_DIR", "reports")),
        screenshot_dir=Path(os.getenv("SCREENSHOT_DIR", "screenshots")),
        log_dir=Path(os.getenv("LOG_DIR", "logs")),
        failed_locators_csv=Path(os.getenv("FAILED_LOCATORS_CSV", "logs/failed_locators.csv")),
        locators=raw.get("locators", {}),
        timeouts=timeouts,
        _raw=raw,
    )


# Singleton
settings: Settings = load_settings()
