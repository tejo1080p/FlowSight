# FlowSight — Guide (textbook + interview manual)

## 1. The problem in plain words

A supply-chain manager runs a distribution business. Orders come in, suppliers send goods, carriers deliver them, warehouses hold stock. The facts live in database tables. The manager wants answers such as "which suppliers caused the most late shipments last quarter?" or "which products are out of stock right now?" Today they either wait for an analyst to write SQL, or they stare at fixed dashboards that never quite show the question they have.

A real example: a supplier is late on 35% of shipments. Customers wait longer, stock runs out, and nobody notices until complaints arrive. If the manager can ask the question in one sentence and see the answer, the SQL behind it and a chart, they act the same day.

FlowSight is that tool. The hard part is not calling an LLM. The hard part is making it **correct** (check the answer), **safe** (an LLM must never be able to delete data) and **visible** (show the SQL so a human can trust it).

## 2. What the app does (screen by screen)

The interface is Swiss minimal: a top bar with the wordmark and text links (Ask, KPIs, Risk, Reports; the active one is underlined in red), a 12-column grid, giant numerals, and no cards, only rules and whitespace. Light is the default; "Dark" in the top bar switches.

- **Home:** a large headline, three real measured numbers (accuracy, speed, attacks blocked) and a four-step "how it works" row. "Try the demo" opens Ask.
- **Ask:** one large underlined line for the question, with six numbered examples and your past questions beside it. A numbered step list fills in live (`01 Planning 2.0 s`, `02 Writing SQL`, `03 Running query`, `04 Checking answer`). The answer appears as a headline sentence, then numbered key points, then three columns: **SQL** (monospace, copy link), **Data** (sortable table) and **Chart** (bar or line chosen automatically, the key bar or latest point in red). Follow-up questions are listed underneath.
- **KPIs:** date range and region filters, then four giant numbers (revenue, gross margin %, on-time delivery %, inventory turnover), each with a comparison to the previous month, and four trend charts in black with the latest point in red. All computed by fixed SQL, no AI.
- **Risk:** an AI briefing (headline plus numbered actions), three figures, a heatmap of late-shipment % by supplier and month (one red at rising strength), a hairline supplier table where only severity carries red (click a row for a side panel), anomaly flags and the items at or below reorder level.
- **Reports:** "Generate weekly report" builds a Markdown report (numbers from SQL, wording from the LLM), saves it in Postgres, lets you download it, and search all saved reports by meaning.
- **About** (top bar): problem, architecture diagram, stack, real results, links.
- **/docs:** interactive API documentation (FastAPI/OpenAPI).

### Design choices
Supply-chain managers read tables and numbers all day, so FlowSight uses a Swiss style where typography and a strict grid do the work: Inter Tight for text and numbers, JetBrains Mono for SQL, black on white (or white on near-black) with a single red, `#E30613` (`#FF3B30` in dark). Red is never decoration; it marks the latest data point, the one bar that matters, a high severity or the active page, so the eye goes where the problem is. Interactions are deliberately few: the nav underline slides between pages (150 ms) and content fades in (150 ms), nothing else moves, and `prefers-reduced-motion` turns even that off.

## 3. Architecture

```mermaid
flowchart LR
  U[Browser] --> N[NiceGUI pages]
  N --> S[Services]
  A[FastAPI /api/v1 + SSE] --> S
  S --> G[LangGraph agent: plan, SQL, run, check]
  G --> L[Groq LLM, fallback Gemini]
  G --> Q[SQL guard]
  Q --> R[(Neon Postgres, read-only role)]
  S --> K[(Neon Postgres: KPIs, cache, reports)]
  S --> C[ChromaDB: report search]
```

