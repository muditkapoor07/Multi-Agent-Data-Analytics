"""
orchestrator.py
===============
Central Orchestrator — coordinates all four agents in sequence.

Pipeline:
  User Query
      ↓
  [DataFetcherAgent]  → SQL + DataFrame
      ↓
  [AnalystAgent]      → statistical analysis + chart hint
      ↓
  [VisualizerAgent]   → Plotly figure + PNG
      ↓
  [InsightWriterAgent]→ executive narrative
      ↓
  Final combined result dict
"""

from __future__ import annotations

import logging
import time
from typing import Optional

from agents import (
    DataFetcherAgent,
    AnalystAgent,
    VisualizerAgent,
    InsightWriterAgent,
)
from memory import QueryMemory

logger = logging.getLogger(__name__)


class Orchestrator:
    """Coordinates the multi-agent analytics pipeline."""

    def __init__(self, use_memory: bool = True) -> None:
        self._fetcher       = DataFetcherAgent()
        self._analyst       = AnalystAgent()
        self._visualizer    = VisualizerAgent()
        self._insight_writer = InsightWriterAgent()
        self._memory        = QueryMemory() if use_memory else None

    # ── Main Entry Point ──────────────────────────────────────────────────────

    def run(self, query: str, force_refresh: bool = False) -> dict:
        """
        Execute the full analytics pipeline for a natural-language query.

        Parameters
        ----------
        query         : str   — natural-language question
        force_refresh : bool  — if True, ignore cached results

        Returns
        -------
        dict with keys:
            query          : str   — original query
            sql            : str
            data_preview   : str   — first 10 rows as markdown table
            row_count      : int
            chart_type     : str
            figure         : plotly.Figure | None
            chart_base64   : str   — PNG as base64
            chart_path     : str
            headline       : str
            key_findings   : list[str]
            trend_summary  : str
            anomalies_risks: list[str]
            recommendations: list[str]
            confidence     : str
            data_quality_notes: str
            execution_ms   : int
            from_cache     : bool
            error          : str | None
        """
        logger.info("=" * 60)
        logger.info("[Orchestrator] Starting pipeline for: %s", query)

        start_ms = int(time.time() * 1000)

        # ── Check cache ───────────────────────────────────────────────────────
        if self._memory and not force_refresh:
            cached = self._memory.get_cached(query)
            if cached:
                logger.info("[Orchestrator] Cache hit — returning stored result.")
                return self._from_cache(cached, query)

        # ── Stage 1: Data Fetcher ─────────────────────────────────────────────
        logger.info("[Orchestrator] Stage 1 — DataFetcherAgent")
        fetch_result = self._fetcher.run(query)

        if fetch_result.get("error"):
            return self._pipeline_error(query, fetch_result["error"], fetch_result.get("sql", ""))

        if fetch_result["dataframe"].empty:
            return self._pipeline_error(
                query,
                "Query returned no data. Try rephrasing the question.",
                fetch_result.get("sql", ""),
            )

        # ── Stage 2: Analyst ──────────────────────────────────────────────────
        logger.info("[Orchestrator] Stage 2 — AnalystAgent")
        analysis = self._analyst.run(fetch_result)

        if analysis.get("error"):
            logger.warning("[Orchestrator] Analysis warning: %s", analysis["error"])

        # ── Stage 3: Visualizer ───────────────────────────────────────────────
        logger.info("[Orchestrator] Stage 3 — VisualizerAgent")
        viz_result = self._visualizer.run(analysis, original_query=query)

        if viz_result.get("error"):
            logger.warning("[Orchestrator] Visualization warning: %s", viz_result["error"])

        # ── Stage 4: Insight Writer ───────────────────────────────────────────
        logger.info("[Orchestrator] Stage 4 — InsightWriterAgent")
        insights = self._insight_writer.run(query, fetch_result, analysis, viz_result)

        # ── Assemble final result ─────────────────────────────────────────────
        execution_ms = int(time.time() * 1000) - start_ms
        df = analysis.get("dataframe", fetch_result["dataframe"])

        result = {
            "query":              query,
            "sql":                fetch_result["sql"],
            "data_preview":       df.head(10).to_string(index=False, max_colwidth=30),
            "row_count":          fetch_result["row_count"],
            "chart_type":         viz_result.get("chart_type", "unknown"),
            "figure":             viz_result.get("figure"),
            "chart_base64":       viz_result.get("chart_base64", ""),
            "chart_path":         viz_result.get("chart_path", ""),
            "headline":           insights.get("headline", ""),
            "key_findings":       insights.get("key_findings", []),
            "trend_summary":      insights.get("trend_summary", ""),
            "anomalies_risks":    insights.get("anomalies_risks", []),
            "recommendations":    insights.get("recommendations", []),
            "confidence":         insights.get("confidence", "medium"),
            "data_quality_notes": insights.get("data_quality_notes", ""),
            "execution_ms":       execution_ms,
            "from_cache":         False,
            "error":              insights.get("error"),
        }

        # ── Persist to memory ─────────────────────────────────────────────────
        if self._memory:
            self._memory.save(
                natural_query=query,
                sql=fetch_result["sql"],
                row_count=fetch_result["row_count"],
                chart_type=viz_result.get("chart_type", ""),
                headline=insights.get("headline", ""),
                insights=insights,
                execution_ms=execution_ms,
            )

        logger.info(
            "[Orchestrator] Pipeline complete in %dms — %d rows, chart=%s",
            execution_ms, fetch_result["row_count"], viz_result.get("chart_type"),
        )
        return result

    # ── Batch Mode ────────────────────────────────────────────────────────────

    def run_batch(self, queries: list[str]) -> list[dict]:
        """Run multiple queries sequentially and return a list of results."""
        results = []
        for i, query in enumerate(queries, 1):
            logger.info("[Orchestrator] Batch %d/%d: %s", i, len(queries), query)
            result = self.run(query)
            results.append(result)
        return results

    # ── Utilities ─────────────────────────────────────────────────────────────

    def get_history(self, limit: int = 20) -> list[dict]:
        """Return recent query history from memory."""
        if self._memory:
            return self._memory.get_history(limit)
        return []

    def memory_stats(self) -> dict:
        """Return memory usage statistics."""
        if self._memory:
            return self._memory.stats()
        return {"error": "Memory is disabled."}

    def test_db_connection(self) -> bool:
        """Verify the database is reachable."""
        return self._fetcher.test_connection()

    # ── Private ───────────────────────────────────────────────────────────────

    @staticmethod
    def _pipeline_error(query: str, message: str, sql: str = "") -> dict:
        logger.error("[Orchestrator] Pipeline error: %s", message)
        return {
            "query":              query,
            "sql":                sql,
            "data_preview":       "",
            "row_count":          0,
            "chart_type":         "none",
            "figure":             None,
            "chart_base64":       "",
            "chart_path":         "",
            "headline":           "Pipeline Error",
            "key_findings":       [],
            "trend_summary":      "",
            "anomalies_risks":    [],
            "recommendations":    [],
            "confidence":         "low",
            "data_quality_notes": "",
            "execution_ms":       0,
            "from_cache":         False,
            "error":              message,
        }

    @staticmethod
    def _from_cache(cached: dict, query: str) -> dict:
        insights = cached.get("insights", {})
        return {
            "query":              query,
            "sql":                cached.get("sql", ""),
            "data_preview":       "(cached — no live data preview)",
            "row_count":          cached.get("row_count", 0),
            "chart_type":         cached.get("chart_type", ""),
            "figure":             None,          # figure not stored in cache
            "chart_base64":       "",
            "chart_path":         "",
            "headline":           cached.get("headline", ""),
            "key_findings":       insights.get("key_findings", []),
            "trend_summary":      insights.get("trend_summary", ""),
            "anomalies_risks":    insights.get("anomalies_risks", []),
            "recommendations":    insights.get("recommendations", []),
            "confidence":         insights.get("confidence", "medium"),
            "data_quality_notes": insights.get("data_quality_notes", ""),
            "execution_ms":       0,
            "from_cache":         True,
            "error":              None,
        }
