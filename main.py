"""
main.py
=======
CLI entry point for the Multi-Agent Data Analytics System.

Usage
-----
  # Interactive REPL
  python main.py

  # Single query
  python main.py --query "Show attrition trend by department"

  # Run all demo queries
  python main.py --demo

  # Show query history
  python main.py --history

  # Test database connection
  python main.py --test-db
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from textwrap import indent

from orchestrator import Orchestrator
import config

# ─── Logging ─────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


# ─── Display Helpers ──────────────────────────────────────────────────────────

DIVIDER = "─" * 72


def print_result(result: dict) -> None:
    """Pretty-print a pipeline result to stdout."""
    print(f"\n{'═' * 72}")
    print(f"  Query: {result['query']}")
    print(f"{'═' * 72}\n")

    if result.get("error") and not result.get("sql"):
        print(f"  ERROR: {result['error']}\n")
        return

    # SQL
    print(f"{DIVIDER}")
    print("  SQL QUERY")
    print(DIVIDER)
    print(indent(result.get("sql", "N/A"), "  "))
    print()

    # Data Preview
    print(DIVIDER)
    print(f"  DATA PREVIEW  ({result.get('row_count', 0)} rows total)")
    print(DIVIDER)
    print(indent(result.get("data_preview", "No data."), "  "))
    print()

    # Chart
    print(DIVIDER)
    print(f"  CHART  (type: {result.get('chart_type', 'N/A')})")
    print(DIVIDER)
    chart_path = result.get("chart_path", "")
    if chart_path:
        print(f"  Saved to: {chart_path}")
    else:
        print("  Chart not saved (kaleido may not be installed).")
    print()

    # Insights
    print(DIVIDER)
    print("  EXECUTIVE INSIGHTS")
    print(DIVIDER)

    headline = result.get("headline", "")
    if headline:
        print(f"\n  HEADLINE: {headline}\n")

    findings = result.get("key_findings", [])
    if findings:
        print("  KEY FINDINGS:")
        for f in findings:
            print(f"    • {f}")
        print()

    trend = result.get("trend_summary", "")
    if trend:
        print(f"  TRENDS:\n  {trend}\n")

    risks = result.get("anomalies_risks", [])
    if risks:
        print("  RISKS / ANOMALIES:")
        for r in risks:
            print(f"    ⚠  {r}")
        print()

    recs = result.get("recommendations", [])
    if recs:
        print("  RECOMMENDATIONS:")
        for i, rec in enumerate(recs, 1):
            print(f"    {i}. {rec}")
        print()

    meta_parts = [
        f"confidence={result.get('confidence', '?')}",
        f"time={result.get('execution_ms', 0)}ms",
    ]
    if result.get("from_cache"):
        meta_parts.append("source=cache")
    if result.get("error"):
        meta_parts.append(f"error={result['error']}")

    print(f"  [{' | '.join(meta_parts)}]")
    print()


# ─── REPL ─────────────────────────────────────────────────────────────────────

def repl(orchestrator: Orchestrator) -> None:
    """Interactive query REPL."""
    print("\n" + "═" * 72)
    print("  MULTI-AGENT DATA ANALYTICS SYSTEM")
    print("  Type a natural-language question, 'history', or 'exit'.")
    print("═" * 72 + "\n")

    while True:
        try:
            query = input("  Query > ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n  Goodbye.")
            break

        if not query:
            continue

        if query.lower() in ("exit", "quit", "q"):
            print("\n  Goodbye.")
            break

        if query.lower() == "history":
            _print_history(orchestrator)
            continue

        if query.lower() == "stats":
            stats = orchestrator.memory_stats()
            print(f"\n  Memory stats: {json.dumps(stats, indent=2)}\n")
            continue

        result = orchestrator.run(query)
        print_result(result)


# ─── History ──────────────────────────────────────────────────────────────────

def _print_history(orchestrator: Orchestrator) -> None:
    history = orchestrator.get_history(20)
    if not history:
        print("\n  No query history yet.\n")
        return
    print(f"\n  {'#':<4}  {'Query':<45}  {'Rows':<6}  {'Time'}")
    print(f"  {'─'*4}  {'─'*45}  {'─'*6}  {'─'*20}")
    for i, h in enumerate(history, 1):
        q   = (h["natural_query"] or "")[:43]
        rc  = h.get("row_count", 0)
        ts  = (h.get("created_at") or "")[:19]
        print(f"  {i:<4}  {q:<45}  {rc:<6}  {ts}")
    print()


# ─── CLI Entry ────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Multi-Agent Data Analytics System CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--query", "-q", type=str,
        help="Run a single natural-language query and exit.",
    )
    parser.add_argument(
        "--demo", action="store_true",
        help="Run all built-in demo queries.",
    )
    parser.add_argument(
        "--history", action="store_true",
        help="Print recent query history and exit.",
    )
    parser.add_argument(
        "--test-db", action="store_true",
        help="Test the database connection and exit.",
    )
    parser.add_argument(
        "--force-refresh", action="store_true",
        help="Bypass the query cache.",
    )
    parser.add_argument(
        "--no-memory", action="store_true",
        help="Disable query memory/cache for this run.",
    )
    parser.add_argument(
        "--json-output", action="store_true",
        help="Print result as raw JSON (useful for scripting).",
    )
    args = parser.parse_args()

    orchestrator = Orchestrator(use_memory=not args.no_memory)

    # ── --test-db ─────────────────────────────────────────────────────────────
    if args.test_db:
        ok = orchestrator.test_db_connection()
        if ok:
            print("  Database connection: OK")
            sys.exit(0)
        else:
            print("  Database connection: FAILED — check your .env settings.")
            sys.exit(1)

    # ── --history ─────────────────────────────────────────────────────────────
    if args.history:
        _print_history(orchestrator)
        sys.exit(0)

    # ── --demo ────────────────────────────────────────────────────────────────
    if args.demo:
        for query in config.DAILY_REPORT_QUERIES:
            result = orchestrator.run(query, force_refresh=args.force_refresh)
            if args.json_output:
                # serialise without the Plotly figure object
                safe = {k: v for k, v in result.items() if k != "figure"}
                print(json.dumps(safe, indent=2, default=str))
            else:
                print_result(result)
        sys.exit(0)

    # ── --query ───────────────────────────────────────────────────────────────
    if args.query:
        result = orchestrator.run(args.query, force_refresh=args.force_refresh)
        if args.json_output:
            safe = {k: v for k, v in result.items() if k != "figure"}
            print(json.dumps(safe, indent=2, default=str))
        else:
            print_result(result)
        sys.exit(0)

    # ── Interactive REPL ──────────────────────────────────────────────────────
    repl(orchestrator)


if __name__ == "__main__":
    main()
