from nicegui import ui

from app.ui import theme
from app.ui.config import eval_summary

STEPS = [
    ("edit_note", "Plan", "A fast model reads the question and decides the tables, metrics and date range."),
    ("code", "Write SQL", "A stronger model writes one PostgreSQL SELECT using the documented schema."),
    (
        "shield",
        "Guard and run",
        "sqlglot allows only a single SELECT, adds LIMIT 200; a read-only role runs it with a 10 s timeout.",
    ),
    (
        "fact_check",
        "Check and explain",
        "The agent checks the rows answer the question, retries if not, then explains them.",
    ),
]


@ui.page("/")
def home_page() -> None:
    with theme.page_shell("/", "Home", "Supply-chain analytics with a multi-agent AI analyst"):
        c = theme.cfg()
        with ui.column().classes("gap-3 w-full").style("max-width: 760px"):
            ui.label("FlowSight").classes("t14 w600 accent")
            ui.label(
                "Ask your supply chain a question. Get the answer, the SQL behind it, the data and a chart."
            ).classes("hero-title text1")
            ui.label(
                "Built on 12 months of operations data: 36,661 orders, 32 suppliers, 400 products, 5 warehouses."
            ).classes("t16 text2")
            with ui.row().classes("gap-3 mt-2"):
                ui.button("Try the demo", icon="arrow_forward", on_click=lambda: ui.navigate.to("/ask")).props(
                    "unelevated color=primary no-caps"
                )
                ui.button("See KPIs", on_click=lambda: ui.navigate.to("/kpis")).props("outline color=primary no-caps")

        ev = eval_summary()
        with ui.grid().classes("w-full gap-4 grid-cols-1 sm:grid-cols-3"):
            if ev:
                theme.stat_card(
                    "Text-to-SQL accuracy",
                    100 * ev["correct"] / ev["total"],
                    suffix="%",
                    decimals=0,
                    sub=f"{ev['correct']} of {ev['total']} benchmark questions return the correct rows",
                    tooltip="Share of 25 hand-checked questions where the agent's rows match the reference SQL",
                )
                theme.stat_card(
                    "Median answer time",
                    ev["median_seconds"],
                    suffix=" s",
                    decimals=1,
                    sub="Question to verified answer, live LLM calls (no cache)",
                    tooltip="Median wall-clock time over the 25 benchmark questions",
                )
                theme.stat_card(
                    "Unsafe queries blocked",
                    ev.get("guard_blocked", 0),
                    decimals=0,
                    sub=f"of {ev.get('guard_total', 0)} attack queries in the test suite",
                    tooltip="DROP, UPDATE, multi-statement, system tables, pg_sleep and more",
                )
            else:
                for label in ("Text-to-SQL accuracy", "Median answer time", "Unsafe queries blocked"):
                    theme.stat_card(label, None, sub="Run scripts/evaluate.py to measure")

        theme.section_title("How it works", "One question, four agent steps, every step visible")
        with ui.grid().classes("w-full gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4"):
            for i, (icon, title, text) in enumerate(STEPS, 1):
                with ui.card().classes("card gap-2"):
                    with ui.row().classes("items-center gap-2 no-wrap"):
                        ui.icon(icon, size="20px").classes("accent")
                        ui.label(f"{i}. {title}").classes("t14 w600")
                    ui.label(text).classes("t14 text2").style("line-height: 1.5")
        _ = c
