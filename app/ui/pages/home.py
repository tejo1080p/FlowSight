from nicegui import ui

from app.ui import theme
from app.ui.config import eval_summary

STEPS = [
    ("Plan", "A fast model reads the question and decides the tables, metrics and date range."),
    ("Write SQL", "A stronger model writes one PostgreSQL SELECT using the documented schema."),
    (
        "Guard and run",
        "sqlglot allows only a single SELECT and adds LIMIT 200. A read-only role runs it with a 10 s timeout.",
    ),
    ("Check and explain", "The agent checks that the rows answer the question, retries if not, then explains them."),
]


@ui.page("/")
def home_page() -> None:
    with theme.page_shell("/", "Home", "Supply-chain analytics with a multi-agent AI analyst"):
        with ui.element("div").classes("g12").style("margin-top:48px"):
            with ui.column().classes("s8 gap-6"):
                ui.html(
                    '<h1 class="t72" style="margin:0">Ask your supply chain a question.</h1>',
                    sanitize=False,
                )
                ui.label(
                    "The answer, the SQL behind it, the data and a chart. Built on 12 months of operations data: "
                    "36,661 orders, 32 suppliers, 400 products, 5 warehouses."
                ).classes("t20 text2").style("font-weight:400; letter-spacing:-0.01em; max-width:640px")
                with ui.row().classes("gap-8 items-center"):
                    theme.button("Try the demo", on_click=lambda: ui.navigate.to("/ask")).props(
                        "unelevated no-caps"
                    ).classes("solid")
                    ui.link("See the KPIs", "/kpis").classes("textlink")

        ev = eval_summary()
        with theme.section(
            "Measured, not claimed", "25 hand-checked questions and an attack suite, run with scripts/evaluate.py"
        ):
            with ui.element("div").classes("g12"):
                if ev:
                    items = [
                        (
                            "Text-to-SQL accuracy",
                            100 * ev["correct"] / ev["total"],
                            "%",
                            0,
                            f"{ev['correct']} of {ev['total']} benchmark questions return the correct rows",
                            "Share of 25 hand-checked questions where the agent's rows match the reference SQL",
                        ),
                        (
                            "Median answer time",
                            ev["median_seconds"],
                            " s",
                            1,
                            "Question to verified answer, live LLM calls, no cache",
                            "Median wall-clock time over the 25 benchmark questions",
                        ),
                        (
                            "Unsafe queries blocked",
                            ev.get("guard_blocked", 0),
                            "",
                            0,
                            f"of {ev.get('guard_total', 0)} attack queries in the test suite",
                            "DROP, UPDATE, multi-statement, system tables, pg_sleep and more",
                        ),
                    ]
                    for label, value, suffix, dec, sub, tip in items:
                        with ui.element("div").classes("s4"):
                            theme.figure(label, value, suffix=suffix, decimals=dec, sub=sub, tooltip=tip)
                else:
                    for label in ("Text-to-SQL accuracy", "Median answer time", "Unsafe queries blocked"):
                        with ui.element("div").classes("s4"):
                            theme.figure(label, None, sub="Run scripts/evaluate.py to measure")

        with theme.section("How it works", "One question, four agent steps, every step visible"):
            with ui.element("div").classes("g12"):
                for i, (title, text) in enumerate(STEPS, 1):
                    with ui.element("div").classes("s3"):
                        ui.label(f"{i:02d}").classes("t48 text2").style("font-weight:400")
                        ui.label(title).classes("t20").style("margin-top:8px")
                        ui.label(text).classes("t16 text2").style("line-height:1.5; margin-top:6px")
