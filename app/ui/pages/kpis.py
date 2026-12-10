"""KPI page: 4 stat cards + monthly trends, with date-range and region filters. Pure SQL, no LLM."""

from datetime import date, datetime

from nicegui import run, ui

from app.services import kpi_service
from app.ui import theme


def _crore(x: float) -> float:
    return x / 1e7


def _line(months: list[dict], key: str, unit: str, bar: bool = False) -> dict:
    """Black line, red only on the latest point; the last value is printed on the line."""
    c = theme.chart_colors()
    o = theme.base_chart("", unit)
    o["xAxis"]["data"] = [_mon(m["month"]) for m in months]
    vals = [round(m[key] / 1e7, 3) if key == "revenue" else m[key] for m in months]
    o["legend"]["show"] = False
    o["grid"]["right"] = 64
    if bar:
        o["series"] = [
            {
                "name": key,
                "type": "bar",
                "barMaxWidth": 22,
                "data": [
                    {"value": v, "itemStyle": {"color": c["accent"] if i == len(vals) - 1 else c["greys"][0]}}
                    for i, v in enumerate(vals)
                ],
            }
        ]
        return o
    last = {
        "value": vals[-1],
        "symbol": "circle",
        "symbolSize": 10,
        "itemStyle": {"color": c["accent"]},
        "label": {"show": True, "position": "right", "color": c["accent"], "fontSize": 13, "fontWeight": 600},
    }
    o["series"] = [
        {
            "name": key,
            "type": "line",
            "symbol": "none",
            "data": vals[:-1] + [last],
            "lineStyle": {"color": c["greys"][0], "width": 2},
            "itemStyle": {"color": c["greys"][0]},
        }
    ]
    o["yAxis"]["scale"] = True  # zoom to the data range so small changes in % are visible
    return o


def _p(v: float | None) -> str:
    return "n/a" if v is None else f"{v:.1f}%"


def _mon(iso: str) -> str:
    return datetime.strptime(iso[:7], "%Y-%m").strftime("%b %y")


def _delta(cur: float | None, prev: float | None, pct: bool, unit: str = "pts") -> str:
    if cur is None or prev is None:
        return ""
    if pct and prev:
        return f"{100 * (cur - prev) / prev:+.1f}% vs previous month"
    return f"{cur - prev:+.1f} {unit} vs previous month"


@ui.page("/kpis")
def kpis_page() -> None:
    with theme.page_shell("/kpis", "KPIs", "Revenue, margin, delivery and inventory health, computed directly in SQL"):
        state: dict = {}
        with theme.section("Period", first=True):
            with ui.row().classes("w-full items-end gap-6"):
                start_in = ui.input("From").props("type=date").classes("w-44")
                end_in = ui.input("To").props("type=date").classes("w-44")
                region_in = (
                    ui.select({"": "All regions", **{r: r for r in kpi_service.REGIONS}}, value="", label="Region")
                    .props("options-dense")
                    .classes("w-44")
                )
                apply_btn = theme.button("Apply filters").props("unelevated no-caps").classes("solid")
                ui.label("Data covers Dec 2025 to Nov 2026 (INR).").classes("t13 text2")
        content = ui.column().classes("w-full gap-0")

        async def load() -> None:
            content.clear()
            with content:
                with ui.element("div").classes("g12").style("margin-top:40px"):
                    for _ in range(4):
                        with ui.element("div").classes("s3"):
                            theme.skeleton(110)
            try:
                if not state:
                    f = await run.io_bound(kpi_service.default_filter)
                    state.update(start=f.start, end=f.end)
                    start_in.value, end_in.value = f.start.isoformat(), f.end.isoformat()
                s = date.fromisoformat(start_in.value or state["start"].isoformat())
                e = date.fromisoformat(end_in.value or state["end"].isoformat())
                if s > e:
                    content.clear()
                    with content:
                        theme.empty_state("The start date must be on or before the end date.")
                    return
                data = await run.io_bound(kpi_service.summary, kpi_service.KpiFilter(s, e, region_in.value or None))
            except Exception:
                content.clear()
                with content:
                    theme.error_state(
                        "We could not load the KPIs right now. The database may be waking up.", on_retry=load
                    )
                return
            content.clear()
            months = data["months"]
            with content:
                if not months:
                    theme.empty_state("No orders in this date range. Widen the range or pick another region.")
                    return
                cur, prev = months[-1], (months[-2] if len(months) > 1 else None)
                label = _mon(cur["month"])
                avg_rev = data["revenue"] / len(months)
                with ui.element("div").classes("g12").style("margin-top:40px"):
                    with ui.element("div").classes("s3"):
                        theme.figure(
                            "Revenue",
                            _crore(data["revenue"]),
                            prefix="₹",
                            suffix=" Cr",
                            decimals=2,
                            sub=f"{data['orders']:,} shipped orders, ₹{_crore(avg_rev):.2f} Cr a month. "
                            + _delta(cur["revenue"], prev and prev["revenue"], True),
                            tooltip="Sum of order revenue after discounts, in crore rupees (1 Cr = 10 million)",
                        )
                    with ui.element("div").classes("s3"):
                        theme.figure(
                            "Gross margin",
                            data["gross_margin_pct"],
                            suffix="%",
                            decimals=1,
                            sub=f"{label}: {_p(cur['gross_margin_pct'])}. "
                            + _delta(cur["gross_margin_pct"], prev and prev["gross_margin_pct"], False),
                            tooltip="100 × (revenue − cost of goods − shipping) ÷ revenue",
                        )
                    with ui.element("div").classes("s3"):
                        theme.figure(
                            "On-time delivery",
                            data["on_time_pct"],
                            suffix="%",
                            decimals=1,
                            sub=f"{label}: {_p(cur['on_time_pct'])}. "
                            + _delta(cur["on_time_pct"], prev and prev["on_time_pct"], False),
                            tooltip="100 − late shipments ÷ delivered shipments",
                        )
                    with ui.element("div").classes("s3"):
                        theme.figure(
                            "Inventory turnover",
                            data["inventory_turnover_annualised"],
                            suffix="×",
                            decimals=1,
                            sub="Annualised; higher means stock sells faster.",
                            tooltip="Cost of goods sold per year ÷ average inventory value at cost",
                        )
                with ui.element("div").classes("g12").style("margin-top:56px"):
                    for key, unit, bar, title in [
                        ("revenue", "₹ Cr", True, "Monthly revenue (₹ crore)"),
                        ("gross_margin_pct", "%", False, "Gross margin (%)"),
                        ("on_time_pct", "%", False, "On-time delivery (%)"),
                        ("inventory_turnover_annualised", "×", False, "Inventory turnover (annualised, ×)"),
                    ]:
                        with ui.element("div").classes("s6"), theme.section(title):
                            theme.themed_chart(lambda k=key, u=unit, b=bar: _line(months, k, u, b), height="260px")

        apply_btn.on_click(load)
        ui.timer(0.05, load, once=True)
