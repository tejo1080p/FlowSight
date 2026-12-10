"""Reports page: generate the weekly executive report, read past reports, semantic search (ChromaDB)."""

from nicegui import run, ui

from app.services import report_service
from app.ui import theme


@ui.page("/reports")
def reports_page() -> None:
    with theme.page_shell("/reports", "Reports", "Weekly executive summaries, saved and searchable"):
        state: dict = {"reports": [], "selected": None}
        with theme.section("Weekly reports", "Saved reports are searchable by meaning", first=True):
            with ui.row().classes("w-full items-end gap-6"):
                gen_btn = theme.button("Generate weekly report").props("unelevated no-caps").classes("solid")
                search_in = (
                    ui.input("Search past reports", placeholder="e.g. stockouts in Kolkata")
                    .props("clearable")
                    .classes("grow")
                    .style("min-width: 220px; max-width: 420px")
                )
                search_btn = theme.button("Search").props("flat no-caps").classes("plain")
        with ui.element("div").classes("g12").style("margin-top:40px"):
            list_col = ui.column().classes("s4 gap-0").style("min-width:0")
            viewer = ui.column().classes("s8 gap-3 col-rule").style("min-width:0")

        def show(rep: dict) -> None:
            state["selected"] = rep
            viewer.clear()
            with viewer:
                with ui.row().classes("w-full items-center justify-between gap-2"):
                    ui.label(rep["title"]).classes("label")
                    theme.button(
                        "Download Markdown",
                        on_click=lambda r=rep: ui.download.content(
                            r["markdown"].encode("utf-8"), f"flowsight-report-{r['period_start']}.md"
                        ),
                    ).props("flat dense no-caps").classes("plain")
                ui.markdown(rep["markdown"], extras=["tables"]).classes("w-full")

        def render_list(items: list[dict], heading: str) -> None:
            list_col.clear()
            with list_col:
                ui.label(heading).classes("label").style("margin-bottom:8px")
                if not items:
                    ui.label("Nothing here yet.").classes("t13 text2")
                for r in items:
                    full = next((x for x in state["reports"] if x["report_id"] == r["report_id"]), r)
                    sub = (
                        r.get("created_at", "")[:16].replace("T", " ")
                        if "created_at" in r
                        else f"match distance {r.get('distance')}"
                    )
                    with (
                        ui.element("button")
                        .classes("row-link")
                        .props("type=button")
                        .on("click", lambda f=full: show(f))
                    ):
                        with ui.column().classes("gap-0 items-start"):
                            ui.label(r["title"]).classes("row-text")
                            ui.label(sub).classes("t13 text2")

        async def load() -> None:
            viewer.clear()
            with viewer:
                theme.skeleton(18, rows=6)
            try:
                state["reports"] = await run.io_bound(report_service.list_reports, 50, 0)
            except Exception:
                viewer.clear()
                with viewer:
                    theme.error_state("We could not load reports right now.", on_retry=load)
                return
            render_list(state["reports"], "Saved reports")
            viewer.clear()
            if state["reports"]:
                show(state["reports"][0])
            else:
                with viewer:
                    theme.empty_state(
                        "No reports yet. Generate the first weekly report.", "Generate weekly report", generate
                    )

        async def generate() -> None:
            gen_btn.props("loading")
            viewer.clear()
            with viewer:
                ui.label("Collecting KPIs, supplier risk and stock levels, then writing the summary").classes(
                    "t16 text2"
                )
                theme.skeleton(18, rows=8)
            try:
                rep = await run.io_bound(report_service.generate_weekly)
                state["reports"] = await run.io_bound(report_service.list_reports, 50, 0)
                render_list(state["reports"], "Saved reports")
                show(next(r for r in state["reports"] if r["report_id"] == rep["report_id"]))
                ui.notify("Report generated and saved", type=None)
            except Exception:
                viewer.clear()
                with viewer:
                    theme.error_state("The report could not be generated right now.", on_retry=generate)
            finally:
                gen_btn.props(remove="loading")

        async def search() -> None:
            q = (search_in.value or "").strip()
            if len(q) < 2:
                render_list(state["reports"], "Saved reports")
                return
            search_btn.props("loading")
            try:
                hits = await run.io_bound(lambda: report_service.ReportIndex.get().search(q, 8))
                render_list(hits, f"Best matches for “{q}”")
            except Exception:
                ui.notify("Search is unavailable right now", type=None)
            finally:
                search_btn.props(remove="loading")

        gen_btn.on_click(generate)
        search_btn.on_click(search)
        search_in.on("keydown.enter", search)
        ui.timer(0.05, load, once=True)
