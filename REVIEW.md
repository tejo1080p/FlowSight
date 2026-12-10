# FlowSight review (before the redesign)

| Area | Finding | Severity | Fix | Status |
|---|---|---|---|---|
| Security | SQL guard tried with 20 extra attack shapes (FOR UPDATE, DELETE in a CTE, system tables, other schemas, `current_setting`, `generate_series` bombs, `LIMIT ALL`, `FETCH FIRST`, EXPLAIN). All refused or capped at 200 rows | none | 12 of them added as tests (`tests/test_guard_extra.py`) | done |
| Security | The read-only Postgres role (`READONLY_DATABASE_URL`) is set on Render, so a guard bypass still cannot write | none | verified through the Render API (key names only) | done |
| Security | Rate limit takes the first `X-Forwarded-For` entry, which a client can set. It could dodge the 10/min limit on LLM calls | low | Impact is limited to the free LLM quota, which falls back to Gemini and cached answers; accepted and noted | accepted |
| Correctness | KPI sub-line said "35,711 orders" while the data has 36,661 orders (the rest are cancelled or in transit) | low | Labelled "shipped orders" | done |
| Correctness | The risk briefing sometimes copies metric keys ("late_pct41.88") into its sentences | low | UI turns them into "late rate 41.88%" | done |
| Correctness | KPI formulas (margin, on-time, turnover), date validation (start after end returns 422), region pattern checked by hand against the API | none | none needed | done |
| Tests | No browser tests. The flows (ask an example, change the region, open a supplier panel, search reports, theme toggle, About) were never clicked through by a test | medium | 8 Playwright tests in `tests/e2e`, run against a live URL with `E2E_BASE_URL` | done |
| Tests | Dev dependencies were not pinned | low | Pinned in `requirements-dev.txt` | done |
| Performance | Memory 228 MB locally after opening every page and a report search (limit 512 MB) | none | none needed | done |
| Code quality | Unused helpers in the old theme (`json_attr`, `section_title`, count-up script) | low | Removed with the new theme | done |
| Docs | README said 47 tests passing; the suite had 45 passing and 2 skipped | low | README and RESULTS now state 57 passing plus 8 browser tests | done |
| Data and model | Evaluation unchanged: no change touched the agent, so RESULTS numbers (25/25, 10.7 s, 21/21) stand | none | none | done |