**How one question travels**
1. The browser (NiceGUI page) or an API client sends the question. Input is validated (5 to 500 characters).
2. `ask_service` checks the `answer_cache` table. Example questions have saved answers, replayed instantly with a "Cached demo answer" badge.
3. Otherwise the LangGraph agent starts. **Plan** (small fast model): which tables, metrics, date range. **Write SQL** (stronger model): one PostgreSQL SELECT, given the schema description and business definitions.
4. **Guard + run:** `sql_guard` parses the SQL with sqlglot. Anything except a single SELECT over the allowed tables is refused, and `LIMIT 200` is forced. The query then runs on a separate database connection that uses a read-only role with a 10 s timeout.
5. If the database or guard returns an error, the error text goes back to the SQL writer, which tries again (up to 2 retries).
6. **Check:** the model reads the first rows and says whether they answer the question. If not, it goes back to step 3 with feedback. Otherwise it writes the answer and follow-ups.
7. `choose_chart` (plain Python, no LLM) picks a line chart for a time column or a bar chart for a category plus a number.
8. Each step is emitted as an event. The UI renders them live; the REST endpoint `/api/v1/ask/stream` sends the same events as Server-Sent Events.

## 4. Every tool and why

| Tool | What it does here | Why this and not the alternative |
|---|---|---|
| Python 3.12 | Everything | Best ecosystem for LLM and data work |
| FastAPI | REST API, SSE, `/docs`, `/health` | Typed, fast, automatic docs; Flask has none of that built in |
| NiceGUI | The whole UI, mounted on FastAPI | Pure Python, one process, real components (AG Grid, ECharts); Streamlit reruns the whole script on every click and cannot mount inside an API app cleanly |
| LangGraph | The agent as a graph with a retry loop | Explicit nodes and conditional edges are easy to explain and test; a free-form agent loop is harder to bound |
| LangChain (`langchain-groq`, `langchain-google-genai`) | One interface to both LLM providers plus structured output | Switching provider is one line; was already used in the original project |
| Groq (`gpt-oss-120b`, `gpt-oss-20b`) | Primary LLM | Free tier, very fast inference; OpenAI API is paid |
| Gemini 3.8 Flash / 3.5 Flash-Lite | Fallback LLM | Free tier, so one provider's rate limit does not stop the app |
| Neon Postgres | Business data, cache, reports | Real Postgres on a free tier (roles, timeouts); SQLite cannot give a read-only role or `statement_timeout` |
| SQLAlchemy 2 + psycopg 3 | Database access | Standard, typed; parameterised queries |
| Alembic | Schema migrations | Versioned, repeatable schema changes |
| sqlglot | Parses SQL for the guard | A real parser beats regexes: it understands CTEs, subqueries and every statement type |
| ChromaDB (in memory) | Semantic search over reports | Rebuilt from Postgres at startup because Render's disk is wiped; default ONNX embeddings avoid installing torch |
| slowapi | Rate limit on LLM endpoints | Protects the free LLM quota |
| Docker + Render | Deployment | Free web service, deploys on every push; AWS is not free |
| pytest, ruff, GitHub Actions | Tests, lint, CI | Standard and free on public repos |
| Playwright | Screenshots for the visual check | Real browser rendering at desktop and phone sizes |

## 5. Data

Synthetic, generated by `app/ml/synthetic_data.py` with seed 42 (so it is identical on every run), loaded to Neon by `scripts/seed.py` with Postgres `COPY` (about 6 seconds).

- 12 months (Dec 2025 to Nov 2026), Indian e-commerce distributor, money in INR.
- Tables: `suppliers` (32), `products` (400, 8 categories), `warehouses` (5), `orders` (36,661), `shipments` (35,711, planned vs actual dates, carrier, region), `inventory` (month-end stock per product and warehouse, 22,080 rows), `finance` (revenue, cost, shipping, margin per order).
- Planted patterns so the analysis has something real to find: three chronically late suppliers (about 30–40% late), one supplier that gets worse from September, carrier DTDC slightly worse, monsoon delays in West and East, a festive peak in October and November, slow suppliers whose products run out of stock, one supplier with high returns.
- Problems met: a pandas float column broke the integer `COPY` (see section 10).
- Why synthetic: no suitable public dataset has planned and actual delivery dates by supplier. The honest consequence is that results show the method works, not that it works on a company's messy real data.

