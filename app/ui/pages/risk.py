"""Risk page: risk agent briefing, supplier x month late-shipment heatmap, ranked risk list, anomalies, low stock."""

import html as _html
import re
from datetime import timedelta

from nicegui import run, ui

from app.repositories import analytics_repo
from app.services import kpi_service, risk_service
from app.ui import theme


def _plain(text: str) -> str:
    """Turn metric keys the model sometimes copies (late_pct41.9) into plain words (late rate 41.9%)."""
    return re.sub(r"(\w+?)_pct\s*(\d+(?:\.\d+)?)%?", r"\1 rate \2%", text)


SEV_KIND = {"CRITICAL": "danger", "HIGH": "danger", "MEDIUM": "warning", "LOW": "success"}


def _heatmap_options(hm: dict) -> dict:
    c = theme.chart_colors()
    data = [[j, i, v] for i, row in enumerate(hm["values"]) for j, v in enumerate(row) if v is not None]
    return {
        "backgroundColor": "transparent",
        "textStyle": {"fontFamily": "Inter Tight, Helvetica Neue, Arial, sans-serif", "color": c["text"]},
        "tooltip": {
            "position": "top",
            "backgroundColor": c["bg"],
            "borderColor": c["rule"],
            "textStyle": {"color": c["text"], "fontSize": 12},
        },
        "grid": {"left": 8, "right": 16, "top": 8, "bottom": 64, "containLabel": True},
        "xAxis": {
            "type": "category",
            "data": hm["months"],
            "axisLabel": {"color": c["text2"], "fontSize": 11},
            "axisLine": {"lineStyle": {"color": c["hair"]}},
            "splitArea": {"show": False},
        },
        "yAxis": {
            "type": "category",
            "data": hm["suppliers"],
            "inverse": True,
            "axisLabel": {"color": c["text2"], "fontSize": 11},
            "axisLine": {"lineStyle": {"color": c["hair"]}},
        },
        "visualMap": {
            "min": 0,
            "max": 50,
            "calculable": False,
            "orient": "horizontal",
            "left": "center",
            "bottom": 0,
            "text": ["50% late", "0%"],
            "textStyle": {"color": c["text2"], "fontSize": 11},
            "inRange": {"color": [c["bg"], c["accent"]]},  # one red at rising strength
            "itemHeight": 120,
        },
        "series": [
            {
                "type": "heatmap",
                "data": data,
                "name": "Late shipments %",
                "itemStyle": {"borderColor": c["hair"], "borderWidth": 1},
                "emphasis": {"itemStyle": {"borderColor": c["rule"], "borderWidth": 2}},
            }
        ],
    }


