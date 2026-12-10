# FlowSight — Supply-Chain Analytics with Multi-Agent AI

Supply-chain managers need answers like "which suppliers caused the most late shipments last quarter?" but the data sits in SQL tables. FlowSight lets them ask in plain English. A LangGraph agent plans, writes SQL, runs it through a read-only guard, checks the result and explains it, showing the answer, the SQL, a data table and a chart. It also has a KPI dashboard, a supplier risk dashboard and one-click weekly executive reports.

**Live demo:** https://flowsight-p2yh.onrender.com (free tier: the first load after idle takes about a minute) · **API docs:** `/docs`

![Ask page](docs/screenshots/ask-desktop-light.png)
![Risk page](docs/screenshots/risk-desktop-dark.png)

## Results

| Metric | Value |
|---|---|
| Text-to-SQL accuracy on 25 hand-checked questions | 25 / 25 (24 on the first attempt) |
| Median answer time (live LLM, no cache) | 10.7 s |
| Unsafe queries blocked by the SQL guard | 21 / 21 |
| Tests | 57 passing, plus 8 browser tests (run against a live URL) |

Details, commands and limits are in [RESULTS.md](RESULTS.md). Full teaching guide: [GUIDE.md](GUIDE.md).

## Architecture

```mermaid
flowchart LR
  U[Browser] --> N[NiceGUI pages]
  N --> S[Services]
  A[FastAPI /api/v1 + SSE] --> S
  S --> G[LangGraph agent: plan, SQL, run, check]
  G --> L[Groq LLM, fallback Gemini]
  G --> Q[SQL guard: single SELECT, LIMIT 200]
  Q --> R[(Neon Postgres, read-only role)]
  S --> K[(Neon Postgres: KPIs, cache, reports)]
  S --> C[ChromaDB: report search]
```

## Features
- **Ask:** live agent steps (Planning, Writing SQL, Running, Checking), answer with SQL / data / chart tabs, follow-up chips, 6 example questions with cached answers.
- **KPIs:** revenue, gross margin %, on-time delivery %, inventory turnover with monthly trends, region and date filters, all computed in SQL.
- **Risk:** supplier x month late-shipment heatmap, ranked risk list (weighted score), anomaly flags, items below reorder level, risk-agent briefing.
- **Reports:** weekly executive report saved in Postgres, Markdown download, semantic search over past reports (ChromaDB).
- **SQL safety:** sqlglot parser (one SELECT only, table allow-list, forced `LIMIT 200`) plus a read-only Postgres role with a 10 s timeout.

## Run locally
```bash
python -m venv .venv && .venv/Scripts/activate        # use source .venv/bin/activate on macOS/Linux
pip install -r requirements-dev.txt
cp .env.example .env                                    # fill DATABASE_URL, GROQ_API_KEY, GEMINI_API_KEY
alembic upgrade head
python -m scripts.seed                                  # synthetic data
python -m scripts.create_readonly_role                  # writes READONLY_DATABASE_URL to .env
python -m app                                           # http://localhost:8000
pytest -q && python -m scripts.evaluate                 # tests and the 25-question benchmark
```

## Honest limitations
- Data is synthetic (fixed seed), built to contain realistic problems; it is not a real company's data.
- The benchmark states dates and definitions explicitly; vaguer questions will be less accurate.
- Free tiers: Groq and Gemini rate limits apply (example questions are cached so the demo always works); Render sleeps after 15 minutes idle.
- Original email and meeting agents from the first version are not part of the MVP; they are kept in `legacy/`.
