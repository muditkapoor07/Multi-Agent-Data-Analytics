# Multi-Agent Data Analytics System

An intelligent analytics platform that converts natural-language questions about HR data into SQL queries, interactive charts, and executive-level insights — powered by **Claude AI**, **Plotly**, **FastAPI**, and **Streamlit**.

---

## Architecture

```
User Query (natural language)
         │
         ▼
┌─────────────────────────────────────────────────────────┐
│                      ORCHESTRATOR                       │
│                                                         │
│  ┌─────────────────┐    ┌──────────────────────────┐   │
│  │ DataFetcherAgent│───▶│     AnalystAgent          │   │
│  │  NL → SQL → DB  │    │  stats · trends · anomaly │   │
│  └─────────────────┘    └──────────┬───────────────┘   │
│                                    │                    │
│  ┌─────────────────┐    ┌──────────▼───────────────┐   │
│  │ InsightWriter   │◀───│   VisualizerAgent         │   │
│  │ Claude narrative│    │  Plotly · auto chart type │   │
│  └─────────────────┘    └──────────────────────────┘   │
│                                                         │
│              ┌──────────────────┐                       │
│              │   QueryMemory    │  SQLite dedup cache   │
│              └──────────────────┘                       │
└─────────────────────────────────────────────────────────┘
         │
         ▼
SQL · Chart · Data Preview · Executive Insights
```

---

## Project Structure

```
├── agents/
│   ├── __init__.py
│   ├── data_fetcher.py      # NL → SQL → DataFrame
│   ├── analyst.py           # Stats, trends, anomaly detection
│   ├── visualizer.py        # Plotly chart generation
│   └── insight_writer.py    # Claude executive narrative
├── memory/
│   ├── __init__.py
│   └── query_memory.py      # SQLite cache & history
├── data/
│   └── seed_database.py     # Populate DB with sample HR data
├── charts/                  # Saved chart PNGs
├── reports/                 # JSON daily reports
├── orchestrator.py          # Agent coordinator
├── main.py                  # CLI entry point
├── api.py                   # FastAPI server
├── background_agent.py      # Scheduled report runner
├── streamlit_app.py         # Interactive web UI
├── config.py                # Centralised configuration
├── requirements.txt
└── .env.example
```

---

## Quick Start

### 1. Clone & install

```bash
git clone https://github.com/YOUR_USERNAME/multi-agent-data-analytics.git
cd multi-agent-data-analytics

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
```

Edit `.env`:

```env
ANTHROPIC_API_KEY=sk-ant-YOUR_KEY_HERE
DATABASE_URL=postgresql+psycopg2://user:pass@host/dbname?sslmode=require
```

### 3. Seed the database (first time only)

```bash
python data/seed_database.py
```

### 4. Run

#### Option A — Streamlit UI (recommended)
```bash
streamlit run streamlit_app.py
```
Open http://localhost:8501

#### Option B — CLI
```bash
# Interactive REPL
python main.py

# Single query
python main.py --query "Show attrition trend by department"

# Run all demo queries
python main.py --demo

# Test DB connection
python main.py --test-db
```

#### Option C — FastAPI Server
```bash
uvicorn api:app --reload
```
Open http://localhost:8000/docs for the Swagger UI.

```bash
# Example API call
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"query": "Average salary by job level"}'
```

#### Option D — Background Agent (scheduled reports)
```bash
# Run report immediately
python background_agent.py --run-now

# Start the scheduler (runs daily at 08:00 UTC by default)
python background_agent.py
```

---

## Sample Queries

| Question | Chart Type |
|----------|-----------|
| Show attrition trend by department | Line |
| Compare engagement scores across regions | Bar |
| Top 10 high performers with low engagement | Scatter |
| Average salary by job level | Bar |
| Hiring vs exits trend over time | Line |
| Distribution of performance scores | Histogram |
| Learning hours by department | Bar |

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/query` | Run analytics pipeline |
| `GET`  | `/history` | Recent query history |
| `GET`  | `/memory/stats` | Cache statistics |
| `DELETE` | `/memory` | Clear cache |
| `GET`  | `/health` | Liveness check |
| `GET`  | `/db-status` | DB connectivity |
| `GET`  | `/sample-queries` | Built-in demo queries |

---

## Database Tables

| Table | Description |
|-------|-------------|
| `employees` | Core employee roster |
| `engagement_surveys` | Periodic engagement scores |
| `performance_metrics` | Quarterly performance reviews |
| `attrition` | Exit records |
| `compensation` | Salary & bonus data |
| `learning_development` | Training completions |

---

## Deploying to Render (web app)

1. Push to GitHub
2. Create a new **Web Service** on [render.com](https://render.com)
3. Set **Start Command**: `streamlit run streamlit_app.py --server.port $PORT --server.address 0.0.0.0`
4. Add environment variables: `ANTHROPIC_API_KEY`, `DATABASE_URL`
5. Deploy

For the FastAPI version, use Start Command: `uvicorn api:app --host 0.0.0.0 --port $PORT`

---

## Tech Stack

| Component | Technology |
|-----------|-----------|
| AI / LLM | Anthropic Claude (claude-sonnet-4-6) |
| Database | PostgreSQL / Neon |
| Data processing | Pandas + NumPy |
| Charts | Plotly |
| API | FastAPI + Uvicorn |
| UI | Streamlit |
| Scheduler | APScheduler |
| Memory | SQLite |
| ORM | SQLAlchemy |

---

## License

MIT
