"""Ask page: one underlined question line, numbered agent steps, a headline answer, then SQL / Data / Chart in columns."""

import asyncio
import html as _html
import threading

from nicegui import app, ui

from app.services import ask_service
from app.ui import theme


def _history() -> list[str]:
    return app.storage.user.setdefault("history", [])


def _chart_options(spec: dict) -> dict:
    """Black and grey; red marks the one bar or point that matters (the largest bar, the latest point)."""
    c = theme.chart_colors()
    multi = len(spec["series"]) > 1
    opts = theme.base_chart()
    opts["xAxis"]["data"] = spec["x_values"]
    opts["legend"]["show"] = False
    opts["grid"]["right"] = 90 if multi and spec["type"] == "line" else 24
    horizontal = spec["type"] == "bar" and max((len(str(x)) for x in spec["x_values"]), default=0) > 14
    series = []
    for i, s in enumerate(spec["series"]):
        vals = list(s["values"])
        item = {"name": s["name"], "type": spec["type"], "data": vals, "smooth": False, "barMaxWidth": 22}
        color = c["greys"][min(i, 2)]
        item["itemStyle"] = {"color": color}
        item["lineStyle"] = {"color": color, "width": 2}
        if spec["type"] == "line":
            item["symbol"] = "none"
            if vals and i == 0 and vals[-1] is not None:
                item["data"] = vals[:-1] + [
                    {"value": vals[-1], "symbol": "circle", "symbolSize": 9, "itemStyle": {"color": c["accent"]}}
                ]
            if multi:
                item["endLabel"] = {"show": True, "formatter": "{a}", "color": color, "fontSize": 12}
                if i > 0:
                    item["yAxisIndex"] = 1
        elif not multi:
            nums = [v if isinstance(v, (int, float)) else float("-inf") for v in vals]
            top = nums.index(max(nums)) if nums else -1
            item["data"] = [
                {"value": v, "itemStyle": {"color": c["accent"] if j == top else color}} for j, v in enumerate(vals)
            ]
        series.append(item)
    opts["series"] = series
    if spec["type"] == "line" and multi:
        second = dict(opts["yAxis"], splitLine={"show": False})
        opts["yAxis"] = [dict(opts["yAxis"]), second]
    if horizontal:
        opts["xAxis"], opts["yAxis"] = (
            dict(opts["yAxis"], type="value"),
            dict(opts["xAxis"], type="category", inverse=True),
        )
        opts["xAxis"].pop("data", None)
        opts["yAxis"]["data"] = spec["x_values"]
        opts["grid"].update(left=8, top=8)
    return opts


def _headline(answer: str) -> tuple[str, str]:
    """Split the answer into a one-sentence headline and the rest."""
    text = (answer or "").strip()
    cut = next((i + 1 for i, ch in enumerate(text[:260]) if ch in ".!?" and text[i + 1 : i + 2] in ("", " ", "\n")), 0)
    if cut == 0:
        return text, ""
    return text[:cut].strip(), text[cut:].strip()


def _render_answer(container: ui.column, p: dict, ask) -> None:
    with container:
        head, rest = _headline(p.get("answer") or "")
        ui.label(head).classes("t32" if len(head) <= 180 else "t20").style("max-width:960px")
        if rest:
            ui.label(rest).classes("t16 text2").style("line-height:1.55; white-space:pre-wrap; max-width:760px")
        meta = []
        if p.get("cached"):
            meta.append("Cached demo answer")
        if p.get("sql"):
            meta.append("Read-only query guard")
        if p.get("total_ms"):
            meta.append(f"{p['total_ms'] / 1000:.1f} s")
        models = sorted({f"{m['provider']}:{m['model'].split('/')[-1]}" for m in p.get("llm", [])})
        meta.extend(models)
        if meta:
            ui.label(" / ".join(meta)).classes("label")
        if p.get("key_points"):
            with ui.column().classes("w-full gap-0").style("max-width:760px"):
                for i, kp in enumerate(p["key_points"], 1):
                    ui.html(
                        f'<div class="keypoint"><span class="n">{i:02d}</span><span>{_html.escape(kp)}</span></div>',
                        sanitize=False,
                    )
        with ui.element("div").classes("g12").style("margin-top:8px"):
            with ui.column().classes("s4 gap-2").style("min-width:0"):
                ui.label("SQL").classes("label")
                if p.get("sql"):
                    sql = p["sql"]
                    ui.label(_pretty_sql(sql)).classes("code-block w-full")
                    theme.button(
                        "Copy SQL",
                        on_click=lambda s=sql: (ui.clipboard.write(s), ui.notify("SQL copied", type=None)),
                    ).props("flat no-caps dense").classes("plain")
                else:
                    ui.label("No SQL was run for this question.").classes("t16 text2")
            with ui.column().classes("s4 gap-2 col-rule").style("min-width:0"):
                ui.label("Data").classes("label")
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
                        "t13 text2"
                    )
                else:
                    ui.label("The query returned no rows.").classes("t16 text2")
            with ui.column().classes("s4 gap-2 col-rule").style("min-width:0"):
                ui.label("Chart").classes("label")
                if p.get("chart"):
                    spec = p["chart"]
                    ui.label(f"{spec['series'][0]['name']} by {spec['x']}").classes("t13 text2")
                    theme.themed_chart(lambda s=spec: _chart_options(s), height="330px")
                else:
                    ui.label("No time or category column to chart. See the data.").classes("t16 text2")
        if p.get("follow_ups"):
            ui.label("Follow-up questions").classes("label").style("margin-top:8px")
            with ui.column().classes("w-full gap-0").style("max-width:760px"):
                for i, f in enumerate(p["follow_ups"], 1):
                    _row_link(i, f, lambda q=f: ask(q))


