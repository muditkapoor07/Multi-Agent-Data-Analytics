"""
agents/analyst.py
=================
Analyst Agent
-------------
Responsibilities:
  1. Receive a pandas DataFrame from the DataFetcherAgent.
  2. Run statistical analysis: descriptive stats, trends, correlations, anomalies.
  3. Return a rich analysis dictionary consumed by the VisualizerAgent and InsightWriterAgent.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


class AnalystAgent:
    """Performs statistical and exploratory analysis on a DataFrame."""

    def run(self, fetch_result: dict) -> dict:
        """
        Parameters
        ----------
        fetch_result : dict
            Output from DataFetcherAgent.run()

        Returns
        -------
        dict with keys:
            summary_stats   : dict  — descriptive statistics
            numeric_cols    : list
            categorical_cols: list
            date_cols       : list
            trends          : dict  — time-series trends per numeric column
            correlations    : dict  — correlation matrix (numeric columns only)
            anomalies       : list  — rows flagged as outliers
            top_values      : dict  — top-N value counts for categorical columns
            chart_hint      : str   — suggested chart type
            data_shape      : tuple
            error           : str | None
        """
        df: pd.DataFrame = fetch_result.get("dataframe", pd.DataFrame())

        if df.empty:
            return self._empty_result("DataFrame is empty — nothing to analyse.")

        logger.info("[Analyst] Analysing DataFrame: %d rows × %d cols.", *df.shape)

        df = self._infer_dtypes(df)

        numeric_cols     = list(df.select_dtypes(include="number").columns)
        categorical_cols = list(df.select_dtypes(include=["object", "category"]).columns)
        date_cols        = list(df.select_dtypes(include=["datetime", "datetimetz"]).columns)

        return {
            "summary_stats":    self._summary_stats(df, numeric_cols),
            "numeric_cols":     numeric_cols,
            "categorical_cols": categorical_cols,
            "date_cols":        date_cols,
            "trends":           self._detect_trends(df, date_cols, numeric_cols),
            "correlations":     self._correlations(df, numeric_cols),
            "anomalies":        self._detect_anomalies(df, numeric_cols),
            "top_values":       self._top_values(df, categorical_cols),
            "aggregations":     self._aggregations(df, numeric_cols, categorical_cols),
            "chart_hint":       self._suggest_chart(date_cols, numeric_cols, categorical_cols, df),
            "data_shape":       df.shape,
            "dataframe":        df,          # pass cleaned df downstream
            "error":            None,
        }

    # ── Statistical Helpers ───────────────────────────────────────────────────

    def _infer_dtypes(self, df: pd.DataFrame) -> pd.DataFrame:
        """Try to parse object columns that look like dates or numbers."""
        df = df.copy()
        for col in df.select_dtypes(include="object").columns:
            # Attempt numeric conversion
            converted = pd.to_numeric(df[col], errors="coerce")
            if converted.notna().sum() / max(len(df), 1) > 0.7:
                df[col] = converted
                continue
            # Attempt datetime conversion
            try:
                converted_dt = pd.to_datetime(df[col], errors="coerce", infer_datetime_format=True)
                if converted_dt.notna().sum() / max(len(df), 1) > 0.7:
                    df[col] = converted_dt
            except Exception:
                pass
        return df

    def _summary_stats(self, df: pd.DataFrame, numeric_cols: list) -> dict:
        if not numeric_cols:
            return {}
        stats = df[numeric_cols].describe().round(2)
        result: dict[str, Any] = {}
        for col in numeric_cols:
            col_stats = stats[col].to_dict()
            col_stats["median"]   = float(df[col].median())
            col_stats["skewness"] = float(df[col].skew())
            col_stats["kurtosis"] = float(df[col].kurt())
            result[col] = {k: (None if (isinstance(v, float) and np.isnan(v)) else v)
                           for k, v in col_stats.items()}
        return result

    def _detect_trends(self, df: pd.DataFrame, date_cols: list, numeric_cols: list) -> dict:
        """Compute period-over-period trends when a date column is present."""
        if not date_cols or not numeric_cols:
            return {}

        trends: dict[str, Any] = {}
        date_col = date_cols[0]

        try:
            df_sorted = df.sort_values(date_col)
            for num_col in numeric_cols[:5]:          # limit to 5 numeric cols
                series = df_sorted[num_col].dropna()
                if len(series) < 2:
                    continue
                first_half = series.iloc[: len(series) // 2].mean()
                second_half = series.iloc[len(series) // 2 :].mean()
                direction = (
                    "upward"   if second_half > first_half * 1.05 else
                    "downward" if second_half < first_half * 0.95 else
                    "stable"
                )
                pct_change = ((second_half - first_half) / max(abs(first_half), 1e-9)) * 100
                trends[num_col] = {
                    "direction":    direction,
                    "pct_change":   round(pct_change, 2),
                    "first_half_mean":  round(first_half, 2),
                    "second_half_mean": round(second_half, 2),
                }
        except Exception as exc:
            logger.warning("[Analyst] Trend detection failed: %s", exc)

        return trends

    def _correlations(self, df: pd.DataFrame, numeric_cols: list) -> dict:
        """Return pairwise Pearson correlations between numeric columns."""
        if len(numeric_cols) < 2:
            return {}
        try:
            corr_matrix = df[numeric_cols].corr().round(3)
            # Flatten to a list of significant pairs (|r| > 0.4)
            pairs: list[dict] = []
            cols = corr_matrix.columns.tolist()
            for i, c1 in enumerate(cols):
                for c2 in cols[i + 1 :]:
                    r = corr_matrix.loc[c1, c2]
                    if abs(r) > 0.4:
                        pairs.append({"col1": c1, "col2": c2, "r": r})
            return {
                "matrix": corr_matrix.to_dict(),
                "strong_pairs": sorted(pairs, key=lambda x: abs(x["r"]), reverse=True)[:10],
            }
        except Exception as exc:
            logger.warning("[Analyst] Correlation failed: %s", exc)
            return {}

    def _detect_anomalies(self, df: pd.DataFrame, numeric_cols: list) -> list[dict]:
        """Flag rows where any numeric value is beyond 3 standard deviations."""
        if not numeric_cols:
            return []
        anomalies: list[dict] = []
        try:
            for col in numeric_cols:
                series = df[col].dropna()
                if len(series) < 10:
                    continue
                mean, std = series.mean(), series.std()
                if std == 0:
                    continue
                outlier_mask = (df[col] - mean).abs() > 3 * std
                outlier_rows = df[outlier_mask]
                for _, row in outlier_rows.iterrows():
                    anomalies.append({
                        "column": col,
                        "value":  row[col],
                        "z_score": round((row[col] - mean) / std, 2),
                        "row":    row.to_dict(),
                    })
        except Exception as exc:
            logger.warning("[Analyst] Anomaly detection failed: %s", exc)

        return anomalies[:20]   # cap at 20 anomalies

    def _top_values(self, df: pd.DataFrame, categorical_cols: list, n: int = 10) -> dict:
        """Return top-N value counts for each categorical column."""
        result: dict[str, Any] = {}
        for col in categorical_cols[:6]:   # limit to 6 categorical cols
            vc = df[col].value_counts().head(n)
            result[col] = vc.to_dict()
        return result

    def _aggregations(self, df: pd.DataFrame, numeric_cols: list, categorical_cols: list) -> dict:
        """Group numeric columns by each categorical column and compute mean + count."""
        if not numeric_cols or not categorical_cols:
            return {}
        aggs: dict[str, Any] = {}
        try:
            for cat_col in categorical_cols[:3]:
                group = df.groupby(cat_col)[numeric_cols[:3]].agg(["mean", "count"]).round(2)
                aggs[cat_col] = group.to_dict()
        except Exception as exc:
            logger.warning("[Analyst] Aggregation failed: %s", exc)
        return aggs

    # ── Chart-type Heuristic ─────────────────────────────────────────────────

    def _suggest_chart(
        self,
        date_cols: list,
        numeric_cols: list,
        categorical_cols: list,
        df: pd.DataFrame,
    ) -> str:
        """Heuristic to suggest the best Plotly chart type."""
        if date_cols and numeric_cols:
            return "line"
        if categorical_cols and numeric_cols:
            n_cats = df[categorical_cols[0]].nunique() if categorical_cols else 0
            if n_cats <= 15:
                return "bar"
            return "treemap"
        if len(numeric_cols) >= 2:
            return "scatter"
        if len(numeric_cols) == 1:
            return "histogram"
        return "bar"

    # ── Utility ──────────────────────────────────────────────────────────────

    @staticmethod
    def _empty_result(message: str) -> dict:
        return {
            "summary_stats":    {},
            "numeric_cols":     [],
            "categorical_cols": [],
            "date_cols":        [],
            "trends":           {},
            "correlations":     {},
            "anomalies":        [],
            "top_values":       {},
            "aggregations":     {},
            "chart_hint":       "bar",
            "data_shape":       (0, 0),
            "dataframe":        pd.DataFrame(),
            "error":            message,
        }
