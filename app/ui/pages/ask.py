"""Ask page: past questions (left), conversation (centre), answer cards with Answer / SQL / Data / Chart tabs."""

import asyncio
import threading

from nicegui import app, ui

from app.services import ask_service
from app.ui import theme

STATUS_ICON = {
    "done": ("check_circle", "var(--success)"),
    "warn": ("change_circle", "var(--warning)"),
    "error": ("error", "var(--danger)"),
    "running": ("progress_activity", "var(--accent)"),
}


def _history() -> list[str]:
    return app.storage.user.setdefault("history", [])


def _chart_options(spec: dict) -> dict:
    opts = theme.base_chart(spec["x"], spec["series"][0]["name"] if len(spec["series"]) == 1 else "")
    opts["xAxis"]["data"] = spec["x_values"]
    horizontal = spec["type"] == "bar" and max((len(x) for x in spec["x_values"]), default=0) > 14
    series = []
    for i, s in enumerate(spec["series"]):
        item = {
            "name": s["name"],
            "type": spec["type"],
            "data": s["values"],
            "smooth": False,
            "showSymbol": len(s["values"]) <= 24,
            "barMaxWidth": 28,
        }
        if i > 0 and spec["type"] == "line":
            item["yAxisIndex"] = 1
        series.append(item)
    opts["series"] = series
    if spec["type"] == "line" and len(series) > 1:
        second = dict(opts["yAxis"])
        second["name"] = spec["series"][1]["name"]
        second["splitLine"] = {"show": False}
        opts["yAxis"] = [dict(opts["yAxis"], name=spec["series"][0]["name"]), second]
    if horizontal:
        opts["xAxis"], opts["yAxis"] = (
            dict(opts["yAxis"], type="value"),
            dict(opts["xAxis"], type="category", inverse=True),
        )
        opts["xAxis"].pop("data", None)
        opts["yAxis"]["data"] = spec["x_values"]
        opts["grid"]["left"] = 8
        opts["tooltip"]["trigger"] = "axis"
    return opts


def _render_answer(container: ui.column, p: dict, ask) -> None:
    with container:
        with ui.row().classes("items-center gap-2"):
            if p.get("cached"):
                theme.pill("Cached demo answer", "accent").tooltip(
                    "Saved answer for an example question, so the demo works even when the free LLM quota is used up"
                )
            if p.get("sql"):
                theme.pill("Read-only query guard", "success").tooltip(
                    "Single SELECT only, LIMIT 200, read-only Postgres role, 10 s timeout"
                )
            if p.get("total_ms"):
                ui.label(f"{p['total_ms'] / 1000:.1f} s").classes("t12 text2 num")
            models = sorted({f"{m['provider']}:{m['model'].split('/')[-1]}" for m in p.get("llm", [])})
            if models:
                ui.label(" · ".join(models)).classes("t12 text2 mono")
        with (
            ui.tabs()
            .classes("w-full")
            .props("align=left dense no-caps inline-label active-color=primary indicator-color=primary") as tabs
        ):
            t_ans = ui.tab("Answer", icon="chat")
            t_sql = ui.tab("SQL", icon="code")
            t_data = ui.tab("Data", icon="table_rows")
            t_chart = ui.tab("Chart", icon="bar_chart")
        with ui.tab_panels(tabs, value=t_ans).classes("w-full").style("background: transparent"):
            with ui.tab_panel(t_ans).classes("px-0 gap-3"):
                ui.label(p.get("answer") or "").classes("t16 text1").style("line-height: 1.6; white-space: pre-wrap")
                for kp in p.get("key_points", []):
                    with ui.row().classes("gap-2 no-wrap items-start"):
                        ui.icon("arrow_right", size="20px").classes("accent")
                        ui.label(kp).classes("t14 text2").style("line-height: 1.5")
            with ui.tab_panel(t_sql).classes("px-0 gap-2"):
                if p.get("sql"):
                    sql = p["sql"]
                    with ui.row().classes("w-full justify-end"):
                        ui.button(
                            "Copy SQL",
                            icon="content_copy",
                            on_click=lambda s=sql: (ui.clipboard.write(s), ui.notify("SQL copied", type="positive")),
                        ).props("flat dense no-caps color=primary")
                    ui.label(_pretty_sql(sql)).classes("code-block w-full")
                else:
                    theme.empty_state("No SQL was run for this question.", icon="code_off")
            with ui.tab_panel(t_data).classes("px-0"):
                if p.get("rows"):
                    cols = p["columns"]
                    numeric = {
                        i
                        for i, _ in enumerate(cols)
                        if all(isinstance(r[i], (int, float)) or r[i] is None for r in p["rows"])
                    }
                    defs = [{"headerName": c, "field": f"c{i}", "numeric": i in numeric} for i, c in enumerate(cols)]
                    rows = [{f"c{i}": v for i, v in enumerate(r)} for r in p["rows"]]
                    theme.aggrid(rows, defs, height="360px", page_size=10)
                    ui.label(f"{len(rows)} rows" + (" (limited to 200)" if p.get("truncated") else "")).classes(
                        "t12 text2"
                    )
                else:
                    theme.empty_state("The query returned no rows.", icon="table_rows")
            with ui.tab_panel(t_chart).classes("px-0"):
                if p.get("chart"):
                    spec = p["chart"]
                    theme.themed_chart(lambda s=spec: _chart_options(s), height="340px")
                else:
                    theme.empty_state(
                        "This result has no time or category column to chart. See the Data tab.", icon="bar_chart"
                    )
        if p.get("follow_ups"):
            ui.label("Follow-up questions").classes("t12 text2 mt-1")
            with ui.row().classes("gap-2"):
                for f in p["follow_ups"]:
                    ui.button(f, on_click=lambda q=f: ask(q)).props("flat no-caps").classes("chip")


