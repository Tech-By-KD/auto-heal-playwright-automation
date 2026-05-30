# 🩹 ParaBank — Self-Healing Playwright Automation Framework

> **Python · Playwright · pytest · Gemini AI · POM · Self-Healing · pytest-html · Allure**

---

## 📐 Architecture

```
parabank_automation/
│
├── .env                         ← credentials + Gemini API key (never commit)
├── .gitignore                   ← excludes venv, .env, __pycache__, reports, logs
├── pytest.ini                   ← pytest settings, log config, markers
├── run_tests.py                 ← one-command CLI runner
├── requirements.txt
│
├── config/
│   └── config.yaml              ← URLs, timeouts, LLM config (no locators)
│
├── pages/                       ← Page Object Model
│   ├── base_page.py             ← BasePage: self-healing _find(), click, fill helpers
│   ├── login_page.py            ← LoginPage POM + LOCATORS dict
│   └── dashboard_page.py        ← DashboardPage POM + LOCATORS dict
│
├── tests/
│   ├── test_parabank_login.py       ← 6 pytest tests (smoke + regression)
│   └── test_locator_self_healing.py ← 5 healing verification tests
│
├── utils/
│   ├── logger.py                ← Coloured dual-output logger (console + file)
│   ├── config_loader.py         ← .env + YAML → typed Settings singleton
│   ├── self_healer.py           ← ⭐ Self-Healing Engine (Gemini AI + fallback + CSV)
│   ├── screenshot_manager.py    ← Timestamped screenshots, failure capture
│   ├── report_helper.py         ← Allure helpers + standalone HTML summary generator
│   └── locator_health_check.py  ← Pre-run locator probe (reads from page classes)
│
├── conftest.py                  ← Fixtures, auto-screenshot on failure, report hooks
│
├── reports/                     ← pytest-html report.html + self_healing_summary.html
├── screenshots/                 ← Timestamped PNGs
└── logs/
    ├── session_YYYYMMDD_*.log   ← Full DEBUG log per session (includes LLM prompts)
    ├── pytest.log
    └── failed_locators.csv      ← Self-healing audit trail ⭐
```

---

## 📦 Locator Architecture — Page-Level LOCATORS

Locators are no longer stored in `config.yaml`. Each Page Object owns its locators as a class-level `LOCATORS` dict, keeping them co-located with the page logic.

```python
# pages/login_page.py
class LoginPage(BasePage):
    LOCATORS = {
        "login_username": {
            "description": "Username input on login form",
            "primary":   {"type": "name", "value": "username"},
            "fallbacks": [
                {"type": "css",   "value": "input[name='username']"},
                {"type": "xpath", "value": "//input[@name='username']"},
            ],
        },
        ...
    }

    def __init__(self, page, test_name="unknown"):
        super().__init__(page, test_name, self.LOCATORS)  # ← passed to SelfHealer
```

`BasePage` forwards the dict to `SelfHealer`, which merges it over any YAML locators (page-level takes priority).

---

## ⭐ Self-Healing Engine — How It Works

```
Playwright action called
        │
        ▼
[1] Try PRIMARY locator  ──── ✔ found ──────────────────► Execute action
        │ ✘ fail
        ▼
[2] Scrape live page HTML via page.content()
    ↓
    BeautifulSoup extracts compact DOM snapshot:
      • strips <script>, <style>, <meta>, <svg>, <head>
      • keeps only tags with id/name/class/type/href/aria-* attrs
      • serialises first 80 chars of visible text per element
      • truncates to 15 000 chars
    ↓
    Send snapshot + failed locator details to Gemini AI
    Prompt includes: key, description, failed type/value, DOM snapshot
        │
        ├── Gemini returns JSON array of up to 5 candidate selectors
        │   → try each in order
        │       ✔ first match ──────────────────────────► Execute + log to CSV
        │       ✘ all fail
        │
        ▼
[3] Fallback chain (defined in page LOCATORS dict)
        ├── try fb[0], fb[1], … in order
        │       ✔ match ─────────────────────────────────► Execute + log to CSV
        │       ✘ all fail
        │
        ▼
[4] RuntimeError — test fails gracefully
    All attempts logged to  logs/failed_locators.csv
```

### Gemini Model Chain

When a model returns 429 (quota exhausted) the engine moves to the next model immediately:

```
gemini-2.0-flash  →  gemini-2.0-flash-lite  →  gemini-1.5-flash-latest
```

Each 429 waits 3 seconds before trying the next model. Non-quota errors (404, auth) skip to the next model without waiting.

### LLM Logging

Every healing attempt logs to console (INFO) and full detail to `logs/pytest.log` (DEBUG):

```
🔍  Scraping page DOM for LLM analysis  url='https://...'
📄  DOM snapshot extracted: 5871 chars sent to LLM
📝  Locator under analysis: key='login_username'  description='Username input on login form'
🔎  Failed locator: type='css'  value='#DOES_NOT_EXIST_broken_primary'
🤖  Querying Gemini (gemini-2.0-flash)…
📤  PROMPT TO LLM:
    ────────────────────────────────────────────────────────────
    You are a Playwright test-automation expert...
📥  LLM RESPONSE FROM gemini-2.0-flash:
    ────────────────────────────────────────────────────────────
    [{"type": "css", "value": "input[name='username']"}, ...]
✅  Gemini returned 3 candidate(s) via gemini-2.0-flash
    [1] type=css     value=input[name='username']
    [2] type=xpath   value=//input[@name='username']
    [3] type=css     value=form[name='login'] input[type='text']
🩹  Self-healed via LLM: key='login_username'  new=[css: input[name='username']]
```