## 6. Model / AI logic in depth

**What is text-to-SQL?** A language model turns a sentence into a database query. Models are good at this when they are told the exact tables, columns and definitions, and bad when they guess. So `schema_doc.py` describes every table and defines business terms ("late rate = average of is_late over delivered shipments; latest snapshot = 2026-11-30").

**What is an agent?** A program where an LLM's output decides what happens next. Here the graph is fixed and small:

```
plan → write_sql → run_sql ──error and retries left──→ write_sql
                       └─ok→ check ──"does not answer" and retries left──→ write_sql
                                  └─ok→ END
```

State carries the question, plan, SQL, rows, feedback and attempt count. A retry gets the failing SQL plus the error or the checker's complaint, which is why 24 of 25 benchmark questions needed one attempt and the one that needed two still passed.

**Structured output.** Each LLM call returns a Pydantic object (`QueryPlan`, `SqlDraft`, `AnswerDraft`), validated against a JSON schema. This removes parsing errors.

**Two model sizes.** Planning uses the small 20B model (fast, cheap); SQL and checking use the 120B model. If Groq fails (timeout, 429), the call retries once and then falls to Gemini.

**The guard (the key safety idea).** Never trust model output. Two independent layers:
1. *Parser layer:* `guard_sql` parses with sqlglot and accepts only a single `SELECT`/`WITH` query. It rejects write and DDL nodes, `SELECT INTO`, locks (`FOR UPDATE`), `COPY`, `SET`, dangerous functions (`pg_sleep`, `set_config`, `pg_read_file`...), other schemas and any table not in the allow-list (so `llm_cache`, `pg_catalog` are out). It then forces `LIMIT <= 200`.
2. *Database layer:* the query runs as role `flowsight_reader`, which has `SELECT` on seven tables only, `default_transaction_read_only = on` and `statement_timeout = 10s` set on the role. Even if the parser had a bug, the database refuses writes and cancels slow queries.

**Risk score (no LLM).** Each supplier gets four rates scaled to 0 to 1 against a "clearly bad" level, then a weighted sum (weights reused from the original project):

```
delivery  = late rate / 30%         weight 0.4
inventory = stock lines at/below reorder level / 30%      weight 0.3
quality   = return rate / 12%       weight 0.2
financial = loss-making orders / 25%   weight 0.1
score = Σ weight × min(1, component)
CRITICAL ≥ 0.7, HIGH ≥ 0.5, MEDIUM ≥ 0.3, else LOW
```
*Dry run:* late 35% → min(1, 0.35/0.30) = 1.0 × 0.4 = 0.40; 25% lines low → 0.83 × 0.3 = 0.25; returns 3% → 0.25 × 0.2 = 0.05; loss orders 1% → 0.04 × 0.1 = 0.004. Score 0.70 → CRITICAL.

**Anomaly detection.** For each supplier, compare a month's late rate with the mean and standard deviation of that supplier's earlier months: `z = (rate − mean) / std`. Flag when z ≥ 2 and the rate is at least 5 points above the mean (and at least 30 shipments, to avoid noise). It caught the planted deterioration of Everest Exports.

**KPI formulas.** Gross margin % = 100 × (revenue − COGS − shipping) / revenue. On-time % = 100 − late shipments / delivered shipments × 100. Inventory turnover (annualised) = (COGS per month × 12) / average inventory value at cost.

**Embeddings (reports search).** An embedding turns text into a list of numbers so that texts with similar meaning are close together. ChromaDB stores them; a query is embedded the same way and the nearest reports are returned (smaller distance = closer).

## 7. Results

See `RESULTS.md`. Headline: **25/25** benchmark questions correct (24 first try), median **10.7 s**, **21/21** attack queries blocked, 47 tests passing, about 276 MB peak memory. Limits: the questions give explicit dates and definitions, the data is synthetic, and 25 questions is a small sample; vague questions will do worse (this is why the SQL is always visible).

## 8. Code tour

