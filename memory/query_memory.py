"""
memory/query_memory.py
======================
SQLite-based persistent memory for the Multi-Agent Data Analytics System.

Schema
------
query_history
    id              INTEGER PRIMARY KEY
    query_hash      TEXT UNIQUE         — SHA-256 of the normalised NL query
    natural_query   TEXT                — original user query
    sql             TEXT                — generated SQL
    row_count       INTEGER
    chart_type      TEXT
    headline        TEXT                — one-line insight headline
    insights_json   TEXT                — full InsightWriter JSON
    created_at      TEXT                — ISO-8601 timestamp
    execution_ms    INTEGER             — query + analysis runtime in ms
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sqlite3
from datetime import datetime, timezone
from typing import Optional

import config

logger = logging.getLogger(__name__)


class QueryMemory:
    """Thread-safe SQLite-backed memory store for analytics queries."""

    def __init__(self, db_path: Optional[str] = None) -> None:
        self._db_path = db_path or config.MEMORY_DB_PATH
        os.makedirs(os.path.dirname(self._db_path) or ".", exist_ok=True)
        self._init_db()

    # ── Public API ────────────────────────────────────────────────────────────

    def is_cached(self, natural_query: str) -> bool:
        """Return True if this (normalised) query is already in memory."""
        qhash = self._hash(natural_query)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM query_history WHERE query_hash = ?", (qhash,)
            ).fetchone()
        return row is not None

    def get_cached(self, natural_query: str) -> Optional[dict]:
        """
        Return the cached result for a query, or None if not found.
        Useful to avoid re-running identical queries.
        """
        qhash = self._hash(natural_query)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM query_history WHERE query_hash = ?", (qhash,)
            ).fetchone()
        if row is None:
            return None
        return self._row_to_dict(row)

    def save(
        self,
        natural_query: str,
        sql:           str,
        row_count:     int,
        chart_type:    str,
        headline:      str,
        insights:      dict,
        execution_ms:  int = 0,
    ) -> None:
        """Persist a completed query run to the memory store."""
        qhash    = self._hash(natural_query)
        now      = datetime.now(timezone.utc).isoformat()
        ins_json = json.dumps(insights, ensure_ascii=False)

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO query_history
                    (query_hash, natural_query, sql, row_count, chart_type,
                     headline, insights_json, created_at, execution_ms)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(query_hash) DO UPDATE SET
                    sql          = excluded.sql,
                    row_count    = excluded.row_count,
                    chart_type   = excluded.chart_type,
                    headline     = excluded.headline,
                    insights_json= excluded.insights_json,
                    created_at   = excluded.created_at,
                    execution_ms = excluded.execution_ms
                """,
                (qhash, natural_query, sql, row_count, chart_type,
                 headline, ins_json, now, execution_ms),
            )
        logger.info("[Memory] Saved query: %s", natural_query[:80])

    def get_history(self, limit: int = 20) -> list[dict]:
        """Return the N most recent query records."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM query_history ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def get_all_queries(self) -> list[str]:
        """Return a flat list of all stored natural-language queries."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT natural_query FROM query_history ORDER BY created_at DESC"
            ).fetchall()
        return [r[0] for r in rows]

    def clear(self) -> None:
        """Delete all stored memory."""
        with self._connect() as conn:
            conn.execute("DELETE FROM query_history")
        logger.info("[Memory] All history cleared.")

    def stats(self) -> dict:
        """Return high-level memory statistics."""
        with self._connect() as conn:
            total  = conn.execute("SELECT COUNT(*) FROM query_history").fetchone()[0]
            oldest = conn.execute(
                "SELECT created_at FROM query_history ORDER BY created_at ASC LIMIT 1"
            ).fetchone()
            newest = conn.execute(
                "SELECT created_at FROM query_history ORDER BY created_at DESC LIMIT 1"
            ).fetchone()
        return {
            "total_queries":  total,
            "oldest_record":  oldest[0] if oldest else None,
            "newest_record":  newest[0] if newest else None,
            "db_path":        self._db_path,
        }

    # ── Internal ──────────────────────────────────────────────────────────────

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS query_history (
                    id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    query_hash    TEXT    UNIQUE NOT NULL,
                    natural_query TEXT    NOT NULL,
                    sql           TEXT,
                    row_count     INTEGER DEFAULT 0,
                    chart_type    TEXT,
                    headline      TEXT,
                    insights_json TEXT,
                    created_at    TEXT,
                    execution_ms  INTEGER DEFAULT 0
                )
            """)
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_created_at ON query_history(created_at)"
            )

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def _hash(query: str) -> str:
        """Stable hash of a normalised query string."""
        normalised = " ".join(query.strip().lower().split())
        return hashlib.sha256(normalised.encode()).hexdigest()

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict:
        d = dict(row)
        if d.get("insights_json"):
            try:
                d["insights"] = json.loads(d["insights_json"])
            except json.JSONDecodeError:
                d["insights"] = {}
        else:
            d["insights"] = {}
        return d