### `failed_locators.csv` columns

| Column | Description |
|--------|-------------|
| `timestamp` | ISO-8601 event time |
| `test_name` | pytest test function name |
| `locator_key` | key (e.g. `login_username`) |
| `failed_type` | Type of the primary that failed |
| `failed_value` | Value of the primary that failed |
| `healed_type` | Type used to heal |
| `healed_value` | Value used to heal |
| `healing_source` | `llm` / `yaml_fallback` / `none` |
| `page_url` | Page URL at failure time |
| `notes` | Extra info |

---

## 🚀 Quick Start

### 1. Clone & create virtual environment

```bash
git clone <repo>
cd parabank_automation
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
playwright install chromium
```

### 3. Configure `.env`

```env
APP_URL=https://parabank.parasoft.com/parabank/index.htm?ConnType=JDBC
APP_USERNAME=KD
APP_PASSWORD=Test@123

GEMINI_API_KEY=<your_gemini_api_key_here>
GEMINI_MODEL=gemini-2.0-flash
GEMINI_TIMEOUT=60

BROWSER=chromium
HEADLESS=false
SLOW_MO=100
```

Get a free Gemini API key at: https://aistudio.google.com/apikey

### 4. Run tests

```bash
# All tests
python run_tests.py

# Smoke suite only
python run_tests.py --smoke

# Regression suite
python run_tests.py --regression

# Self-healing verification tests
pytest tests/test_locator_self_healing.py -v -m healing

# Headed browser (visible)
python run_tests.py --headed

# Specific test
python run_tests.py -k test_successful_login

# Parallel (4 workers)
python run_tests.py --workers 4

# Pre-flight locator health check
python run_tests.py --health-check
```

Or use pytest directly:

```bash
pytest tests/ -v -m smoke
pytest tests/ -v --html=reports/report.html --self-contained-html
```

---

## 📊 Reports

| Report | Location | Description |
|--------|----------|-------------|
| pytest-html | `reports/report.html` | Full test results with screenshots on failure |
| Self-Healing | `reports/self_healing_summary.html` | Styled dashboard of every healing event |
| Allure | `allure-results/` | Run `allure serve allure-results` |
| Session log | `logs/session_*.log` | DEBUG-level full session transcript incl. LLM prompts |
| Locator CSV | `logs/failed_locators.csv` | Machine-readable healing audit trail |

---

## 🏷️ pytest Markers

```bash
pytest -m smoke       # Fast sanity checks
pytest -m regression  # Full suite
pytest -m login       # Login-specific tests
pytest -m navigation  # Navigation/header tests
pytest -m healing     # Self-healing locator verification tests
```

---

## 🧪 Test Coverage

### Login & Navigation — `test_parabank_login.py`

| Test | Marker | Description |
|------|--------|-------------|
| `test_login_page_loads` | smoke, login | Login form present |
| `test_successful_login` | smoke, login | Credentials accepted, header appears |
| `test_header_panel_visible` | regression | #headerPanel with customer BG |
| `test_left_menu_navigation` | regression, navigation | About Us, Services, Admin links |
| `test_button_menu_navigation` | regression, navigation | Home, About, Contact buttons |
| `test_full_navigation_suite` | smoke, regression, navigation | All 8 elements compound check |

### Self-Healing Verification — `test_locator_self_healing.py`

| Test | Marker | What it proves |
|------|--------|----------------|
| `test_heal_login_username` | smoke, healing | Broken username primary → heals via fallback |
| `test_heal_login_password` | smoke, healing | Broken password primary → heals via fallback |
| `test_heal_login_button` | smoke, healing | Broken button primary → heals via fallback |
| `test_heal_header_panel` | regression, healing | Broken header_panel primary → heals post-login |
| `test_heal_nav_links` | regression, healing | All 6 nav primaries broken → all heal in bulk |

Each healing test uses `_broken()` to deep-copy the page's `LOCATORS` and poison only the `primary`, leaving fallbacks intact so the full heal chain (Gemini → fallbacks) is exercised.

---

## 🔧 Adding New Page Locators

1. Add a `LOCATORS` dict to your Page Object class:

```python
class MyPage(BasePage):
    LOCATORS = {
        "my_element": {
            "description": "Describe what this element is",
            "primary":   {"type": "css",   "value": "#my-element"},
            "fallbacks": [
                {"type": "xpath", "value": "//div[@id='my-element']"},
                {"type": "text",  "value": "Button Label"},
            ],
        },
    }

    def __init__(self, page, test_name="unknown"):
        super().__init__(page, test_name, self.LOCATORS)
```

2. Use in any method — auto-heals on failure:

```python
element = self._find("my_element")
self._click("my_element")
self._fill("my_element", "text")
```

---

## 📋 Requirements

- Python 3.10+
- Playwright 1.44+
- Gemini API key (free tier at https://aistudio.google.com/apikey)
- Internet access to `parabank.parasoft.com`

---

## 🔒 Security Notes

- Never commit `.env` — it is listed in `.gitignore`
- Never share or hardcode your `GEMINI_API_KEY` in source files
- Rotate your key immediately if accidentally exposed