| File | What it does |
|---|---|
| `app/services/agents/ask_graph.py` | The LangGraph workflow: nodes, retry edges, `stream_steps()` generator |
| `app/services/sql_guard.py` | sqlglot-based guard: single SELECT, allow-list, forced LIMIT |
| `app/services/llm.py` | One LLM layer: Groq then Gemini, timeout, retry, Postgres cache |
| `app/repositories/sql_runner.py` | Runs guarded SQL on the read-only connection, 10 s timeout |
| `app/services/ask_service.py` | Validation, answer cache, turns agent progress into events |
| `app/services/risk_service.py`, `kpi_service.py`, `report_service.py` | Risk score and anomalies; KPIs; weekly report plus ChromaDB index |
| `app/api/v1/routes.py` | Thin REST routes including the SSE stream |
| `app/ui/theme.py` | Shared design system: tokens, app shell, components |
| `scripts/create_readonly_role.py`, `scripts/evaluate.py` | DB role setup; the benchmark |

```python
# sql_guard.py (core idea)
tree = sqlglot.parse(text, read="postgres")[0]
if not isinstance(tree, exp.Query):            # only SELECT / WITH
    raise SqlGuardError("Only SELECT queries are allowed.")
for node in tree.walk():
    if isinstance(node, BLOCKED_NODES): raise SqlGuardError(...)
for t in tree.find_all(exp.Table):
    if t.name.lower() not in allowed and t.name.lower() not in cte_names: raise SqlGuardError(...)
tree = tree.limit(200)                          # force a row limit
```
```python
# ask_graph.py (graph wiring)
g.add_edge("plan", "write_sql"); g.add_edge("write_sql", "run_sql")
g.add_conditional_edges("run_sql", route_after_run, {"retry": "write_sql", "check": "check", "end": END})
g.add_conditional_edges("check", route_after_check, {"retry": "write_sql", "end": END})
```

## 9. STAR story (about 90 seconds)

**Situation.** I had built a multi-agent supply-chain project that used OpenAI and had no interface, no real database and no safety checks. It could not even run any more because a module was missing.
**Task.** Turn it into a working product a manager could use: ask in plain English, trust the answer, and let me show it live, using only free services.
**Action.** I kept the LangGraph agent idea and rebuilt around it. I generated a realistic dataset with planted problems and loaded 130,000 rows into Neon Postgres. I switched the LLM to Groq with Gemini as fallback behind one module with retry and caching. Because an LLM writing SQL is a security risk, I added two layers: a sqlglot guard that only accepts one SELECT and forces a LIMIT, and a read-only database role with a 10-second timeout. I built a NiceGUI interface that shows the agent's steps live and streams them over SSE from FastAPI, and I wrote a 25-question benchmark with hand-written SQL to measure it. I deployed with Docker on Render.
**Result.** The agent returns the correct rows on 25 of 25 benchmark questions (24 on the first try) in a median of 10.7 seconds, the guard blocks all 21 attack queries I tried, and the live demo works even when the free LLM quota runs out because the example answers are cached.

## 10. Interview questions with model answers

**Basics**
1. *What does FlowSight do?* Lets a manager ask supply-chain questions in English; an agent writes and runs safe SQL and returns answer, SQL, table and chart.
2. *What is an agent here?* A LangGraph state machine: plan, write SQL, run, check, with retry edges. The LLM decides content, the graph decides flow.
3. *Why show the SQL?* Trust and debugging. A manager or analyst can verify it; wrong answers are visible.
4. *What data did you use?* Synthetic, seed 42, 36k orders, with planted patterns, because no public dataset has planned and actual delivery dates by supplier.
5. *What is SSE?* Server-Sent Events: the server keeps one HTTP response open and pushes events. I use it to stream the agent's steps. It is simpler than WebSockets for one-way updates.

