"""
config.py — Central configuration for the Multi-Agent Data Analytics System.
Loads all settings from environment variables (or .env file via python-dotenv).
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ─── Database (Neon / PostgreSQL) ───────────────────────────────────────────
DB_HOST     = os.getenv("DB_HOST",     "localhost")
DB_PORT     = os.getenv("DB_PORT",     "5432")
DB_USER     = os.getenv("DB_USER",     "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME     = os.getenv("DB_NAME",     "analytics")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

# ─── Groq ────────────────────────────────────────────────────────────────────
GROQ_API_KEY  = os.getenv("GROQ_API_KEY", "")
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
GROQ_MODEL    = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

# ─── Memory (SQLite) ─────────────────────────────────────────────────────────
MEMORY_DB_PATH = os.getenv("MEMORY_DB_PATH", "data/query_memory.db")

# ─── Charts ──────────────────────────────────────────────────────────────────
CHARTS_DIR = os.getenv("CHARTS_DIR", "charts")

# ─── Reports ─────────────────────────────────────────────────────────────────
REPORTS_DIR = os.getenv("REPORTS_DIR", "reports")

# ─── API ──────────────────────────────────────────────────────────────────────
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))

# ─── Background Agent ────────────────────────────────────────────────────────
# Cron-style schedule for daily report (default: 8 AM every day)
REPORT_SCHEDULE = os.getenv("REPORT_SCHEDULE", "0 8 * * *")

# Pre-defined queries to run in the daily report
DAILY_REPORT_QUERIES = [
    "Show attrition count by org unit",
    "Compare average engagement scores across regions",
    "Top 10 high performers with low engagement",
    "Average total compensation by job level",
    "Hiring cost by source",
    "Average training hours by org unit",
    "Headcount by employment status and region",
]

# ─── Database Schema Context ─────────────────────────────────────────────────
DB_SCHEMA_CONTEXT = """
Available tables and columns (use EXACT names as listed):

employees (
    employee_id       INTEGER PRIMARY KEY,
    name              TEXT,
    gender            TEXT,
    country           TEXT,
    region            TEXT,
    job_level         TEXT,
    org_unit          TEXT,      -- department / business unit
    hire_date         DATE,
    exit_date         DATE,      -- NULL if still active
    employment_status TEXT,      -- e.g. 'Active', 'Terminated'
    employment_type   TEXT,      -- e.g. 'Full-Time', 'Part-Time'
    tenure_years      NUMERIC
)

engagement_surveys (
    survey_id         INTEGER PRIMARY KEY,
    employee_id       INTEGER REFERENCES employees,
    survey_date       DATE,
    engagement_score  INTEGER,   -- 1-10
    satisfaction_score INTEGER,  -- 1-10
    work_life_balance INTEGER    -- 1-10
)

performance_metrics (
    id                INTEGER PRIMARY KEY,
    employee_id       INTEGER REFERENCES employees,
    review_period     TEXT,      -- e.g. '2024-Q1'
    performance_score NUMERIC,
    utilization_percent NUMERIC
)

attrition (
    id                INTEGER PRIMARY KEY,
    employee_id       INTEGER REFERENCES employees,
    attrition_type    TEXT       -- e.g. 'Voluntary', 'Involuntary'
)

compensation (
    id                INTEGER PRIMARY KEY,
    employee_id       INTEGER REFERENCES employees,
    base_pay          NUMERIC,
    fringe            NUMERIC,
    total_comp        NUMERIC
)

hiring (
    id                INTEGER PRIMARY KEY,
    employee_id       INTEGER REFERENCES employees,
    source            TEXT,      -- recruitment source
    hiring_cost       NUMERIC
)

learning_dev (
    id                INTEGER PRIMARY KEY,
    employee_id       INTEGER REFERENCES employees,
    courses_completed INTEGER,
    training_hours    INTEGER
)

Notes:
- Region and org_unit (department) are in the employees table — JOIN when needed.
- Use exit_date IS NULL to filter active employees.
- Use exit_date IS NOT NULL to filter terminated employees.
"""
