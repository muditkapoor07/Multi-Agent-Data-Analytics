"""
agents/insight_writer.py
========================
Insight Writer Agent
--------------------
Responsibilities:
  1. Receive the full pipeline context: original query, SQL, analysis dict, chart type.
  2. Compose a rich prompt for Claude.
  3. Return a structured executive-level narrative with:
       - Key findings
       - Trend summary
       - Anomalies / risks
       - Actionable recommendations
"""

from __future__ import annotations

import json
import logging
from typing import Any

import platform
if platform.system() == "Windows":
    import truststore
    truststore.inject_into_ssl()
from openai import OpenAI
import pandas as pd

import config

logger = logging.getLogger(__name__)


# ─── Prompt Templates ────────────────────────────────────────────────────────

_SYSTEM_PROMPT = """You are a senior HR data analyst and business intelligence expert.
Your role is to translate raw data analysis into clear, concise, executive-level insights.

Output Format (strict JSON):
{
  "headline": "One-sentence key takeaway",
  "key_findings": ["finding 1", "finding 2", "finding 3"],
  "trend_summary": "2-3 sentences describing the dominant trend",
  "anomalies_risks": ["risk/anomaly 1", "risk/anomaly 2"],
  "recommendations": ["action 1", "action 2", "action 3"],
  "confidence": "high | medium | low",
  "data_quality_notes": "Any caveats about the data"
}

Guidelines:
- Be specific — include actual numbers, percentages, and department/region names.
- Use plain English — avoid jargon.
- Recommendations must be concrete and actionable.
- If data is insufficient for a section, use an empty list [] or "Insufficient data".
- Return ONLY the JSON object — no markdown fences, no extra text.
"""

_USER_PROMPT_TEMPLATE = """User Question: {question}

SQL Query Used:
{sql}

Data Summary ({rows} rows × {cols} columns):
{data_preview}

Statistical Analysis:
{analysis_summary}

Chart Type Selected: {chart_type}

Please generate the executive insight report."""