**Design choices**
6. *How do you stop the LLM from damaging the database?* Two layers: parser guard (single SELECT, allow-list, LIMIT) and a read-only role with a statement timeout. Either alone would be weaker.
7. *Why sqlglot instead of regex or a keyword blocklist?* Regexes miss CTEs, comments and nested statements; a parser sees the real structure. Example: a data-modifying CTE that starts with WITH.
8. *Why two models?* Planning is easy, so the 20B model is faster and cheaper; SQL needs the 120B model. Cost and latency matter on a free tier.
9. *Why a "check" step?* SQL can run without error and still answer the wrong question. The checker compares rows with the question and triggers a rewrite.
10. *Why LangGraph?* Explicit nodes and conditional edges: easy to test, bounded retries, and each node maps to a visible UI step.
11. *Why NiceGUI over Streamlit?* One Python process mounted on FastAPI, event-driven updates, AG Grid and ECharts, proper layouts. Streamlit reruns the script each interaction and does not host an API.
12. *Why Neon?* Real Postgres (roles, `statement_timeout`) on a free tier. SQLite cannot enforce a read-only role.
13. *Why Groq?* Free and fast. The code does not depend on it: Gemini is the automatic fallback.
14. *Why compute KPIs in SQL instead of asking the LLM?* They are fixed questions; SQL is exact, fast and free. LLMs are for open questions.
15. *Why cache LLM responses and demo answers?* Free-tier quotas and demo reliability. Same prompt, same answer, zero cost.

**Why not X**
16. *Why not give the LLM the whole database?* Too large for context, slow, and a privacy risk. It gets the schema and runs queries.
17. *Why not a vector database for text-to-SQL?* The schema is small enough to put in the prompt. Vector search is used only where meaning search helps (reports).
18. *Why not fine-tune a model?* No labelled data and no need: schema in the prompt plus a retry loop already reached the benchmark target.
19. *Why not an ORM for the agent's queries?* The agent needs arbitrary analytic SQL; the ORM is used for the app's own tables.

**Failures and fixes**
20. *Tell me about a bug.* Seeding failed with `invalid input syntax for type integer: "-1.0"`. In-transit shipments have NULL delay, so pandas turned the integer column into floats. I cast it to pandas nullable `Int64` and reseeded.
21. *Another?* In the tables, numbers were left-aligned while headers were right-aligned. My column-level `cellClass` overrode the class the built-in `rightAligned` type adds. I set both classes explicitly.
22. *How did you validate the benchmark itself?* I ran every reference query and checked for ties at the LIMIT boundary. q01 had a tie between 5th and 6th place, so I changed it to top 3.

**Scaling**
23. *What breaks first at 10× users?* The free LLM quota and the single 0.1 CPU Render instance. Fixes: paid LLM tier, more instances (the app is stateless), queue for slow work.
24. *What about 100×?* Redis for caching, a job queue and workers for agent runs, read replicas or a warehouse for analytics, a managed vector database, monitoring (OpenTelemetry).

**Security**
25. *What if the user types a prompt injection?* The model might write odd SQL, but the guard and the read-only role bound the damage: no writes, no other tables, 200 rows, 10 s. Rate limiting (10/min) limits abuse.
26. *Are secrets safe?* Keys live in environment variables, `.env` is git-ignored, `.env.example` has names only, and the database role used by the agent has no access to cache or report tables.

**Improvements**
27. *What would you improve?* A larger and vaguer benchmark, real data connectors, per-user auth and audit logs, a semantic layer of metric definitions, and streaming tokens to the UI.

## 11. Coding / pseudo-code questions

