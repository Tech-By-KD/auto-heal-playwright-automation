"""
utils/self_healer.py
───────────────────────────────────────────────────────────────────
Self-Healing Engine
═══════════════════
When a Playwright locator raises an error (not found / timeout),
this engine:

  1. Captures the raw HTML of the current page.
  2. Sends a structured prompt to the local Ollama LLM
     (qwen2.5:3b by default) describing the failed locator
     and asking it to suggest alternative CSS / XPath selectors.
  3. Tries each LLM suggestion in turn.
  4. Falls back to the YAML-defined fallback chain if LLM
     returns nothing usable.
  5. Records every healing event to  logs/failed_locators.csv
     for post-run analysis.

Usage (inside a Page-Object method):
──────────────────────────────────────
    element = self._find("login_username")   # auto-heals
"""

from __future__ import annotations

import csv
import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Optional, TYPE_CHECKING

from bs4 import BeautifulSoup, Tag
import google.generativeai as genai
from google.api_core.exceptions import ResourceExhausted

from utils.config_loader import settings
from utils.logger import get_logger

if TYPE_CHECKING:
    from playwright.sync_api import Page, Locator

log = get_logger(__name__)

_CSV_PATH = settings.failed_locators_csv
_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)

# Ensure CSV header exists
if not _CSV_PATH.exists():
    with open(_CSV_PATH, "w", newline="", encoding="utf-8") as _f:
        csv.writer(_f).writerow(
            [
                "timestamp",
                "test_name",
                "locator_key",
                "failed_type",
                "failed_value",
                "healed_type",
                "healed_value",
                "healing_source",   # llm | yaml_fallback | none
                "page_url",
                "notes",
            ]
        )


# ──────────────────────────────────────────────────────────────────
# Internal helpers
# ──────────────────────────────────────────────────────────────────