class InsightWriterAgent:
    """Uses Claude to write narrative executive insights from analysis data."""

    def __init__(self) -> None:
        self._client = OpenAI(api_key=config.GROQ_API_KEY, base_url=config.GROQ_BASE_URL)
        self._model  = config.GROQ_MODEL

    def run(
        self,
        original_query: str,
        fetch_result:   dict,
        analysis:       dict,
        viz_result:     dict,
    ) -> dict:
        """
        Parameters
        ----------
        original_query : str  — user's original natural-language question
        fetch_result   : dict — DataFetcherAgent output
        analysis       : dict — AnalystAgent output
        viz_result     : dict — VisualizerAgent output

        Returns
        -------
        dict with keys:
            headline             : str
            key_findings         : list[str]
            trend_summary        : str
            anomalies_risks      : list[str]
            recommendations      : list[str]
            confidence           : str
            data_quality_notes   : str
            raw_response         : str  — full Claude response text
            error                : str | None
        """
        df: pd.DataFrame = analysis.get("dataframe", pd.DataFrame())

        if df.empty:
            return self._empty_result("No data available for insight generation.")

        logger.info("[InsightWriter] Generating insights for: %s", original_query)

        prompt = self._build_prompt(
            question=original_query,
            sql=fetch_result.get("sql", ""),
            df=df,
            analysis=analysis,
            chart_type=viz_result.get("chart_type", "unknown"),
        )

        try:
            response = self._client.chat.completions.create(
                model=self._model,
                max_tokens=2048,
                messages=[
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user",   "content": prompt},
                ],
            )
            raw_text = response.choices[0].message.content.strip()
            parsed   = self._parse_response(raw_text)
            parsed["raw_response"] = raw_text
            parsed["error"]        = None
            return parsed

        except Exception as exc:
            logger.warning("[InsightWriter] AI insight generation failed — using fallback. Error: %s", exc)
            return self._fallback_insights(analysis)

    def _fallback_insights(self, analysis: dict) -> dict:
        """Generate rule-based insights when the AI API is unavailable."""
        trends   = analysis.get("trends", {})
        anomalies = analysis.get("anomalies", [])
        top_vals  = analysis.get("top_values", {})
        stats     = analysis.get("summary_stats", {})
        shape     = analysis.get("data_shape", (0, 0))

        findings = [f"Dataset contains {shape[0]} rows across {shape[1]} columns."]
        for col, t in list(trends.items())[:3]:
            findings.append(f"{col} shows a {t['direction']} trend ({t['pct_change']:+.1f}% change).")

        for col, vc in list(top_vals.items())[:2]:
            top = list(vc.items())[:1]
            if top:
                findings.append(f"Top {col}: {top[0][0]} ({top[0][1]} occurrences).")

        trend_texts = []
        for col, t in list(trends.items())[:2]:
            trend_texts.append(f"{col} moved {t['direction']} by {t['pct_change']:+.1f}%")
        trend_summary = ". ".join(trend_texts) + "." if trend_texts else "No clear trends detected."

        risks = [f"Outlier detected: {a['column']}={a['value']} (z={a['z_score']})" for a in anomalies[:3]]

        for col, s in list(stats.items())[:2]:
            mean = s.get("mean", 0)
            std  = s.get("std", 0)
            if std and mean and (std / mean) > 0.5:
                risks.append(f"High variability in {col} (CV={std/mean:.1f}).")

        return {
            "headline":           findings[0] if findings else "Analysis complete.",
            "key_findings":       findings[:4],
            "trend_summary":      trend_summary,
            "anomalies_risks":    risks[:3] if risks else ["No significant anomalies detected."],
            "recommendations":    [
                "Review departments with highest anomaly counts.",
                "Monitor trends highlighted in the chart over the next reporting period.",
                "Share findings with relevant department heads.",
            ],
            "confidence":         "medium",
            "data_quality_notes": "Insights generated using rule-based fallback (AI API unavailable).",
            "raw_response":       "",
            "error":              None,
        }

    # ── Prompt Builder ────────────────────────────────────────────────────────

    def _build_prompt(
        self,
        question:   str,
        sql:        str,
        df:         pd.DataFrame,
        analysis:   dict,
        chart_type: str,
    ) -> str:
        data_preview = self._format_data_preview(df)
        analysis_summary = self._format_analysis(analysis)

        return _USER_PROMPT_TEMPLATE.format(
            question=question,
            sql=sql or "N/A",
            rows=len(df),
            cols=len(df.columns),
            data_preview=data_preview,
            analysis_summary=analysis_summary,
            chart_type=chart_type,
        )

    @staticmethod
    def _format_data_preview(df: pd.DataFrame, max_rows: int = 10) -> str:
        """Return a markdown-table preview of the first N rows."""
        preview = df.head(max_rows)
        return preview.to_string(index=False, max_colwidth=40)

    @staticmethod
    def _format_analysis(analysis: dict) -> str:
        """Summarise key analysis results into a readable text block."""
        parts: list[str] = []

        stats = analysis.get("summary_stats", {})
        if stats:
            parts.append("Descriptive Statistics:")
            for col, s in list(stats.items())[:5]:
                parts.append(
                    f"  {col}: mean={s.get('mean','?')}, "
                    f"min={s.get('min','?')}, max={s.get('max','?')}, "
                    f"std={s.get('std','?')}"
                )

        trends = analysis.get("trends", {})
        if trends:
            parts.append("\nTrends Detected:")
            for col, t in list(trends.items())[:3]:
                parts.append(
                    f"  {col}: {t['direction']} trend "
                    f"({t['pct_change']:+.1f}% change)"
                )

        anomalies = analysis.get("anomalies", [])
        if anomalies:
            parts.append(f"\nAnomalies Found: {len(anomalies)} outlier(s) detected.")
            for a in anomalies[:3]:
                parts.append(
                    f"  {a['column']}={a['value']} (z={a['z_score']})"
                )

        top_vals = analysis.get("top_values", {})
        if top_vals:
            parts.append("\nTop Categories:")
            for col, vc in list(top_vals.items())[:3]:
                top3 = list(vc.items())[:3]
                parts.append(
                    f"  {col}: " + ", ".join(f"{k}={v}" for k, v in top3)
                )

        corrs = analysis.get("correlations", {})
        strong_pairs = corrs.get("strong_pairs", [])
        if strong_pairs:
            parts.append("\nStrong Correlations:")
            for pair in strong_pairs[:3]:
                parts.append(
                    f"  {pair['col1']} ↔ {pair['col2']} (r={pair['r']:.2f})"
                )

        return "\n".join(parts) if parts else "No detailed statistics available."

    # ── Response Parser ───────────────────────────────────────────────────────

    @staticmethod
    def _parse_response(text: str) -> dict:
        """Parse the JSON response from Claude into a clean dict."""
        defaults: dict[str, Any] = {
            "headline":           "Analysis complete.",
            "key_findings":       [],
            "trend_summary":      "",
            "anomalies_risks":    [],
            "recommendations":    [],
            "confidence":         "medium",
            "data_quality_notes": "",
        }

        # Strip accidental markdown fences
        text = text.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            text  = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])

        try:
            parsed = json.loads(text)
            # Merge with defaults to ensure all keys exist
            return {**defaults, **parsed}
        except json.JSONDecodeError:
            logger.warning("[InsightWriter] Could not parse JSON response — returning raw text.")
            defaults["headline"]  = text[:200] if text else "Insights generated."
            return defaults

    # ── Utilities ─────────────────────────────────────────────────────────────

    @staticmethod
    def _empty_result(message: str) -> dict:
        return {
            "headline":           "Insight generation failed.",
            "key_findings":       [],
            "trend_summary":      "",
            "anomalies_risks":    [],
            "recommendations":    [],
            "confidence":         "low",
            "data_quality_notes": "",
            "raw_response":       "",
            "error":              message,
        }