**a) SQL guard**
```python
def guard(sql, limit=200):
    stmts = parse(sql)
    if len(stmts) != 1: refuse("one statement only")
    t = stmts[0]
    if not is_select(t): refuse("select only")
    if any(node in WRITE_NODES or node.func in BAD_FUNCS for node in t.walk()): refuse()
    for table in t.tables: if table not in ALLOWED and table not in cte_names: refuse()
    if t.limit is None or t.limit > limit: t.limit = limit
    return t.to_sql()
```
**b) Retry loop with error feedback**
```python
feedback = None
for attempt in range(1 + MAX_RETRIES):
    sql = llm.write_sql(question, schema, previous_sql, feedback)
    try: rows = run_readonly(guard(sql))
    except DbError as e: feedback = str(e); continue
    verdict = llm.check(question, sql, rows)
    if verdict.answers: return verdict.answer, rows
    feedback = verdict.issue
raise CouldNotAnswer
```
**c) Late rate per supplier (SQL)**
```sql
SELECT sup.name, ROUND(100.0 * AVG(s.is_late::int), 2) AS late_pct
FROM shipments s JOIN suppliers sup USING (supplier_id)
WHERE s.is_late IS NOT NULL
GROUP BY sup.name ORDER BY late_pct DESC LIMIT 10;
```
**d) Anomaly z-score**
```python
def flag(series):                     # series: list of monthly late rates
    for i in range(4, len(series)):
        hist = series[:i]
        mu, sd = mean(hist), pstdev(hist) or 0.01
        if (series[i] - mu) / sd >= 2 and series[i] - mu >= 0.05: yield i
```
**e) Pick a chart from a result shape**
```python
def chart(cols, rows):
    if len(rows) < 2: return None
    time_col = first(c for c in cols if looks_like_date(c, rows))
    if time_col and numeric_cols: return line(x=time_col, y=numeric_cols[:3])
    if text_col and numeric_cols and len(rows) <= 40: return bar(x=text_col, y=numeric_cols[:2])
```
**f) Evaluate text-to-SQL by result match**
```python
def match(ref_rows, got_rows):
    if len(ref_rows) != len(got_rows): return False
    return all(any(contains_all(g, r) for g in got_rows) for r in ref_rows)   # numbers within 1%
```

## 12. How this scales, and honest limitations

**Current bottlenecks:** 0.1 CPU and 512 MB on Render free; free LLM rate limits; a cold start of about a minute after idle; Neon free compute sleeps.

| At | Change |
|---|---|
| 10× users | Paid Render instances with autoscaling; stateless app already allows several copies behind a load balancer; paid LLM tier; Redis for the answer and LLM caches |
| 100× users | Background workers and a queue (Celery/RQ) for agent runs; read replicas or a warehouse (BigQuery/Snowflake) for analytics; a managed vector database; centralised logging and monitoring; per-tenant row-level security |

**Limitations:** synthetic data; small benchmark with explicit wording; no user accounts; answers depend on model quality and free-tier availability; the checker is itself an LLM and can be wrong; email and meeting agents from the first version are not included.

## 13. Glossary

- **Agent:** program where an LLM's output chooses what happens next.
- **LangGraph:** library to build agents as graphs of steps with conditional edges.
- **Text-to-SQL:** turning a question into a database query.
- **Guard:** code that refuses unsafe input before it reaches a system.
- **Read-only role:** a database user that can read but not change data.
- **statement_timeout:** database setting that cancels queries running too long.
- **sqlglot:** Python SQL parser.
- **SSE (Server-Sent Events):** one-way streaming from server to browser over HTTP.
- **CTE:** `WITH name AS (...)`, a named sub-query.
- **LLM:** large language model.
- **Structured output:** LLM reply forced into a schema (Pydantic).
- **Fallback:** second provider used when the first fails.
- **Embedding:** numbers representing the meaning of text.
- **ChromaDB:** a vector database for similarity search.
- **ONNX:** a portable model format that runs without PyTorch.
- **Alembic:** database migration tool.
- **KPI:** key performance indicator.
- **On-time delivery %:** share of shipments delivered by the planned date.
- **Inventory turnover:** how many times stock is sold and replaced per year.
- **Reorder level:** stock quantity at which to order more.
- **Z-score:** how many standard deviations a value is above the average.
- **AG Grid / ECharts:** table and chart libraries used by NiceGUI.
- **Render / Neon:** free hosting for the app / for Postgres.
- **Rate limit:** cap on requests per minute per client.
- **CI:** automatic tests on every push (GitHub Actions).
