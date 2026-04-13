"""
background_agent.py
===================
Option B: Background Agent — always-on mode.

Features
--------
* Runs a scheduled daily analytics report (configurable cron expression).
* Optionally monitors the database for table-row changes and triggers
  analysis when significant changes are detected.
* Saves reports as JSON files in the reports/ directory.
* Sends results to stdout / log (add email/Slack/webhook as needed).

Usage
-----
  # Run now (blocking loop)
  python background_agent.py

  # Run a single immediate report then exit
  python background_agent.py --run-now

  # Run with custom cron schedule
  python background_agent.py --schedule "0 9 * * *"
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import signal
import sys
import time
from datetime import datetime, timezone
from typing import Optional

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from orchestrator import Orchestrator
import config

# ─── Logging ─────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


class BackgroundAgent:
    """Continuously-running agent that generates scheduled analytics reports."""

    def __init__(self, schedule: str = config.REPORT_SCHEDULE) -> None:
        self._orchestrator = Orchestrator(use_memory=True)
        self._schedule     = schedule
        self._scheduler    = BlockingScheduler(timezone="UTC")
        os.makedirs(config.REPORTS_DIR, exist_ok=True)

    # ── Public API ────────────────────────────────────────────────────────────

    def run_now(self) -> list[dict]:
        """Execute the daily report immediately and return results."""
        logger.info("[BackgroundAgent] Running report NOW.")
        return self._generate_daily_report()

    def start(self) -> None:
        """Start the scheduler in a blocking loop."""
        logger.info("[BackgroundAgent] Starting scheduler with cron: %s", self._schedule)

        # Parse the 5-part cron expression
        try:
            parts = self._schedule.strip().split()
            if len(parts) != 5:
                raise ValueError(f"Expected 5-part cron, got: {self._schedule}")
            minute, hour, day, month, day_of_week = parts
            trigger = CronTrigger(
                minute=minute, hour=hour,
                day=day, month=month, day_of_week=day_of_week,
                timezone="UTC",
            )
        except Exception as exc:
            logger.error("[BackgroundAgent] Invalid cron expression '%s': %s", self._schedule, exc)
            sys.exit(1)

        self._scheduler.add_job(
            func=self._generate_daily_report,
            trigger=trigger,
            id="daily_report",
            name="Daily Analytics Report",
            max_instances=1,
            coalesce=True,
        )

        # Also add a DB change-monitoring job every 120 minutes
        self._scheduler.add_job(
            func=self._check_db_changes,
            trigger="interval",
            minutes=120,
            id="db_monitor",
            name="DB Change Monitor",
            max_instances=1,
        )

        # Graceful shutdown on SIGTERM / SIGINT
        signal.signal(signal.SIGTERM, self._shutdown)
        signal.signal(signal.SIGINT,  self._shutdown)

        logger.info(
            "[BackgroundAgent] Scheduler started. Daily report at cron '%s' (UTC). "
            "Press Ctrl+C to stop.",
            self._schedule,
        )

        try:
            self._scheduler.start()
        except (KeyboardInterrupt, SystemExit):
            logger.info("[BackgroundAgent] Stopping scheduler.")
            self._scheduler.shutdown(wait=False)

    # ── Private — Report Generation ───────────────────────────────────────────

    def _generate_daily_report(self) -> list[dict]:
        """Run all daily report queries and persist the results."""
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        logger.info("[BackgroundAgent] Generating daily report (%s)…", timestamp)

        results: list[dict] = []
        for query in config.DAILY_REPORT_QUERIES:
            logger.info("[BackgroundAgent]   Running: %s", query)
            try:
                result = self._orchestrator.run(query, force_refresh=True)
                results.append(self._serialisable(result))
            except Exception as exc:
                logger.exception("[BackgroundAgent] Query failed: %s — %s", query, exc)
                results.append({"query": query, "error": str(exc)})

        report = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "schedule":     self._schedule,
            "query_count":  len(results),
            "results":      results,
        }

        # Save to disk
        report_path = os.path.join(config.REPORTS_DIR, f"report_{timestamp}.json")
        with open(report_path, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2, ensure_ascii=False, default=str)

        logger.info(
            "[BackgroundAgent] Report saved to %s  (%d queries)",
            report_path, len(results)
        )

        # Hook point — add email / Slack / webhook notification here
        self._notify(report_path, results)

        return results

    # ── Private — DB Change Monitor ───────────────────────────────────────────

    def _check_db_changes(self) -> None:
        """
        Lightweight check for significant DB changes.
        Currently checks if the attrition table has grown since the last check.
        Extend with your own change-detection logic.
        """
        try:
            from sqlalchemy import create_engine, text
            engine = create_engine(config.DATABASE_URL)
            with engine.connect() as conn:
                count = conn.execute(
                    text("SELECT COUNT(*) FROM attrition")
                ).scalar()

            state_file = os.path.join(config.REPORTS_DIR, ".last_attrition_count")
            last_count = 0
            if os.path.exists(state_file):
                with open(state_file) as f:
                    last_count = int(f.read().strip() or "0")

            if count != last_count:
                delta = count - last_count
                logger.info(
                    "[BackgroundAgent] Attrition table changed: %d → %d (%+d rows). "
                    "Triggering incremental report.",
                    last_count, count, delta,
                )
                # Trigger just the attrition query
                self._orchestrator.run("Show attrition trend by department", force_refresh=True)

            with open(state_file, "w") as f:
                f.write(str(count))

        except Exception as exc:
            logger.warning("[BackgroundAgent] DB change check skipped: %s", exc)

    # ── Notification Hook ─────────────────────────────────────────────────────

    @staticmethod
    def _notify(report_path: str, results: list[dict]) -> None:
        """
        Placeholder notification hook.
        Replace with email (smtplib), Slack webhook, or Teams webhook as needed.
        """
        error_count = sum(1 for r in results if r.get("error"))
        logger.info(
            "[BackgroundAgent] NOTIFICATION: report ready at %s "
            "(%d/%d queries succeeded)",
            report_path, len(results) - error_count, len(results),
        )

    # ── Shutdown ──────────────────────────────────────────────────────────────

    def _shutdown(self, signum, frame) -> None:
        logger.info("[BackgroundAgent] Signal %s received — shutting down…", signum)
        self._scheduler.shutdown(wait=False)
        sys.exit(0)

    # ── Utility ───────────────────────────────────────────────────────────────

    @staticmethod
    def _serialisable(result: dict) -> dict:
        """Strip non-JSON-serialisable fields (Plotly Figure)."""
        return {k: v for k, v in result.items() if k != "figure"}


# ─── CLI ─────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Multi-Agent Data Analytics — Background Agent",
    )
    parser.add_argument(
        "--run-now", action="store_true",
        help="Execute the daily report immediately and exit.",
    )
    parser.add_argument(
        "--schedule", type=str, default=config.REPORT_SCHEDULE,
        help="Cron expression for scheduled runs (default: from config).",
    )
    args = parser.parse_args()

    agent = BackgroundAgent(schedule=args.schedule)

    if args.run_now:
        results = agent.run_now()
        print(f"\n  Report complete — {len(results)} queries processed.")
        for r in results:
            q   = r.get("query", "?")
            rc  = r.get("row_count", 0)
            err = r.get("error", "")
            status = f"✓ {rc} rows" if not err else f"✗ {err}"
            print(f"    {q[:55]:<55}  {status}")
        sys.exit(0)

    agent.start()


if __name__ == "__main__":
    main()
