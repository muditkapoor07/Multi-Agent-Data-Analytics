"""
agents/ — Specialized AI agents for the Multi-Agent Data Analytics System.

Agents:
  DataFetcherAgent   — converts NL query → SQL, executes against DB, returns DataFrame
  AnalystAgent       — performs statistical analysis, trend/anomaly detection
  VisualizerAgent    — generates Plotly charts with auto chart-type selection
  InsightWriterAgent — produces executive-level narrative insights via Claude
"""

from .data_fetcher   import DataFetcherAgent
from .analyst        import AnalystAgent
from .visualizer     import VisualizerAgent
from .insight_writer import InsightWriterAgent

__all__ = [
    "DataFetcherAgent",
    "AnalystAgent",
    "VisualizerAgent",
    "InsightWriterAgent",
]