def _pretty_sql(sql: str) -> str:
    try:
        import sqlglot

        return sqlglot.transpile(sql, read="postgres", write="postgres", pretty=True)[0]
    except Exception:
        return sql


def _step_row(parent: ui.column, label: str) -> tuple[ui.icon, ui.label, ui.label]:
    with parent, ui.element("div").classes("step-row"):
        icon = ui.icon("progress_activity", size="18px").style("color: var(--accent)").classes("animate-spin")
        with ui.column().classes("gap-0 min-w-0"):
            with ui.row().classes("gap-2 items-baseline"):
                ui.label(label).classes("t14 w500 text1")
                timing = ui.label("").classes("t12 text2 num")
            detail = ui.label("").classes("t12 text2").style("line-height: 1.4")
    return icon, timing, detail


@ui.page("/ask")
def ask_page() -> None:
    with theme.page_shell("/ask", "Ask", "Plain-English questions answered with SQL, data and a chart"):
        with ui.row().classes("w-full gap-6 no-wrap items-start").style("flex-wrap: wrap"):
            # ----- left column: past questions
            with ui.column().classes("gap-2").style("flex: 0 0 240px; min-width: 200px"):
                ui.label("Your past questions").classes("t12 text2 w500")
                history_box = ui.column().classes("gap-1 w-full")

            # ----- centre: input + conversation
            with ui.column().classes("gap-4").style("flex: 1 1 560px; min-width: 0"):
                with ui.card().classes("card w-full gap-3"):
                    question = (
                        ui.textarea(
                            "Your question",
                            placeholder="e.g. Which suppliers caused the most late shipments in Q3 2026?",
                            validation={"Please type at least 5 characters": lambda v: len(v.strip()) >= 5 or not v},
                        )
                        .props("outlined autogrow counter maxlength=500 lazy-rules")
                        .classes("w-full")
                    )
                    with ui.row().classes("w-full items-center justify-between gap-2"):
                        ui.label("Answers come from the live database through a read-only SQL guard.").classes(
                            "t12 text2"
                        )
                        ask_btn = ui.button("Ask question", icon="send").props("unelevated color=primary no-caps")
                examples_box = ui.column().classes("gap-2 w-full")
                with examples_box:
                    ui.label("Try an example (saved answers, always available)").classes("t12 text2 w500")
                    with ui.row().classes("gap-2"):
                        for ex in ask_service.EXAMPLE_QUESTIONS:
                            ui.button(ex, on_click=lambda q=ex: run_question(q)).props("flat no-caps").classes("chip")
                conversation = ui.column().classes("gap-4 w-full")

        def render_history() -> None:
            history_box.clear()
            with history_box:
                hist = _history()
                if not hist:
                    ui.label("Questions you ask appear here.").classes("t12 text2")
                for q in reversed(hist[-15:]):
                    ui.button(q, on_click=lambda q=q: run_question(q)).props("flat no-caps align=left").classes(
                        "chip w-full"
                    ).style("border-radius: 8px")

        busy = {"on": False}
        intro: dict = {"el": None}

        async def run_question(q: str) -> None:
            q = (q or "").strip()
            if busy["on"]:
                ui.notify("Still working on the last question", type="warning")
                return
            try:
                ask_service.validate(q)
            except ask_service.QuestionError as e:
                ui.notify(str(e), type="warning")
                return
            busy["on"] = True
            if intro["el"] is not None:
                intro["el"].delete()
                intro["el"] = None
            ask_btn.props("loading")
            question.value = ""
            hist = _history()
            if q in hist:
                hist.remove(q)
            hist.append(q)
            app.storage.user["history"] = hist[-30:]
            render_history()

            with conversation:
                card = ui.card().classes("card w-full gap-3")
            card.move(conversation, target_index=0)
            with card:
                with ui.row().classes("items-start gap-2 no-wrap"):
                    ui.icon("person", size="20px").classes("text2")
                    ui.label(q).classes("t16 w600 text1")
                steps_box = ui.column().classes("gap-0 w-full")
                shimmer = theme.skeleton(height=14, rows=3)
                body = ui.column().classes("w-full gap-3")

            loop = asyncio.get_running_loop()
            queue: asyncio.Queue = asyncio.Queue()

            def worker() -> None:
                try:
                    for ev in ask_service.ask_events(q):
                        loop.call_soon_threadsafe(queue.put_nowait, ev)
                except Exception as e:  # never show tracebacks to users
                    loop.call_soon_threadsafe(
                        queue.put_nowait, {"type": "final", "payload": {"question": q, "answer": None, "error": str(e)}}
                    )

            threading.Thread(target=worker, daemon=True).start()
            current = None
            try:
                while True:
                    ev = await queue.get()
                    if ev["type"] == "step":
                        shimmer.set_visibility(False)
                        icon, timing, detail = _step_row(steps_box, ev["label"])
                        name, color = STATUS_ICON.get(ev["status"], STATUS_ICON["done"])
                        icon.props(f"name={name}").classes(remove="animate-spin").style(f"color: {color}")
                        timing.text = f"{ev['ms'] / 1000:.1f} s"
                        detail.text = ev.get("detail", "")
                        current = icon
                        continue
                    payload = ev["payload"]
                    shimmer.set_visibility(False)
                    if payload.get("error") and not payload.get("rows"):
                        with body:
                            theme.error_state(
                                payload.get("answer") or "Something went wrong while answering.",
                                on_retry=lambda q=q: run_question(q),
                            )
                    else:
                        _render_answer(body, payload, run_question)
                        ui.notify("Answer ready", type="positive", position="bottom-right")
                    break
            finally:
                _ = current
                busy["on"] = False
                ask_btn.props(remove="loading")

        ask_btn.on_click(lambda: run_question(question.value))
        question.on("keydown.ctrl.enter", lambda: run_question(question.value))
        render_history()
        with conversation:
            intro["el"] = theme.empty_state(
                "Ask a question above or pick an example to see the agent work step by step.", icon="forum"
            )
