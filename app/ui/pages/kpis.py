"""KPI page: 4 stat cards + monthly trends, with date-range and region filters. Pure SQL, no LLM."""

from datetime import date

from nicegui import run, ui

from app.services import kpi_service
from app.ui import theme


def _crore(x: float) -> float:
    return x / 1e7


def _line(months: list[dict], key: str, name: str, unit: str, bar: bool = False) -> dict:
    o = theme.base_chart("Month", unit)
    o["xAxis"]["data"] = [m["month"][:7] for m in months]
    vals = [m[key] for m in months]
    o["series"] = [
        {
            "name": name,
            "type": "bar" if bar else "line",
            "data": vals,
            "barMaxWidth": 28,
            "showSymbol": True,
            "symbolSize": 6,
            "areaStyle": None if bar else {"opacity": 0.08},
        }
    ]
    o["legend"]["show"] = False
    if not bar:
        o["yAxis"]["scale"] = True  # zoom to the data range so small changes in % are visible
    return o


@ui.page("/kpis")
def kpis_page() -> None:
    with theme.page_shell("/kpis", "KPIs", "Revenue, margin, delivery and inventory health, computed directly in SQL"):
        state: dict = {}
        with ui.card().classes("card w-full"):
            with ui.row().classes("w-full items-end gap-4"):
                start_in = ui.input("From").props("outlined dense type=date").classes("w-44")
                end_in = ui.input("To").props("outlined dense type=date").classes("w-44")
                region_in = (
                    ui.select({"": "All regions", **{r: r for r in kpi_service.REGIONS}}, value="", label="Region")
                    .props("outlined dense")
                    .classes("w-44")
                )
                apply_btn = ui.button("Apply filters", icon="filter_alt").props("unelevated color=primary no-caps")
                ui.label("Data covers Dec 2025 to Nov 2026 (INR).").classes("t12 text2")
        content = ui.column().classes("w-full gap-6")

        async def load() -> None:
            content.clear()
            with content:
                with ui.grid().classes("w-full gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4"):
                    for _ in range(4):
                        theme.skeleton(110)
                theme.skeleton(300)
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
                        theme.empty_state("The start date must be on or before the end date.", icon="event_busy")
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
                    theme.empty_state(
                        "No orders in this date range. Widen the range or pick another region.", icon="event_busy"
                    )
                    return
                avg_rev = data["revenue"] / len(months)
                with ui.grid().classes("w-full gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4"):
                    theme.stat_card(
                        "Revenue",
                        _crore(data["revenue"]),
                        prefix="₹",
                        suffix=" Cr",
                        decimals=2,
                        sub=f"{data['orders']:,} orders · ₹{_crore(avg_rev):.2f} Cr per month",
                        tooltip="Sum of order revenue after discounts, in crore rupees (1 Cr = 10 million)",
                    )
                    theme.stat_card(
                        "Gross margin",
                        data["gross_margin_pct"],
                        suffix="%",
                        decimals=1,
                        sub="Revenue minus product cost and shipping",
                        tooltip="100 × (revenue − cost of goods − shipping) ÷ revenue",
                    )
                    theme.stat_card(
                        "On-time delivery",
                        data["on_time_pct"],
                        suffix="%",
                        decimals=1,
                        sub="Delivered on or before the planned date",
                        tooltip="100 − late shipments ÷ delivered shipments",
                    )
                    theme.stat_card(
                        "Inventory turnover",
                        data["inventory_turnover_annualised"],
                        suffix="×",
                        decimals=1,
                        sub="Annualised; higher means stock sells faster",
                        tooltip="Cost of goods sold per year ÷ average inventory value at cost",
                    )
                with ui.grid().classes("w-full gap-4 grid-cols-1 lg:grid-cols-2"):
                    for key, name, unit, bar, title in [
                        ("revenue", "Revenue", "₹", True, "Monthly revenue (₹)"),
                        ("gross_margin_pct", "Gross margin %", "%", False, "Gross margin (%)"),
                        ("on_time_pct", "On-time delivery %", "%", False, "On-time delivery (%)"),
                        (
                            "inventory_turnover_annualised",
                            "Inventory turnover",
                            "×",
                            False,
                            "Inventory turnover (annualised, ×)",
                        ),
                    ]:
                        with ui.card().classes("card w-full gap-2"):
                            ui.label(title).classes("t14 w600")
                            theme.themed_chart(
                                lambda k=key, n=name, u=unit, b=bar: _line(months, k, n, u, b), height="260px"
                            )

        apply_btn.on_click(load)
        ui.timer(0.05, load, once=True)
