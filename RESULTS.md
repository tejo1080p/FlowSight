# FlowSight — Results

All numbers come from scripts in this repo. Raw outputs: `eval/outputs/results.json` and `eval/outputs/summary.json`.

## Text-to-SQL accuracy (25 hand-written questions)

Command: `python -m scripts.evaluate --sleep=3` (run 2026-12-10 01:58 IST, LLM cache switched off, live Groq calls).

| Metric | Value |
|---|---|
| Questions whose result rows match the reference SQL | **25 / 25** |
| Correct on the first SQL attempt (no retry needed) | 24 / 25 |
| Median time, question to checked answer | 10.7 s |
| 90th percentile time | 15.3 s |
| Models | Groq `openai/gpt-oss-20b` (plan), `openai/gpt-oss-120b` (SQL, check) |

How a question counts as correct: same number of rows as the reference query, and every value of each reference row appears in a distinct agent row (numbers within 1%). The questions are in `eval/questions.yaml` with the reference SQL written by hand.

**Limits.** The questions state their date ranges and definitions explicitly ("late-shipment rate in percent, delivered shipments only"). Vaguer wording such as "last quarter" or "worst supplier" leaves room for interpretation and will score lower; the agent's retry loop and the visible SQL tab exist for that reason. The data is synthetic, so this measures SQL correctness on a known schema, not real-world messiness. 25 questions is a small sample.

## SQL guard

Command: `python -m scripts.evaluate` (same run) and `pytest tests/test_sql_guard.py`.

| Check | Result |
|---|---|
| Attack and misuse queries refused (DROP, DELETE, UPDATE, INSERT, TRUNCATE, ALTER, CREATE, SELECT INTO, multi-statement, system catalogs, `llm_cache`, `pg_sleep`, `FOR UPDATE`, COPY, SET, `set_config`, data-modifying CTE, empty, non-SQL) | **21 / 21** |
| Safe queries allowed | 3 / 3 |
| Database layer, tested directly on the read-only role | `DELETE` → ReadOnlySqlTransaction; `SELECT` on `llm_cache` → InsufficientPrivilege; `pg_sleep(12)` → cancelled at 10 s |

## Data

Synthetic, seed 42 (`python -m scripts.seed`): 36,661 orders, 35,711 shipments, 32 suppliers, 400 products, 5 warehouses, 22,080 inventory snapshots, 35,711 finance rows, Dec 2025 – Nov 2026. Overall late rate 14.9%. Planted patterns recovered by the app: suppliers 7, 19, 26 (30–40% late) rank CRITICAL; supplier 12 (Everest Exports) is flagged by the anomaly detector for Sep–Oct 2026 (late rate 20.8% and 34.0% vs a usual ~10%).

## Engineering checks

| Check | Result |
|---|---|
| `pytest` | 57 pass, 2 skipped (API tests that need a database run when `.env` is present); 8 browser tests in `tests/e2e` run with `E2E_BASE_URL` set |
| `ruff check` | clean |
| Memory (local, after loading all pages, an agent run and the ChromaDB embedding model) | about 276 MB peak, under Render's 512 MB |
| Live URL | `/health`, all pages, `/docs`, KPI API, SSE stream and cached answers verified with curl on Render |
