"""FlowSight product config for the shared design system. Results come from eval/outputs/summary.json."""

import json
import pathlib

from app.core.config import get_settings
from app.ui.theme import NavItem, ProductConfig

SUMMARY_PATH = pathlib.Path(__file__).resolve().parents[2] / "eval" / "outputs" / "summary.json"

MERMAID = """flowchart LR
  U[Browser] --> N[NiceGUI pages]
  N --> S[Services]
  A[FastAPI /api/v1 + SSE] --> S
  S --> G[LangGraph agent<br/>plan, SQL, run, check]
  G --> L[Groq LLM<br/>fallback Gemini]
  G --> Q[SQL guard<br/>single SELECT, LIMIT 200]
  Q --> R[(Neon Postgres<br/>read-only role)]
  S --> K[(Neon Postgres<br/>KPIs, cache, reports)]
  S --> C[ChromaDB<br/>report search]
"""


def eval_summary() -> dict:
    try:
        return json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def product_config() -> ProductConfig:
    s = get_settings()
    ev = eval_summary()
    results = []
    if ev:
        results = [
            ("Text-to-SQL accuracy (25 questions)", f"{ev['correct']}/{ev['total']}"),
            ("Median answer time", f"{ev['median_seconds']:.1f} s"),
            ("Unsafe queries blocked in tests", f"{ev.get('guard_blocked', 0)}/{ev.get('guard_total', 0)}"),
        ]
    return ProductConfig(
        name="FlowSight",
        tagline="Ask supply-chain questions in plain English. Get the answer, the SQL, the data and a chart.",
        icon="insights",
        accent="#3B82F6",
        default_dark=True,
        nav=[
            NavItem("/", "Home", "home"),
            NavItem("/ask", "Ask", "forum"),
            NavItem("/kpis", "KPIs", "show_chart"),
            NavItem("/risk", "Risk", "warning"),
            NavItem("/reports", "Reports", "description"),
        ],
        github_url=s.github_url,
        guide_url=s.guide_url,
        about_problem=(
            'Supply-chain managers need answers like "which suppliers caused the most late shipments last '
            'quarter?" but the data sits in SQL tables. FlowSight lets them ask in plain English: a LangGraph '
            "agent plans, writes SQL, runs it through a read-only guard, checks the result and explains it."
        ),
        about_mermaid=MERMAID,
        about_stack=[
            "Python 3.12",
            "FastAPI",
            "NiceGUI",
            "LangGraph",
            "LangChain",
            "Groq",
            "Gemini",
            "Neon Postgres",
            "SQLAlchemy",
            "sqlglot",
            "ChromaDB",
            "Docker",
            "Render",
        ],
        about_results=results,
    )