@ui.page("/risk")
def risk_page() -> None:
    with theme.page_shell("/risk", "Risk", "Late suppliers, stock shortages and unusual spikes, ranked by severity"):
        content = ui.column().classes("w-full gap-0")
        panel, panel_body = theme.side_panel()

        def open_supplier(row: dict, heat: dict) -> None:
            panel_body.clear()
            name = row.get("supplier")
            with panel_body:
                with ui.row().classes("w-full items-start justify-between no-wrap"):
                    ui.label(name).classes("t32")
                    theme.button("Close", on_click=panel.close).props("flat no-caps dense aria-label=Close").classes(
                        "plain"
                    )
                theme.pill(row.get("severity", ""), SEV_KIND.get(row.get("severity"), "neutral"))
                ui.label(f"{row.get('category')} supplier, risk score {row.get('score')}").classes("t16 text2")
                with ui.element("div").classes("g12").style("row-gap:20px"):
                    for label, key, unit in [
                        ("Late shipments", "late_pct", "%"),
                        ("Avg delay when late", "avg_delay_days", " days"),
                        ("Stock lines below reorder", "below_reorder_pct", "%"),
                        ("Stockouts now", "stockouts", ""),
                        ("Return rate", "return_pct", "%"),
                        ("Loss-making orders", "loss_order_pct", "%"),
                    ]:
                        with ui.column().classes("s6 gap-0").style("border-top:1px solid var(--hair); padding-top:8px"):
                            ui.label(f"{row.get(key)}{unit}").classes("t32 num")
                            ui.label(label).classes("label")
                if name in heat["suppliers"]:
                    vals = heat["values"][heat["suppliers"].index(name)]
                    ui.label("Late shipments by month (%)").classes("label")

                    def build(v=vals) -> dict:
                        c = theme.chart_colors()
                        o = theme.base_chart("", "%")
                        o["xAxis"]["data"] = heat["months"]
                        o["legend"]["show"] = False
                        pts = [x for x in v]
                        last = next((i for i in range(len(pts) - 1, -1, -1) if pts[i] is not None), None)
                        if last is not None:
                            pts[last] = {
                                "value": pts[last],
                                "symbol": "circle",
                                "symbolSize": 9,
                                "itemStyle": {"color": c["accent"]},
                            }
                        o["series"] = [
                            {
                                "name": "Late %",
                                "type": "line",
                                "symbol": "none",
                                "data": pts,
                                "lineStyle": {"color": c["greys"][0], "width": 2},
                                "itemStyle": {"color": c["greys"][0]},
                            }
                        ]
                        return o

                    theme.themed_chart(build, height="220px")
                ui.label(
                    "Score = 0.4 × delivery + 0.3 × inventory + 0.2 × quality + 0.1 × financial, each rate scaled "
                    "against a clearly-bad level (30% late, 30% lines low, 12% returns, 25% loss orders)."
                ).classes("t13 text2").style("line-height: 1.5")
            panel.open()

        async def load() -> None:
            content.clear()
            with content:
                with ui.column().classes("w-full gap-3").style("margin-top:40px"):
                    theme.skeleton(24, rows=3)
            try:
                f = await run.io_bound(kpi_service.default_filter)
                start = f.end - timedelta(days=89)
                scores = await run.io_bound(risk_service.supplier_scores, start, f.end)
                heat = await run.io_bound(risk_service.heatmap, f.start, f.end)
                flags = await run.io_bound(risk_service.anomalies, f.start, f.end)
                below = await run.io_bound(analytics_repo.items_below_reorder, 200, 0)
            except Exception:
                content.clear()
                with content:
                    theme.error_state(
                        "We could not load the risk data right now. The database may be waking up.", on_retry=load
                    )
                return
            content.clear()
            with content:
                with theme.section(
                    "Risk agent briefing", f"Last 90 days, {start:%d %b} to {f.end:%d %b %Y}", first=True
                ):
                    brief_body = ui.column().classes("w-full gap-2").style("max-width:900px")
                    with brief_body:
                        theme.skeleton(16, rows=3)

                counts = {k: sum(1 for s in scores if s["severity"] == k) for k in ("CRITICAL", "HIGH", "MEDIUM")}
                with ui.element("div").classes("g12").style("margin-top:48px"):
                    with ui.element("div").classes("s4"):
                        theme.figure(
                            "Suppliers at high or critical risk",
                            counts["CRITICAL"] + counts["HIGH"],
                            sub=f"{counts['MEDIUM']} more at medium, of {len(scores)} suppliers",
                            tooltip="Weighted score ≥ 0.5 (delivery 40%, inventory 30%, quality 20%, financial 10%)",
                        )
                    with ui.element("div").classes("s4"):
                        theme.figure(
                            "Stock lines at or below reorder level",
                            len(below),
                            sub=f"{sum(1 for b in below if b['status'] == 'Stockout')} out of stock now",
                            tooltip="Product × warehouse lines on the latest month-end snapshot",
                        )
                    with ui.element("div").classes("s4"):
                        theme.figure(
                            "Late-rate anomalies",
                            len(flags),
                            sub="Supplier-months above 2σ of their own history",
                            tooltip="z = (month late rate − supplier's earlier mean) ÷ its standard deviation",
                        )

                with theme.section(
                    "Late shipments by supplier and month",
                    "Stronger red means a higher share of shipments arrived after the planned date",
                ):
                    h = max(320, 18 * len(heat["suppliers"]) + 90)
                    theme.themed_chart(lambda: _heatmap_options(heat), height=f"{h}px")

                with theme.section("Supplier risk ranking (last 90 days)", "Click a row for details"):
                    rows = [
                        {**s, "severity_html": theme.pill_html(s["severity"], SEV_KIND[s["severity"]])} for s in scores
                    ]
                    cols = [
                        {"headerName": "Supplier", "field": "supplier", "minWidth": 180, "pinned": "left"},
                        {"headerName": "Severity", "field": "severity_html", "minWidth": 130, "filter": False},
                        {"headerName": "Score", "field": "score", "numeric": True},
                        {"headerName": "Late %", "field": "late_pct", "numeric": True},
                        {"headerName": "Avg delay (days)", "field": "avg_delay_days", "numeric": True, "minWidth": 130},
                        {"headerName": "Low stock %", "field": "below_reorder_pct", "numeric": True, "minWidth": 110},
                        {"headerName": "Returns %", "field": "return_pct", "numeric": True},
                        {"headerName": "Category", "field": "category", "minWidth": 130},
                    ]
                    theme.aggrid(
                        rows, cols, height="420px", html_cols=[1], on_row_click=lambda r: open_supplier(r, heat)
                    )

                with ui.element("div").classes("g12"):
                    with (
                        ui.element("div").classes("s4").style("min-width:0"),
                        theme.section("Anomaly flags", "A supplier's late rate jumped well above its usual level"),
                    ):
                        if flags:
                            with ui.column().classes("w-full gap-0 hair-list"):
                                for fl in flags[:8]:
                                    with ui.row().classes("w-full items-center justify-between no-wrap gap-2"):
                                        with ui.column().classes("gap-0 min-w-0"):
                                            ui.label(fl["supplier"]).classes("t16 ellipsis")
                                            ui.label(f"{fl['month']}, usual {fl['baseline_pct']}% late").classes(
                                                "t13 text2"
                                            )
                                        with ui.row().classes("items-center gap-3 no-wrap"):
                                            ui.label(f"{fl['late_pct']}%").classes(
                                                "t20 num" + (" red" if fl["z_score"] >= 5 else "")
                                            )
                                            ui.label(f"z {fl['z_score']}").classes("t13 text2 num")
                        else:
                            theme.empty_state("No unusual spikes in this period.")
                    with (
                        ui.element("div").classes("s8").style("min-width:0"),
                        theme.section("Items at or below reorder level", "Latest month-end snapshot"),
                    ):
                        if below:
                            rows_b = [
                                {
                                    **b,
                                    "status_html": theme.pill_html(
                                        b["status"], "danger" if b["status"] == "Stockout" else "warning"
                                    ),
                                }
                                for b in below
                            ]
                            cols_b = [
                                {"headerName": "Product", "field": "product", "minWidth": 160},
                                {"headerName": "Warehouse", "field": "warehouse", "minWidth": 100},
                                {"headerName": "Stock", "field": "stock_on_hand", "numeric": True, "minWidth": 80},
                                {
                                    "headerName": "Reorder at",
                                    "field": "reorder_level",
                                    "numeric": True,
                                    "minWidth": 100,
                                },
                                {"headerName": "Status", "field": "status_html", "filter": False, "minWidth": 130},
                            ]
                            theme.aggrid(rows_b, cols_b, height="360px", html_cols=[4], page_size=10)
                        else:
                            theme.empty_state("Every item is above its reorder level.")

            # LLM briefing loads last so the numbers appear first.
            summary, cached = await run.io_bound(risk_service.agent_summary, scores, flags, len(below))
            brief_body.clear()
            with brief_body:
                if summary is None:
                    ui.label(
                        "The AI briefing is unavailable right now (free-tier limit). The numbers below are complete."
                    ).classes("t20 text2").style("font-weight:400")
                    return
                if cached:
                    ui.label("Cached answer").classes("label")
                ui.label(_plain(summary.headline)).classes("t32")
                with ui.column().classes("w-full gap-0").style("margin-top:8px"):
                    for i, a in enumerate(summary.actions, 1):
                        ui.html(
                            f'<div class="keypoint"><span class="n">{i:02d}</span><span>{_html.escape(_plain(a))}</span></div>',
                            sanitize=False,
                        )

        ui.timer(0.05, load, once=True)
