### Project 1: FlowSight — Supply Chain Analytics with Multi-Agent AI
Repo: `tejo1080p/FlowSight` · Existing code: yes (LangGraph agents for text-to-SQL, risk, KPI, reporting; uses OpenAI; missing UI, real DB, deployment).

**Purpose:** a supply-chain manager asks a business question in plain English ("Which suppliers caused the most late shipments last quarter?") and gets the answer, the SQL behind it, a table, a chart and risk flags, without writing SQL.

**Data:** reuse any data in the existing code. Otherwise generate a realistic synthetic dataset with a fixed random seed: tables `suppliers`, `products`, `warehouses`, `orders`, `shipments` (planned vs actual delivery dates, carrier, region), `inventory` (stock, reorder level), `finance` (revenue, cost, margin per order). About 12 months, 20–40 suppliers, 200–500 products, 20k–50k orders. Include realistic patterns (a few bad suppliers, seasonal peaks, some stockouts) so the risk agent finds real things. Load into Neon with a seed script.

**AI:** keep LangGraph and Pydantic outputs. Switch the LLM from OpenAI to Groq (fallback Gemini) via LangChain.

**SQL safety (important interview point):** a read-only Postgres role for the app; only single SELECT statements allowed (parse and reject anything else); automatic `LIMIT 200`; statement timeout 10 s; refuse with a clear message otherwise.

**Phase A**
1. Ask page: question box → agent steps shown as they happen (planning, writing SQL, running, checking) → final answer, the SQL (collapsible), results table, automatic chart (bar/line chosen from result shape).
2. KPI page: revenue, gross margin, on-time delivery %, inventory turnover, with monthly trend charts (computed directly in SQL, no LLM).
3. FastAPI endpoints including an SSE streaming endpoint `/api/ask/stream` (the resume mentions SSE).
4. 6 example questions as clickable chips (cached answers so the demo always works).

**Phase B**
5. Risk dashboard: late-shipment rate by supplier and region, items below reorder level, anomaly flags; risk agent's summary.
6. Executive report: one click generates a weekly summary (markdown, downloadable), saved in Postgres; past reports searchable via ChromaDB.

**Evaluation:** a file `eval/questions.yaml` with 25 questions and their correct SQL results (write the reference SQL by hand). Script runs the agent on all 25 and reports how many results match. Put the score in `RESULTS.md`.

