# FlowSight — Audit of existing code (2026-12-10)

## What exists
- `src/agents/`: LangGraph agents built on a `BaseAgent` class — `data_analyst.py` (text-to-SQL), `risk_agent.py` (weighted risk score), `finance_agent.py`, `email_agent.py`, `meeting_agent.py`.
- `src/supervisor/orchestrator.py`: a supervisor graph (plan → select agents → run → aggregate → executive report).
- `src/storage/sql/`: SQLAlchemy models for orders, shipments, inventory, financial transactions; `database.py` client.
- `src/storage/vector/`: ChromaDB wrapper with OpenAI embeddings.
- `omnisupply_demo.py`: a CLI demo. Several notebooks with experiments.
- Docs: architecture, schema, setup guide.

## What works / what does not
| Item | State |
|---|---|
| Imports | **Broken**: every agent imports `..data.models` (AgentResult, RiskAssessment) and `src/data/` does not exist. |
| LLM | OpenAI only (`langchain-openai`), Opik tracing needs a Comet key. Both paid / external. |
| Data | **None in the repo**. Schema expects a Superstore-like CSV that is not included. |
| SQL safety | None. Generated SQL is executed as-is with the app's DB user. |
| UI | None. No API routes (`src/api/` is empty). |
| Deployment | None. Local Postgres script only. |
| Tests | None. |

## What to reuse
- **Data analyst graph shape** (`parse_query → generate_sql → execute_query → (retry) → analyze → visualize → respond`), with the retry edge that feeds the DB error back to the SQL writer. Kept as the Ask agent in `app/services/agents/ask_graph.py`.
- **Pydantic structured outputs** (`QueryClassification`, `SQLQuery`, `AnalysisResult`) — kept, renamed slightly.
- **Risk agent scoring**: weighted score (delivery 40%, inventory 30%, quality 20%, financial 10%) and the severity bands from `_classify_severity`. Reused in the risk service.
- **Supervisor's executive report idea** → weekly report generator.

## What changes
- LLM: OpenAI → Groq (`openai/gpt-oss-120b`, fast `openai/gpt-oss-20b`) via `langchain-groq`, fallback Gemini via `langchain-google-genai`; one LLM module with timeout, retry, fallback and a Postgres cache.
- New synthetic supply-chain dataset matching the spec (suppliers, products, warehouses, orders, shipments, inventory, finance) seeded into Neon.
- SQL guard (sqlglot parse, single SELECT, table allow-list, forced LIMIT 200) + a read-only Postgres role with a 10 s statement timeout.
- New FastAPI + NiceGUI app in `app/` following the portfolio structure. Original `src/`, `config/`, `notebooks/`, `omnisupply_demo.py` and docs moved to `legacy/` (nothing deleted).
- Email and meeting agents are out of MVP scope (they need mail/calendar access); kept in `legacy/`.
