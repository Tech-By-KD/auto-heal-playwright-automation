# 🩹 ParaBank — Self-Healing Playwright Automation Framework

> **Python · Playwright · pytest · Ollama (qwen2.5:3b) · POM · Self-Healing · pytest-html · Allure**

---

## 📐 Architecture

```
parabank_automation/
│
├── .env                         ← credentials + LLM config (never commit)
├── pytest.ini                   ← pytest settings, log config, markers
├── run_tests.py                 ← one-command CLI runner
├── requirements.txt
│
├── config/
│   └── config.yaml              ← ALL locators (primary + fallbacks), timeouts, URLs
│
├── pages/                       ← Page Object Model
│   ├── base_page.py             ← BasePage: self-healing _find(), click, fill helpers
│   ├── login_page.py            ← LoginPage POM
│   └── dashboard_page.py        ← DashboardPage POM (post-login)
│
├── tests/
│   └── test_parabank_login.py   ← 6 pytest tests (smoke + regression)
│
├── utils/
│   ├── logger.py                ← Coloured dual-output logger (console + file)
│   ├── config_loader.py         ← .env + YAML → typed Settings singleton
│   ├── self_healer.py           ← ⭐ Self-Healing Engine (LLM + YAML fallback + CSV)
│   ├── screenshot_manager.py    ← Timestamped screenshots, failure capture
│   ├── report_helper.py         ← Allure helpers + standalone HTML summary generator
│   └── locator_health_check.py  ← Pre-run locator probe (no assertions)
│
├── conftest.py                  ← Fixtures, auto-screenshot on failure, report hooks
│
├── reports/                     ← pytest-html report.html + self_healing_summary.html
├── screenshots/                 ← Timestamped PNGs
└── logs/
    ├── session_YYYYMMDD_*.log   ← Full DEBUG log per session
    ├── pytest.log
    └── failed_locators.csv      ← Self-healing audit trail ⭐
```

---

## ⭐ Self-Healing Engine — How It Works

```
Playwright action called
        │
        ▼
[1] Try PRIMARY locator  ──── ✔ found ──────────────────► Execute action
        │ ✘ fail
        ▼
[2] Scrape page HTML → send to Ollama (qwen2.5:3b)
    Prompt: "This locator failed. Analyse the HTML.
             Suggest up to 5 alternative selectors."
        │
        ├── LLM returns candidates → try each in order
        │       ✔ first match ──────────────────────────► Execute + log to CSV
        │       ✘ all fail
        │
        ▼
[3] YAML fallback chain (config.yaml)
        ├── try fb[0], fb[1], … in order
        │       ✔ match ─────────────────────────────────► Execute + log to CSV
        │       ✘ all fail
        │
        ▼
[4] RuntimeError — test fails gracefully
    All attempts logged to  logs/failed_locators.csv
```

### `failed_locators.csv` columns

| Column | Description |
|--------|-------------|
| `timestamp` | ISO-8601 event time |
| `test_name` | pytest test function name |
| `locator_key` | YAML key (e.g. `login_username`) |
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
source .venv/bin/activate        # Windows: .venv\Scripts\activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
playwright install chromium
```

### 3. Start Ollama with qwen2.5:3b

```bash
# Install Ollama: https://ollama.com/download
ollama pull qwen2.5:3b
ollama serve                     # runs on http://localhost:11434
```

### 4. Configure `.env`

The `.env` is pre-configured:
```env
APP_URL=https://parabank.parasoft.com/parabank/index.htm?ConnType=JDBC
APP_USERNAME=KD
APP_PASSWORD=Test@123
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5:3b
```

### 5. Run tests

```bash
# All tests
python run_tests.py

# Smoke suite only
python run_tests.py --smoke

# Regression suite
python run_tests.py --regression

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
| Session log | `logs/session_*.log` | DEBUG-level full session transcript |
| Locator CSV | `logs/failed_locators.csv` | Machine-readable healing audit trail |

---

## 🏷️ pytest Markers

```bash
pytest -m smoke        # Fast sanity checks
pytest -m regression   # Full suite
pytest -m login        # Login-specific tests
pytest -m navigation   # Navigation/header tests
```

---

## 🔧 Adding New Locators

1. Add entry to `config/config.yaml` under `locators:`:
```yaml
my_new_element:
  description: "Describe what this element is"
  primary:
    type: "css"
    value: "#my-element"
  fallbacks:
    - type: "xpath"
      value: "//div[@id='my-element']"
    - type: "text"
      value: "Button Label"
```

2. Use in any Page Object:
```python
element = self._find("my_new_element")   # auto-heals on failure
self._click("my_new_element")
self._fill("my_new_element", "text")
```

---

## 🧪 Test Coverage

| Test | Marker | Description |
|------|--------|-------------|
| `test_login_page_loads` | smoke, login | Login form present |
| `test_successful_login` | smoke, login | Credentials accepted, header appears |
| `test_header_panel_visible` | regression | #headerPanel with customer BG |
| `test_left_menu_navigation` | regression, navigation | About Us, Services, Admin links |
| `test_button_menu_navigation` | regression, navigation | Home, About, Contact buttons |
| `test_full_navigation_suite` | smoke, regression, navigation | All 8 elements compound check |

---

## 📋 Requirements

- Python 3.10+
- Playwright 1.44+
- Ollama running locally with `qwen2.5:3b` pulled
- Internet access to `parabank.parasoft.com`
