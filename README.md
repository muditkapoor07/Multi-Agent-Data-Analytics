# 🤖 Multi-Agent AI Data Analytics System

<div align="center">

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Groq](https://img.shields.io/badge/Groq-LLaMA_3.3-F55036?style=for-the-badge&logo=groq&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon-336791?style=for-the-badge&logo=postgresql&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-UI-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-REST_API-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-Charts-3F4F75?style=for-the-badge&logo=plotly&logoColor=white)

**An intelligent multi-agent system that transforms natural language questions into SQL queries, interactive charts, and executive-level business insights — fully automated.**

[Live Demo](#) · [API Docs](#api--always-on-mode) · [Quick Start](#️-setup-instructions)

</div>

---

## 📌 Project Overview

Most business intelligence tools require you to know SQL, know your schema, and manually build dashboards. This system eliminates all of that.

You type a plain-English question like:

> *"Which hiring sources produce the highest ROI based on performance and retention?"*

And the system automatically:
- Translates it into an optimized SQL query
- Executes it against a live PostgreSQL database
- Analyses the data for trends, anomalies and correlations
- Generates an interactive Plotly chart
- Writes a structured executive report with findings, risks and recommendations

**No SQL knowledge required. No dashboard configuration. Just ask.**

---

## 🧠 Architecture

```
User Question (natural language)
          │
          ▼
┌─────────────────────────────────────────────────────────────┐
│                        ORCHESTRATOR                         │
│                                                             │
│  ┌──────────────────┐      ┌───────────────────────────┐   │
│  │ DataFetcherAgent │─────▶│      AnalystAgent          │   │
│  │  NL → SQL → DB   │      │  trends · anomalies · corr │   │
│  └──────────────────┘      └─────────────┬─────────────┘   │
│                                          │                  │
│  ┌──────────────────┐      ┌─────────────▼─────────────┐   │
│  │ InsightWriter    │◀─────│     VisualizerAgent        │   │
│  │ Executive Report │      │  Plotly · auto chart type  │   │
│  └──────────────────┘      └───────────────────────────┘   │
│                                                             │
│               ┌──────────────────────┐                     │
│               │     QueryMemory      │  SQLite · dedup      │
│               └──────────────────────┘                     │
└─────────────────────────────────────────────────────────────┘
          │
          ▼
  SQL · Chart · Data Preview · Executive Insights
```

### 🔍 Agent 1 — Data Fetcher
Receives the user's natural-language question and uses **Groq LLaMA 3.3 70B** to generate a safe, optimized PostgreSQL `SELECT` query. Executes it via **SQLAlchemy** and returns a **Pandas DataFrame**. Includes an auto-retry mechanism — if the generated SQL fails, it sends the error back to the LLM and requests a corrected version automatically.

### 📐 Agent 2 — Analyst
Performs statistical analysis on the raw DataFrame using **Pandas** and **NumPy**:
- Descriptive statistics (mean, median, std, skewness)
- Trend detection (direction + % change over time)
- Pearson correlation matrix — flags strong relationships
- Anomaly detection using 3-sigma z-score outlier analysis
- Top-N value counts for categorical columns
- Intelligent chart-type recommendation

### 📈 Agent 3 — Visualizer
Builds fully styled, interactive **Plotly** charts. Automatically selects the best chart type:

| Data Pattern | Chart Type |
|---|---|
| Time series | Line chart |
| Category comparison | Bar chart |
| Single metric distribution | Histogram |
| Two numeric variables | Scatter with trendline |
| Many categories | Treemap |
| Numeric correlations | Heatmap |
| Part-to-whole | Pie / Donut |

### ✍️ Agent 4 — Insight Writer
Uses **Groq LLaMA 3.3** to generate a structured executive report in JSON:
- 📌 One-line headline
- 🔑 Key findings (with actual numbers)
- 📉 Trend summary
- ⚠️ Risks and anomalies
- ✅ Actionable recommendations
- 🎯 Confidence level

If the AI API is unavailable, a rule-based fallback generates insights automatically from the statistical analysis — the system never goes down.

### 🎛️ Orchestrator
Coordinates the 4-agent pipeline end-to-end. Checks the SQLite memory store before running — if the same question was asked before, it returns the cached result instantly. Supports batch mode for running multiple queries in sequence.

---

## ✨ Features

- 🗣️ **Natural language querying** — no SQL required
- 🔄 **Auto-retry SQL** — broken queries are fixed automatically by the LLM
- 🧠 **Query memory** — SHA-256 deduplication cache (SQLite)
- 📊 **7 chart types** — auto-selected based on data shape
- 💡 **Executive insights** — structured JSON with findings, risks, recommendations
- 🔌 **REST API** — FastAPI with `/query`, `/history`, `/health` endpoints
- ⏰ **Background agent** — scheduled daily reports + DB change monitoring
- 🌐 **Streamlit UI** — animated dark interface, chat-style input, sidebar history
- 🛡️ **Fallback mode** — works even when the AI API is unavailable
- 🚀 **Render-ready** — one-click deployment to the cloud

---

## 📁 Project Structure

```
multi-agent-data-analytics/
│
├── agents/
│   ├── __init__.py
│   ├── data_fetcher.py       # NL → SQL → DataFrame (+ auto-retry)
│   ├── analyst.py            # Statistical analysis, trend & anomaly detection
│   ├── visualizer.py         # Plotly chart generation (7 chart types)
│   └── insight_writer.py     # Groq executive narrative (+ fallback)
│
├── memory/
│   ├── __init__.py
│   └── query_memory.py       # SQLite cache with SHA-256 deduplication
│
├── data/
│   └── seed_database.py      # Populate DB with synthetic HR data
│
├── charts/                   # Auto-saved chart PNGs
├── reports/                  # JSON daily report files
│
├── orchestrator.py           # 4-stage pipeline coordinator
├── main.py                   # CLI (REPL + flags)
├── api.py                    # FastAPI REST server
├── background_agent.py       # Scheduled report runner
├── streamlit_app.py          # Interactive web UI
├── config.py                 # Centralised configuration
├── render.yaml               # Render deployment config
├── requirements.txt
└── .env.example
```

---

## 🗄️ Database

**PostgreSQL hosted on [Neon](https://neon.tech)** — serverless, scalable, free tier available.

The HR dataset contains real-world-style data across 7 tables:

| Table | Description |
|-------|-------------|
| `employees` | Core roster — name, gender, region, job level, hire/exit date, tenure |
| `engagement_surveys` | Periodic engagement, satisfaction and work-life balance scores |
| `performance_metrics` | Quarterly performance scores and utilization rates |
| `attrition` | Exit records with attrition type (voluntary/involuntary) |
| `compensation` | Base pay, fringe benefits, total compensation |
| `hiring` | Recruitment source and hiring cost per employee |
| `learning_dev` | Courses completed and training hours per employee |

---

## ⚙️ Setup Instructions

### 1. Clone the repository

```bash
git clone https://github.com/muditkapoor07/Multi-Agent-Data-Analytics.git
cd Multi-Agent-Data-Analytics
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` with your credentials:

```env
# Groq API (free at console.groq.com)
GROQ_API_KEY=gsk_your_key_here

# Neon / PostgreSQL connection string
DATABASE_URL=postgresql+psycopg2://user:password@host/dbname?sslmode=require

# Optional overrides
GROQ_MODEL=llama-3.3-70b-versatile
MEMORY_DB_PATH=data/query_memory.db
CHARTS_DIR=charts
REPORTS_DIR=reports
API_HOST=0.0.0.0
API_PORT=8000
REPORT_SCHEDULE=0 8 * * *
```

> **Alternatively** use individual DB components:
> ```env
> DB_HOST=ep-xxxx.us-east-2.aws.neon.tech
> DB_USER=your_user
> DB_PASSWORD=your_password
> DB_NAME=your_database
> ```

### 4. Seed the database *(first time only)*

```bash
python data/seed_database.py
```

### 5. Launch

```bash
# Streamlit UI (recommended)
streamlit run streamlit_app.py

# CLI
python main.py

# FastAPI server
uvicorn api:app --reload
```

---

## 💬 Usage — Example Queries

Simply type any of these into the chat box:

```
Show attrition count by org unit
Compare average engagement scores across regions
Top 10 high performers with low engagement
Average total compensation by job level
Which hiring sources have the best retention rates?
Compare hiring sources by performance score and engagement
Average training hours by department
Headcount by employment status and region
Show tenure distribution across job levels
```

The system handles everything automatically — SQL generation, data fetching, chart building and insight writing.

---

## 🔌 API / Always-On Mode

### Option A — FastAPI REST Server

```bash
uvicorn api:app --host 0.0.0.0 --port 8000
```

Interactive Swagger docs available at `http://localhost:8000/docs`

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/query` | Run the full analytics pipeline |
| `GET` | `/history` | Recent query history |
| `GET` | `/memory/stats` | Cache statistics |
| `DELETE` | `/memory` | Clear cache |
| `GET` | `/health` | Liveness probe |
| `GET` | `/db-status` | Database connectivity |
| `GET` | `/sample-queries` | Built-in demo queries |

**Example request:**
```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"query": "Average total compensation by job level"}'
```

**Example response:**
```json
{
  "sql": "SELECT job_level, AVG(total_comp) FROM ...",
  "row_count": 7,
  "chart_type": "bar",
  "headline": "Directors earn 2.4x more than Junior staff on average",
  "key_findings": ["..."],
  "recommendations": ["..."],
  "execution_ms": 1243
}
```

### Option B — Background Agent (Scheduled Reports)

```bash
# Run report immediately
python background_agent.py --run-now

# Start continuous scheduler (daily 8AM UTC + DB check every 120 min)
python background_agent.py
```

The background agent will:
- ▶ Run the full report every day at **8 AM UTC**
- 🔁 Check your database for changes every **120 minutes**
- 💾 Save each report as a JSON file in the `reports/` folder

> Keep this running in a **separate terminal** alongside the Streamlit app for always-on analytics.

Reports are saved as JSON files in `reports/` and can be wired to email, Slack, or Teams webhooks.

---

## 🧠 Query Caching & Live Data

### Does it store queries?
Yes — every query is saved to `data/query_memory.db` using SHA-256 deduplication. Next time someone asks the **exact same question**, the result is returned **instantly** from cache — no database hit, no Groq call.

To bypass the cache and re-run live, use the **↻ button** next to the chat input.

### If you update your data, does it refresh automatically?
| Query Type | Behaviour |
|---|---|
| **New question** | Always live — hits the database fresh |
| **Cached question** | Returns stored result — may be stale after data updates |

If your data has changed and you want fresh results, click **↻ Refresh** in the UI or pass `force_refresh=True` in the API. The background agent always runs with `force_refresh=True` so scheduled reports are never stale.

---

## 📸 Sample Output

```
═══════════════════════════════════════════════════════════════
  Query: Compare average engagement scores across regions
═══════════════════════════════════════════════════════════════

  SQL QUERY
  ─────────────────────────────────────────────────────────────
  SELECT e.region, AVG(es.engagement_score) AS avg_engagement
  FROM engagement_surveys es
  JOIN employees e ON es.employee_id = e.employee_id
  GROUP BY e.region ORDER BY avg_engagement DESC

  DATA PREVIEW  (5 rows)
  ─────────────────────────────────────────────────────────────
  region              avg_engagement
  North America       7.84
  Europe              7.21
  Asia Pacific        6.95
  Latin America       6.43
  Middle East         6.12

  EXECUTIVE INSIGHTS
  ─────────────────────────────────────────────────────────────
  HEADLINE: North America leads engagement by 28% over Middle East

  KEY FINDINGS:
    • North America has the highest avg engagement at 7.84/10
    • Middle East scores lowest at 6.12 — 1.72 points below average
    • Asia Pacific shows a downward trend over last 3 quarters

  RISKS:
    ⚠  Middle East engagement below 6.5 threshold — attrition risk
    ⚠  High variance in Latin America scores (std=2.1)

  RECOMMENDATIONS:
    1. Launch targeted engagement programme in Middle East
    2. Investigate manager effectiveness scores in Asia Pacific
    3. Share North America best practices across all regions

  [confidence=high | time=1847ms]
```

---

## 🔮 Future Improvements

- [ ] 🔐 Authentication layer for the API and Streamlit UI
- [ ] 📧 Email / Slack notifications for daily reports
- [ ] 🗂️ Multi-tenant support (multiple databases / clients)
- [ ] 📱 Mobile-responsive UI
- [ ] 🧬 Fine-tune SQL generation on company-specific schema
- [ ] 📊 Persistent dashboard with pinned charts
- [ ] 🔁 Data pipeline integration (dbt, Airflow)
- [ ] 🌍 Multi-language insight output

---

## 💼 Portfolio Value

This project demonstrates a wide range of modern engineering skills:

| Skill | Implementation |
|-------|----------------|
| **AI / LLM Integration** | Groq LLaMA 3.3 for SQL generation, insight writing, auto-fix |
| **Multi-Agent Architecture** | 4 specialised agents coordinated by an orchestrator |
| **Data Engineering** | SQLAlchemy, Pandas, NumPy, PostgreSQL (Neon) |
| **Data Visualisation** | 7 Plotly chart types with intelligent auto-selection |
| **Backend API** | FastAPI REST server with Pydantic validation |
| **Frontend UI** | Streamlit with animated CSS, dark theme, chat interface |
| **System Design** | Memory/caching layer, fallback strategies, background jobs |
| **DevOps** | Cloud deployment on Render, environment management |
| **Software Engineering** | Modular design, error handling, logging, type hints |

> Built to demonstrate how AI agents can replace traditional BI tools for business users who don't write SQL.

---

## 📄 License

MIT — free to use, modify and distribute.

---

<div align="center">

Built with ❤️ using **Groq · LLaMA 3.3 · PostgreSQL · Plotly · FastAPI · Streamlit**

⭐ Star this repo if you found it useful!

</div>