def _log_csv(
    test_name: str,
    locator_key: str,
    failed_type: str,
    failed_value: str,
    healed_type: str,
    healed_value: str,
    source: str,
    page_url: str,
    notes: str = "",
) -> None:
    with open(_CSV_PATH, "a", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerow(
            [
                datetime.now().isoformat(timespec="seconds"),
                test_name,
                locator_key,
                failed_type,
                failed_value,
                healed_type,
                healed_value,
                source,
                page_url,
                notes,
            ]
        )
    log.debug("CSV updated for key=%s source=%s", locator_key, source)


# Models tried in order when the primary is quota-exhausted
# Names must match exactly what the v1beta API exposes
_GEMINI_MODEL_CHAIN = [
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
    "gemini-1.5-flash-latest",
]
_RETRY_BACKOFF = 3      # seconds to wait before moving to next model on 429

# Attributes worth keeping for locator analysis
_KEEP_ATTRS = {"id", "name", "class", "type", "value", "href", "action",
               "placeholder", "role", "aria-label", "aria-labelledby", "for",
               "data-testid", "data-qa", "title", "alt"}

# Tags that carry zero locator signal
_STRIP_TAGS = {"script", "style", "meta", "link", "noscript",
               "svg", "path", "head", "comment"}


def _extract_dom_snapshot(raw_html: str, max_chars: int = 15000) -> str:
    """
    Parse the full page HTML and return a compact structural snapshot:
    - Strips script / style / meta / svg noise
    - Keeps only tags that have at least one locator-relevant attribute
      OR contain visible text
    - Serialises only the kept attributes (no inline styles / event handlers)
    - Truncates to *max_chars* so the LLM prompt stays within token limits

    The result is far denser in signal than a raw HTML slice.
    """
    soup = BeautifulSoup(raw_html, "html.parser")

    # Remove noise tags entirely
    for tag in soup.find_all(_STRIP_TAGS):
        tag.decompose()

    lines: list[str] = []

    for el in soup.find_all(True):          # every remaining tag
        if not isinstance(el, Tag):
            continue

        tag_name = el.name
        kept_attrs = {k: v for k, v in el.attrs.items() if k in _KEEP_ATTRS}
        text = el.get_text(" ", strip=True)[:80]   # first 80 chars of visible text

        # Skip tags with no attrs AND no text (pure structural wrappers)
        if not kept_attrs and not text:
            continue

        # Serialise: <tag attr="val" …>text</tag>
        attr_str = " ".join(f'{k}="{v if isinstance(v, str) else " ".join(v)}"'
                            for k, v in kept_attrs.items())
        line = f"<{tag_name} {attr_str}>{text}</{tag_name}>" if attr_str else f"<{tag_name}>{text}</{tag_name}>"
        lines.append(line)

    snapshot = "\n".join(lines)
    if len(snapshot) > max_chars:
        snapshot = snapshot[:max_chars] + "\n<!-- snapshot truncated -->"

    log.debug("DOM snapshot: %d chars from %d elements", len(snapshot), len(lines))
    return snapshot


def _call_gemini(model_name: str, prompt: str, api_key: str, timeout: int) -> str:
    """Single Gemini call; raises ResourceExhausted on 429."""
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(
        model_name=model_name,
        generation_config=genai.GenerationConfig(temperature=0.1, max_output_tokens=512),
    )
    response = model.generate_content(prompt, request_options={"timeout": timeout})
    return response.text.strip()


def _ask_llm(
    page_html: str,
    locator_key: str,
    failed_locator: dict,
    description: str,
) -> list[dict]:
    """
    Extract a clean DOM snapshot from the raw HTML, send it to Gemini,
    and return a list of candidate locators.
    Retries with backoff on 429, then falls through the model chain.
    """
    llm_cfg = settings.llm
    if not llm_cfg.api_key:
        log.error("GEMINI_API_KEY is not set — skipping LLM healing.")
        return []

    dom_snapshot = _extract_dom_snapshot(page_html)
    log.info("📄  DOM snapshot extracted: %d chars sent to LLM", len(dom_snapshot))
    log.info("📝  Locator under analysis: key='%s'  description='%s'", locator_key, description)
    log.info("🔎  Failed locator: type='%s'  value='%s'", failed_locator.get('type'), failed_locator.get('value'))

    prompt = f"""You are a Playwright test-automation expert and DOM analyst.

A locator FAILED. Analyse the DOM snapshot below and return up to 5 alternative
Playwright selectors that uniquely identify the SAME element.

## Failed locator
- key        : {locator_key}
- description: {description}
- type       : {failed_locator.get('type')}
- value      : {failed_locator.get('value')}

## Live DOM snapshot (interactive elements only, noise stripped)
```html
{dom_snapshot}
```

## Rules
- Return ONLY a raw JSON array, zero prose, zero markdown fences.
- Each item: exactly two keys — "type" (css | xpath) and "value".
- Prefer stable attributes: id, name, data-testid, aria-label over positional selectors.
- Order by reliability (most stable first).
- Selectors MUST be valid Playwright CSS or XPath.

Output:
[
  {{"type": "css",   "value": "..."}},
  {{"type": "xpath", "value": "..."}}
]"""

    configured = llm_cfg.model
    model_chain = [configured] + [m for m in _GEMINI_MODEL_CHAIN if m != configured]

    for model_name in model_chain:
        try:
            log.info("🤖  Querying Gemini (%s)…", model_name)
            log.info("📤  PROMPT TO LLM:\n%s\n%s", "-" * 60, prompt)
            raw_content = _call_gemini(model_name, prompt, llm_cfg.api_key, llm_cfg.timeout)
            log.info("📥  LLM RESPONSE FROM %s:\n%s\n%s", model_name, "-" * 60, raw_content)

            match = re.search(r"\[.*?\]", raw_content, re.DOTALL)
            if not match:
                log.warning("Gemini response contained no JSON array.")
                return []

            candidates: list[dict] = json.loads(match.group())
            log.info("✅  Gemini returned %d candidate(s) via %s", len(candidates), model_name)
            for i, c in enumerate(candidates, 1):
                log.info("    [%d] type=%-6s  value=%s", i, c.get('type', '?'), c.get('value', '?'))
            return [c for c in candidates if "type" in c and "value" in c]

        except ResourceExhausted:
            log.warning("⚠  Quota exhausted for %s — trying next model in %ds…", model_name, _RETRY_BACKOFF)
            time.sleep(_RETRY_BACKOFF)

        except Exception as exc:  # noqa: BLE001
            log.error("Gemini call failed (%s): %s — trying next model…", model_name, exc)

    log.error("All Gemini models exhausted — skipping LLM healing.")
    return []


def _try_locator(page: "Page", loc_type: str, value: str, timeout: int = 3000) -> Optional["Locator"]:
    """
    Attempt to resolve a single locator. Returns the Locator if visible,
    or None if not found / timed out.
    """
    try:
        loc: "Locator"
        if loc_type == "css":
            loc = page.locator(value)
        elif loc_type == "xpath":
            loc = page.locator(f"xpath={value}")
        elif loc_type == "id":
            loc = page.locator(f"#{value}")
        elif loc_type == "name":
            loc = page.locator(f"[name='{value}']")
        elif loc_type == "text":
            loc = page.get_by_text(value, exact=True)
        elif loc_type == "role":
            loc = page.get_by_role(value)
        else:
            loc = page.locator(value)

        loc.wait_for(state="attached", timeout=timeout)
        return loc
    except Exception:  # noqa: BLE001
        return None


# ──────────────────────────────────────────────────────────────────
# Public API
# ──────────────────────────────────────────────────────────────────

class SelfHealer:
    """
    SelfHealer wraps a Playwright Page and provides `find(locator_key)`
    which auto-heals on failure using the LLM + YAML fallback chain.
    """

    def __init__(self, page: "Page", test_name: str = "unknown", page_locators: dict | None = None):
        self._page = page
        self._test_name = test_name
        # Page-level locators take priority over YAML
        self._locators_cfg = {**settings.locators, **(page_locators or {})}

    # ── primary entry point ──────────────────────────────────────
    def find(self, locator_key: str) -> "Locator":
        """
        Resolve *locator_key* to a Playwright Locator.
        Applies self-healing if the primary locator fails.

        Raises RuntimeError if all strategies are exhausted.
        """
        cfg = self._locators_cfg.get(locator_key)
        if not cfg:
            raise KeyError(f"No locator config found for key: '{locator_key}'")

        primary = cfg["primary"]
        description = cfg.get("description", locator_key)
        yaml_fallbacks: list[dict] = cfg.get("fallbacks", [])

        # ── 1. Try primary ───────────────────────────────────────
        loc = _try_locator(self._page, primary["type"], primary["value"])
        if loc:
            log.debug("✔  Primary locator resolved: %s → %s", locator_key, primary["value"])
            return loc

        log.warning(
            "⚠  Primary locator FAILED for key='%s'  [%s: %s]",
            locator_key, primary["type"], primary["value"],
        )

        # ── 2. Ask LLM ───────────────────────────────────────────
        log.info("🔍  Scraping page DOM for LLM analysis  url='%s'", self._page.url)
        page_html = self._page.content()
        llm_candidates = _ask_llm(page_html, locator_key, primary, description)

        for candidate in llm_candidates:
            loc = _try_locator(self._page, candidate["type"], candidate["value"])
            if loc:
                log.info(
                    "🩹  Self-healed via LLM: key='%s'  new=[%s: %s]",
                    locator_key, candidate["type"], candidate["value"],
                )
                _log_csv(
                    self._test_name, locator_key,
                    primary["type"], primary["value"],
                    candidate["type"], candidate["value"],
                    "llm", self._page.url,
                )
                return loc

        log.warning("LLM healing unsuccessful — trying YAML fallbacks…")

        # ── 3. YAML fallback chain ───────────────────────────────
        for fb in yaml_fallbacks:
            loc = _try_locator(self._page, fb["type"], fb["value"])
            if loc:
                log.info(
                    "🩹  Self-healed via YAML fallback: key='%s'  new=[%s: %s]",
                    locator_key, fb["type"], fb["value"],
                )
                _log_csv(
                    self._test_name, locator_key,
                    primary["type"], primary["value"],
                    fb["type"], fb["value"],
                    "yaml_fallback", self._page.url,
                )
                return loc

        # ── 4. Total failure ─────────────────────────────────────
        _log_csv(
            self._test_name, locator_key,
            primary["type"], primary["value"],
            "", "", "none", self._page.url,
            notes="ALL strategies exhausted",
        )
        raise RuntimeError(
            f"Self-healing EXHAUSTED all strategies for locator key='{locator_key}'.\n"
            f"  Primary  : [{primary['type']}] {primary['value']}\n"
            f"  LLM tried: {len(llm_candidates)} candidate(s)\n"
            f"  YAML tried: {len(yaml_fallbacks)} fallback(s)\n"
            f"  Page URL : {self._page.url}\n"
            f"See {_CSV_PATH} for full history."
        )