def _row_link(i: int, text: str, on_click) -> None:
    with ui.element("button").classes("row-link").props("type=button").on("click", on_click):
        ui.html(f'<span class="idx">{i:02d}</span>', sanitize=False)
        ui.label(text).classes("row-text")


def _pretty_sql(sql: str) -> str:
    try:
        import sqlglot

        return sqlglot.transpile(sql, read="postgres", write="postgres", pretty=True)[0]
    except Exception:
        return sql


def _step_html(n: int, ev: dict) -> str:
    status = ev.get("status", "done")
    name = _html.escape(ev["label"])
    detail = _html.escape(ev.get("detail", "") or "")
    return (
        f'<div class="step {status}"><span class="n">{n:02d}</span><span class="name">{name}</span>'
        f'<span class="d">{detail}</span><span class="ms">{ev["ms"] / 1000:.1f} s</span></div>'
    )


@ui.page("/ask")
def ask_page() -> None:
    with theme.page_shell("/ask", "Ask", "Plain-English questions answered with SQL, data and a chart"):
        with theme.section("Your question", first=True):
            with ui.element("div").classes("g12"):
                with ui.column().classes("s8 gap-3").style("min-width:0"):
                    question = (
                        ui.input(
                            placeholder="e.g. Which suppliers caused the most late shipments in Q3 2026?",
                            validation={"Please type at least 5 characters": lambda v: len(v.strip()) >= 5 or not v},
                        )
                        .props('aria-label="Your question" maxlength=500 lazy-rules')
                        .classes("w-full ask-input")
                    )
                    with ui.row().classes("w-full items-center gap-6"):
                        ask_btn = theme.button("Ask question").props("unelevated no-caps").classes("solid")
                        ui.label("Answers come from the live database through a read-only SQL guard.").classes(
                            "t13 text2"
                        )
                with ui.column().classes("s4 gap-2").style("min-width:0"):
                    ui.label("Examples (saved answers, always available)").classes("label")
                    with ui.column().classes("w-full gap-0"):
                        for i, ex in enumerate(ask_service.EXAMPLE_QUESTIONS, 1):
                            _row_link(i, ex, lambda q=ex: run_question(q))
                    ui.label("Your past questions").classes("label").style("margin-top:20px")
                    history_box = ui.column().classes("w-full gap-0")
        conversation = ui.column().classes("w-full gap-0")

        def render_history() -> None:
            history_box.clear()
            with history_box:
                hist = _history()
                if not hist:
                    ui.label("Questions you ask appear here.").classes("t13 text2")
                for i, q in enumerate(reversed(hist[-8:]), 1):
                    _row_link(i, q, lambda q=q: run_question(q))

        busy = {"on": False}
        intro: dict = {"el": None}

        async def run_question(q: str) -> None:
            q = (q or "").strip()
            if busy["on"]:
                ui.notify("Still working on the last question", type=None)
                return
            try:
                ask_service.validate(q)
            except ask_service.QuestionError as e:
                ui.notify(str(e), type=None)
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
                block = ui.element("section").classes("sec w-full").props("data-testid=answer")
            block.move(conversation, target_index=0)
            ui.run_javascript(
                "const r=matchMedia('(prefers-reduced-motion: reduce)').matches;"
                "document.querySelector('[data-testid=answer]')?.scrollIntoView({behavior:r?'auto':'smooth',block:'start'});"
            )
            with block:
                ui.label(q).classes("t20").style("max-width:960px; margin-bottom:12px")
                steps_box = ui.column().classes("gap-0 w-full steps").style("max-width:900px")
                working = ui.label("Working on it").classes("label")
                shimmer = theme.skeleton(10, rows=2)
                body = ui.column().classes("w-full gap-4").style("margin-top:12px")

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
            n = 0
            try:
                while True:
                    ev = await queue.get()
                    if ev["type"] == "step":
                        n += 1
                        with steps_box:
                            ui.html(_step_html(n, ev), sanitize=False)
                        continue
                    payload = ev["payload"]
                    shimmer.set_visibility(False)
                    working.set_visibility(False)
                    if payload.get("error") and not payload.get("rows"):
                        with body:
                            theme.error_state(
                                payload.get("answer") or "Something went wrong while answering.",
                                on_retry=lambda q=q: run_question(q),
                            )
                    else:
                        _render_answer(body, payload, run_question)
                        ui.notify("Answer ready", type=None, position="bottom-right")
                    break
            finally:
                busy["on"] = False
                ask_btn.props(remove="loading")

        ask_btn.on_click(lambda: run_question(question.value))
        question.on("keydown.enter", lambda: run_question(question.value))
        render_history()
        with conversation:
            intro["el"] = theme.empty_state(
                "Ask a question above, or pick an example, to watch the agent work step by step."
            )
