"""
memory/ — Persistent query memory for the Multi-Agent Data Analytics System.

Stores past queries, generated SQL, analysis summaries, and insights
in a local SQLite database to enable:
  - Deduplication (skip running the exact same query twice)
  - History browsing
  - SQL refinement over time
"""

from .query_memory import QueryMemory

__all__ = ["QueryMemory"]
