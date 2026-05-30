"""
run_tests.py
───────────────────────────────────────────────────────────────────
Convenience CLI runner — wraps pytest and then generates the
self-healing HTML summary alongside the standard pytest-html report.

Usage:
    python run_tests.py                    # all tests
    python run_tests.py --smoke            # smoke suite only
    python run_tests.py --regression       # regression only
    python run_tests.py --health-check     # locator probe (no pytest)
    python run_tests.py -k test_login      # pytest -k filter
    python run_tests.py --headed           # force headed browser
    python run_tests.py --workers 4        # parallel (pytest-xdist)
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

# ── Ensure project root is on path ──────────────────────────────
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

from utils.config_loader import settings
from utils.logger import get_logger
from utils.report_helper import generate_html_summary

log = get_logger("runner")


def _build_pytest_args(args: argparse.Namespace) -> list[str]:
    cmd = ["pytest"]

    if args.smoke:
        cmd += ["-m", "smoke"]
    elif args.regression:
        cmd += ["-m", "regression"]
    elif args.k:
        cmd += ["-k", args.k]

    if args.workers and args.workers > 1:
        cmd += [f"-n{args.workers}"]

    if args.headed:
        import os; os.environ["HEADLESS"] = "false"

    # Always produce HTML report
    report_path = settings.report_dir / "report.html"
    cmd += [f"--html={report_path}", "--self-contained-html"]

    cmd += ["--tb=short", "-v"]
    return cmd


def main() -> int:
    parser = argparse.ArgumentParser(description="ParaBank Self-Healing Test Runner")
    parser.add_argument("--smoke",       action="store_true", help="Run smoke tests only")
    parser.add_argument("--regression",  action="store_true", help="Run regression tests only")
    parser.add_argument("--health-check",action="store_true", help="Run locator health check (no pytest)")
    parser.add_argument("-k",            metavar="EXPR",      help="Pytest -k filter expression")
    parser.add_argument("--headed",      action="store_true", help="Force headed browser")
    parser.add_argument("--workers", "-n", type=int, default=1, help="Parallel workers (pytest-xdist)")
    args = parser.parse_args()

    # ── Locator health check ─────────────────────────────────────
    if args.health_check:
        from utils.locator_health_check import run_health_check
        results = run_health_check()
        return 0 if all(results.values()) else 1

    # ── pytest ───────────────────────────────────────────────────
    cmd = _build_pytest_args(args)
    log.info("Running: %s", " ".join(cmd))
    exit_code = subprocess.call(cmd, cwd=str(PROJECT_ROOT))

    # ── Generate self-healing HTML summary ───────────────────────
    csv_path = settings.failed_locators_csv
    if csv_path.exists():
        out_path = settings.report_dir / "self_healing_summary.html"
        generate_html_summary(csv_path, out_path)
        log.info("Reports ready:")
        log.info("  pytest-html         → %s", settings.report_dir / "report.html")
        log.info("  Self-Healing report → %s", out_path)
    else:
        log.info("No failed locators CSV found — skipping self-healing summary.")

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
