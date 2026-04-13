"""
agents/data_fetcher.py
======================
Data Fetcher Agent
------------------
Responsibilities:
  1. Receive a natural-language query from the Orchestrator.
  2. Call Claude to translate it into a safe, read-only SQL SELECT statement.
  3. Execute the SQL against the configured PostgreSQL / Neon database.
  4. Return a pandas DataFrame plus the raw SQL string.
"""

from __future__ import annotations

import re
import logging
from typing import Optional

import platform
if platform.system() == "Windows":
    import truststore
    truststore.inject_into_ssl()
from openai import OpenAI
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

import config

logger = logging.getLogger(__name__)


# ─── Prompt Templates ────────────────────────────────────────────────────────

_SYSTEM_PROMPT = """You are an expert PostgreSQL data analyst.
Your job is to convert natural-language questions into clean, correct, READ-ONLY SQL SELECT queries.

Rules:
- ONLY generate SELECT statements — never INSERT, UPDATE, DELETE, DROP, etc.
- Use table and column names EXACTLY as provided in the schema context.
- Return ONLY the raw SQL query — no markdown, no explanations, no code fences.
- Limit results to 500 rows unless the user explicitly asks for more.
- Use explicit JOINs rather than implicit ones.
- Prefer readable aliases (e.g. e.name, a.exit_date).
- If the question is ambiguous, make a reasonable assumption and generate the best query.
"""

_USER_PROMPT_TEMPLATE = """Database schema:
{schema}

Natural-language question:
{question}

Return ONLY the SQL query."""


class DataFetcherAgent:
    """Converts a natural-language query to SQL and executes it on the database."""

    def __init__(self) -> None:
        self._client  = OpenAI(api_key=config.GROQ_API_KEY, base_url=config.GROQ_BASE_URL)
        self._engine  = create_engine(config.DATABASE_URL)
        self._model   = config.GROQ_MODEL

    # ── Public API ───────────────────────────────────────────────────────────

    def run(self, natural_language_query: str) -> dict:
        """
        Main entry point called by the Orchestrator.

        Parameters
        ----------
        natural_language_query : str
            E.g. "Show attrition trend by department over the last 2 years"

        Returns
        -------
        dict with keys:
            sql        : str       — the generated SQL
            dataframe  : pd.DataFrame
            row_count  : int
            columns    : list[str]
            error      : str | None
        """
        logger.info("[DataFetcher] Query received: %s", natural_language_query)

        # Step 1 — Generate SQL
        sql, sql_error = self._generate_sql(natural_language_query)
        if sql_error:
            return self._error_result(sql_error, sql="")

        logger.info("[DataFetcher] Generated SQL:\n%s", sql)

        # Step 2 — Execute SQL
        df, exec_error = self._execute_sql(sql, original_question=natural_language_query)
        if exec_error:
            return self._error_result(exec_error, sql=sql)

        logger.info("[DataFetcher] Fetched %d rows, %d columns.", len(df), len(df.columns))

        return {
            "sql":       sql,
            "dataframe": df,
            "row_count": len(df),
            "columns":   list(df.columns),
            "error":     None,
        }

    # ── Private Helpers ──────────────────────────────────────────────────────

    def _generate_sql(self, question: str) -> tuple[str, Optional[str]]:
        """Ask Claude to generate SQL from the natural-language question."""
        prompt = _USER_PROMPT_TEMPLATE.format(
            schema=config.DB_SCHEMA_CONTEXT,
            question=question,
        )
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                max_tokens=1024,
                messages=[
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user",   "content": prompt},
                ],
            )
            raw_sql = response.choices[0].message.content.strip()
            sql     = self._sanitize_sql(raw_sql)
            return sql, None
        except Exception as exc:
            logger.warning("[DataFetcher] AI SQL generation failed — using fallback. Error: %s", exc)
            return self._fallback_sql(question), None

    def _fallback_sql(self, question: str) -> str:
        """Safe rule-based SQL fallback when the AI API is unavailable."""
        q = question.lower()
        if "attrition" in q:
            return "SELECT * FROM attrition ORDER BY exit_date DESC LIMIT 100"
        if "engagement" in q:
            return "SELECT * FROM engagement_surveys ORDER BY survey_date DESC LIMIT 100"
        if "performance" in q:
            return "SELECT * FROM performance_metrics LIMIT 100"
        if "salary" in q or "compensation" in q:
            return "SELECT * FROM compensation LIMIT 100"
        if "learning" in q or "training" in q or "development" in q:
            return "SELECT * FROM learning_development LIMIT 100"
        return "SELECT * FROM employees LIMIT 100"

    def _sanitize_sql(self, sql: str) -> str:
        """Strip markdown fences and validate it is a SELECT statement."""
        # Remove ```sql ... ``` fences if present
        sql = re.sub(r"^```[a-zA-Z]*\n?", "", sql, flags=re.MULTILINE)
        sql = re.sub(r"```$",             "", sql, flags=re.MULTILINE)
        sql = sql.strip().rstrip(";")

        # Safety guard — reject anything that is not a SELECT
        first_keyword = sql.split()[0].upper() if sql.split() else ""
        if first_keyword not in ("SELECT", "WITH"):
            raise ValueError(
                f"Unsafe SQL generated (starts with '{first_keyword}'). "
                "Only SELECT / WITH … SELECT queries are allowed."
            )
        return sql

    def _execute_sql(self, sql: str, original_question: str = "") -> tuple[pd.DataFrame, Optional[str]]:
        """Execute SQL and return a DataFrame. Auto-retries once if SQL has errors."""
        try:
            with self._engine.connect() as conn:
                df = pd.read_sql(text(sql), conn)
            return df, None
        except SQLAlchemyError as exc:
            error_msg = str(exc)
            logger.warning("[DataFetcher] SQL failed — asking Groq to fix it. Error: %s", error_msg)
            fixed_sql, fix_error = self._fix_sql(sql, error_msg)
            if fix_error:
                return pd.DataFrame(), f"SQL execution error: {error_msg}"
            try:
                with self._engine.connect() as conn:
                    df = pd.read_sql(text(fixed_sql), conn)
                logger.info("[DataFetcher] Fixed SQL executed successfully.")
                return df, None
            except SQLAlchemyError as exc2:
                return pd.DataFrame(), f"SQL error (after auto-fix): {exc2}"

    def _fix_sql(self, broken_sql: str, error: str) -> tuple[str, Optional[str]]:
        """Ask Groq to fix a broken SQL query."""
        prompt = f"""This PostgreSQL query failed with the error below. Fix it and return ONLY the corrected SQL.

Error:
{error}

Broken SQL:
{broken_sql}

Schema:
{config.DB_SCHEMA_CONTEXT}

Return ONLY the fixed SQL query, no explanation."""
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                max_tokens=1024,
                messages=[
                    {"role": "system", "content": "You are a PostgreSQL expert. Fix broken SQL queries. Return ONLY the SQL."},
                    {"role": "user",   "content": prompt},
                ],
            )
            raw = response.choices[0].message.content.strip()
            return self._sanitize_sql(raw), None
        except Exception as exc:
            return "", str(exc)

    # ── Utility ───────────────────────────────────────────────────────────────

    @staticmethod
    def _error_result(message: str, sql: str) -> dict:
        return {
            "sql":       sql,
            "dataframe": pd.DataFrame(),
            "row_count": 0,
            "columns":   [],
            "error":     message,
        }

    def test_connection(self) -> bool:
        """Ping the database. Returns True if reachable."""
        try:
            with self._engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False
