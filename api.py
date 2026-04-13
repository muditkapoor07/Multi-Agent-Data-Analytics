"""
api.py
======
FastAPI server — Option A: API Mode.

Endpoints
---------
POST /query          — run the full analytics pipeline for a NL query
GET  /history        — list recent queries from memory
GET  /health         — liveness check
GET  /db-status      — test database connectivity
DELETE /memory       — clear query memory
GET  /memory/stats   — memory statistics

Run with:
  uvicorn api:app --host 0.0.0.0 --port 8000 --reload

Or via main entrypoint:
  python api.py
"""

from __future__ import annotations

import logging
from typing import Any, Optional

import uvicorn
from fastapi import FastAPI, HTTPException, Query as QueryParam
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from orchestrator import Orchestrator
import config

# ─── Setup ────────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Multi-Agent Data Analytics API",
    description=(
        "An intelligent multi-agent system that converts natural-language "
        "questions into SQL queries, executes them, analyses the data, "
        "generates charts, and returns executive-level insights."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],       # tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Shared orchestrator instance (initialised once at startup)
_orchestrator: Optional[Orchestrator] = None


@app.on_event("startup")
async def startup_event() -> None:
    global _orchestrator
    logger.info("[API] Starting up — initialising orchestrator…")
    _orchestrator = Orchestrator(use_memory=True)
    logger.info("[API] Orchestrator ready.")


def get_orchestrator() -> Orchestrator:
    if _orchestrator is None:
        raise HTTPException(status_code=503, detail="Orchestrator not initialised yet.")
    return _orchestrator


# ─── Request / Response Models ────────────────────────────────────────────────

class QueryRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=500, description="Natural-language question")
    force_refresh: bool = Field(False, description="Bypass the query cache")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "query": "Show attrition trend by department",
                    "force_refresh": False,
                }
            ]
        }
    }


class QueryResponse(BaseModel):
    query:              str
    sql:                str
    data_preview:       str
    row_count:          int
    chart_type:         str
    chart_base64:       str       = Field("", description="Base64-encoded PNG chart")
    headline:           str
    key_findings:       list[str]
    trend_summary:      str
    anomalies_risks:    list[str]
    recommendations:    list[str]
    confidence:         str
    data_quality_notes: str
    execution_ms:       int
    from_cache:         bool
    error:              Optional[str] = None


class HistoryItem(BaseModel):
    id:            int
    natural_query: str
    sql:           str
    row_count:     int
    chart_type:    str
    headline:      str
    created_at:    str
    execution_ms:  int


# ─── Endpoints ────────────────────────────────────────────────────────────────

@app.get("/health", tags=["System"])
async def health_check() -> dict:
    """Liveness probe — always returns 200 if the server is up."""
    return {"status": "ok", "service": "multi-agent-analytics"}


@app.get("/db-status", tags=["System"])
async def db_status() -> dict:
    """Test whether the configured database is reachable."""
    orch = get_orchestrator()
    ok   = orch.test_db_connection()
    return {
        "connected": ok,
        "database":  config.DATABASE_URL.split("@")[-1] if "@" in config.DATABASE_URL else "unknown",
    }


@app.post("/query", response_model=QueryResponse, tags=["Analytics"])
async def run_query(req: QueryRequest) -> dict:
    """
    Run the full analytics pipeline for a natural-language question.

    Returns SQL, data preview, Plotly chart (as base64 PNG), and executive insights.
    """
    orch   = get_orchestrator()
    result = orch.run(req.query, force_refresh=req.force_refresh)

    if result.get("error") and result.get("row_count", 0) == 0:
        # Hard failure — return 422 with details
        raise HTTPException(status_code=422, detail=result["error"])

    # Drop the Plotly Figure object (not JSON-serialisable)
    result.pop("figure", None)
    return result


@app.get("/history", response_model=list[dict], tags=["Memory"])
async def get_history(
    limit: int = QueryParam(20, ge=1, le=100, description="Number of records to return")
) -> list[dict]:
    """Return the N most recent queries from memory."""
    orch = get_orchestrator()
    history = orch.get_history(limit)
    # Drop non-serialisable fields
    safe = []
    for h in history:
        h.pop("insights_json", None)
        safe.append(h)
    return safe


@app.get("/memory/stats", tags=["Memory"])
async def memory_stats() -> dict:
    """Return memory store statistics."""
    return get_orchestrator().memory_stats()


@app.delete("/memory", tags=["Memory"])
async def clear_memory() -> dict:
    """Clear all stored query history."""
    orch = get_orchestrator()
    if orch._memory:
        orch._memory.clear()
    return {"status": "ok", "message": "Memory cleared."}


@app.get("/sample-queries", tags=["Analytics"])
async def sample_queries() -> dict:
    """Return the built-in demo queries."""
    return {"queries": config.DAILY_REPORT_QUERIES}


# ─── Error Handlers ───────────────────────────────────────────────────────────

@app.exception_handler(Exception)
async def global_exception_handler(request, exc: Exception) -> JSONResponse:
    logger.exception("[API] Unhandled error: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error.", "error": str(exc)},
    )


# ─── Dev entrypoint ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run(
        "api:app",
        host=config.API_HOST,
        port=config.API_PORT,
        reload=True,
        log_level="info",
    )
