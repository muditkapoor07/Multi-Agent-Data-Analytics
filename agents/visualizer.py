"""
agents/visualizer.py
====================
Visualizer Agent
----------------
Responsibilities:
  1. Receive the cleaned DataFrame + analysis dict from the AnalystAgent.
  2. Intelligently choose the best Plotly chart type.
  3. Render a fully styled, interactive Plotly figure.
  4. Return:
       - The Plotly Figure object (for Streamlit / API JSON)
       - A base64-encoded PNG (for email reports, PDF export)
       - The chart type that was used
"""

from __future__ import annotations

import base64
import io
import logging
import os
from datetime import datetime
from typing import Optional

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio

import config

logger = logging.getLogger(__name__)

# Default Plotly theme
pio.templates.default = "plotly_white"

# Corporate colour palette
COLOUR_PALETTE = [
    "#2E86AB", "#A23B72", "#F18F01", "#C73E1D",
    "#3B1F2B", "#44BBA4", "#E94F37", "#393E41",
]


class VisualizerAgent:
    """Generates styled Plotly charts from analysis results."""

    def run(self, analysis: dict, original_query: str = "") -> dict:
        """
        Parameters
        ----------
        analysis        : dict — output from AnalystAgent.run()
        original_query  : str  — the user's original question (used as subtitle)

        Returns
        -------
        dict with keys:
            figure        : plotly.graph_objects.Figure
            chart_type    : str
            chart_base64  : str   — PNG encoded as base64
            chart_path    : str   — path to saved PNG file
            error         : str | None
        """
        df: pd.DataFrame = analysis.get("dataframe", pd.DataFrame())
        chart_hint       = analysis.get("chart_hint", "bar")

        if df.empty:
            return self._error_result("No data to visualise.")

        numeric_cols     = analysis.get("numeric_cols",     [])
        categorical_cols = analysis.get("categorical_cols", [])
        date_cols        = analysis.get("date_cols",        [])

        logger.info("[Visualizer] chart_hint=%s | cols: num=%s cat=%s date=%s",
                    chart_hint, numeric_cols, categorical_cols, date_cols)

        try:
            fig, chart_type = self._build_chart(
                df, chart_hint, numeric_cols, categorical_cols, date_cols, original_query
            )
            fig = self._apply_style(fig, original_query, chart_type)

            chart_base64 = self._fig_to_base64(fig)
            chart_path   = self._save_chart(fig)

            return {
                "figure":       fig,
                "chart_type":   chart_type,
                "chart_base64": chart_base64,
                "chart_path":   chart_path,
                "error":        None,
            }
        except Exception as exc:
            logger.exception("[Visualizer] Chart generation failed.")
            return self._error_result(str(exc))

    # ── Chart Builders ────────────────────────────────────────────────────────

    def _build_chart(
        self,
        df: pd.DataFrame,
        hint: str,
        numeric_cols: list,
        categorical_cols: list,
        date_cols: list,
        query: str,
    ) -> tuple[go.Figure, str]:
        """Dispatch to the right chart builder based on the hint."""
        builders = {
            "line":      self._line_chart,
            "bar":       self._bar_chart,
            "histogram": self._histogram,
            "scatter":   self._scatter,
            "treemap":   self._treemap,
            "heatmap":   self._heatmap,
            "pie":       self._pie_chart,
        }
        builder = builders.get(hint, self._bar_chart)
        return builder(df, numeric_cols, categorical_cols, date_cols)

    def _line_chart(self, df, numeric_cols, categorical_cols, date_cols) -> tuple:
        date_col = date_cols[0] if date_cols else df.columns[0]
        y_cols   = numeric_cols[:4] if numeric_cols else [df.columns[-1]]
        color    = categorical_cols[0] if categorical_cols else None

        if color and len(numeric_cols) == 1:
            fig = px.line(
                df, x=date_col, y=numeric_cols[0], color=color,
                color_discrete_sequence=COLOUR_PALETTE,
            )
        else:
            fig = go.Figure()
            for i, y in enumerate(y_cols):
                fig.add_trace(go.Scatter(
                    x=df[date_col], y=df[y],
                    name=y, mode="lines+markers",
                    line=dict(color=COLOUR_PALETTE[i % len(COLOUR_PALETTE)], width=2),
                ))
        return fig, "line"

    def _bar_chart(self, df, numeric_cols, categorical_cols, date_cols) -> tuple:
        x_col = (
            categorical_cols[0] if categorical_cols else
            date_cols[0]        if date_cols        else
            df.columns[0]
        )
        y_col  = numeric_cols[0] if numeric_cols else df.columns[-1]
        color  = categorical_cols[1] if len(categorical_cols) > 1 else None

        # Aggregate if too many rows
        if df[x_col].nunique() > 30:
            agg_df = df.groupby(x_col)[y_col].sum().reset_index()
            agg_df = agg_df.nlargest(20, y_col)
        else:
            agg_df = df

        fig = px.bar(
            agg_df, x=x_col, y=y_col, color=color,
            color_discrete_sequence=COLOUR_PALETTE,
            text_auto=".2s",
        )
        fig.update_traces(textposition="outside")
        return fig, "bar"

    def _histogram(self, df, numeric_cols, categorical_cols, date_cols) -> tuple:
        col   = numeric_cols[0] if numeric_cols else df.columns[0]
        color = categorical_cols[0] if categorical_cols else None
        fig   = px.histogram(
            df, x=col, color=color,
            nbins=30, opacity=0.8,
            color_discrete_sequence=COLOUR_PALETTE,
            marginal="box",
        )
        return fig, "histogram"

    def _scatter(self, df, numeric_cols, categorical_cols, date_cols) -> tuple:
        x_col  = numeric_cols[0] if len(numeric_cols) > 0 else df.columns[0]
        y_col  = numeric_cols[1] if len(numeric_cols) > 1 else df.columns[-1]
        color  = categorical_cols[0] if categorical_cols else None
        size   = numeric_cols[2]     if len(numeric_cols) > 2 else None
        fig    = px.scatter(
            df, x=x_col, y=y_col, color=color, size=size,
            color_discrete_sequence=COLOUR_PALETTE,
            trendline="ols",
        )
        return fig, "scatter"

    def _treemap(self, df, numeric_cols, categorical_cols, date_cols) -> tuple:
        path   = categorical_cols[:2] if len(categorical_cols) >= 2 else categorical_cols[:1]
        values = numeric_cols[0] if numeric_cols else None
        fig    = px.treemap(
            df, path=path, values=values,
            color=values,
            color_continuous_scale="Blues",
        )
        return fig, "treemap"

    def _heatmap(self, df, numeric_cols, categorical_cols, date_cols) -> tuple:
        if len(numeric_cols) >= 2:
            corr = df[numeric_cols].corr().round(2)
            fig  = px.imshow(
                corr, text_auto=True,
                color_continuous_scale="RdBu_r",
                zmin=-1, zmax=1,
            )
        else:
            return self._bar_chart(df, numeric_cols, categorical_cols, date_cols)
        return fig, "heatmap"

    def _pie_chart(self, df, numeric_cols, categorical_cols, date_cols) -> tuple:
        names  = categorical_cols[0] if categorical_cols else df.columns[0]
        values = numeric_cols[0]     if numeric_cols     else df.columns[-1]

        agg_df = df.groupby(names)[values].sum().reset_index()
        fig    = px.pie(
            agg_df, names=names, values=values,
            color_discrete_sequence=COLOUR_PALETTE,
            hole=0.35,
        )
        fig.update_traces(textinfo="percent+label")
        return fig, "pie"

    # ── Styling ───────────────────────────────────────────────────────────────

    def _apply_style(self, fig: go.Figure, query: str, chart_type: str) -> go.Figure:
        title = self._make_title(query)
        fig.update_layout(
            title=dict(
                text=title,
                font=dict(size=18, family="Inter, Arial, sans-serif"),
                x=0.04,
            ),
            font=dict(family="Inter, Arial, sans-serif", size=12),
            plot_bgcolor="#FAFAFA",
            paper_bgcolor="#FFFFFF",
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=-0.25,
                xanchor="center",
                x=0.5,
            ),
            margin=dict(l=60, r=40, t=80, b=80),
            colorway=COLOUR_PALETTE,
        )
        # Gridlines
        fig.update_xaxes(showgrid=False, zeroline=False)
        fig.update_yaxes(showgrid=True,  gridcolor="#EBEBEB", zeroline=False)
        return fig

    @staticmethod
    def _make_title(query: str) -> str:
        if not query:
            return "Data Analysis"
        title = query.strip().rstrip("?.")
        return title[:80] + ("…" if len(title) > 80 else "")

    # ── Export Helpers ────────────────────────────────────────────────────────

    @staticmethod
    def _fig_to_base64(fig: go.Figure) -> str:
        """Render figure as PNG and return base64 string."""
        try:
            img_bytes = fig.to_image(format="png", width=1200, height=600, scale=2)
            return base64.b64encode(img_bytes).decode("utf-8")
        except Exception as exc:
            logger.warning("[Visualizer] PNG export failed (kaleido may be missing): %s", exc)
            return ""

    @staticmethod
    def _save_chart(fig: go.Figure) -> str:
        """Save chart as PNG file and return the path."""
        os.makedirs(config.CHARTS_DIR, exist_ok=True)
        timestamp  = datetime.now().strftime("%Y%m%d_%H%M%S")
        chart_path = os.path.join(config.CHARTS_DIR, f"chart_{timestamp}.png")
        try:
            fig.write_image(chart_path, width=1200, height=600, scale=2)
            logger.info("[Visualizer] Chart saved to %s", chart_path)
        except Exception as exc:
            logger.warning("[Visualizer] Could not save chart PNG: %s", exc)
            chart_path = ""
        return chart_path

    @staticmethod
    def _error_result(message: str) -> dict:
        return {
            "figure":       None,
            "chart_type":   "none",
            "chart_base64": "",
            "chart_path":   "",
            "error":        message,
        }
