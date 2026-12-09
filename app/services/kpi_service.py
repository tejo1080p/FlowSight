"""KPIs computed directly in SQL (no LLM): revenue, gross margin %, on-time delivery %, inventory turnover."""

from dataclasses import dataclass
from datetime import date

from app.repositories import analytics_repo as repo

REGIONS = ["North", "South", "East", "West"]


@dataclass
class KpiFilter:
    start: date
    end: date
    region: str | None = None


def default_filter() -> KpiFilter:
    lo, hi = repo.data_bounds()
    return KpiFilter(lo, hi, None)


def _pct(a: float, b: float) -> float | None:
    return round(100.0 * a / b, 2) if b else None


def monthly_kpis(f: KpiFilter) -> list[dict]:
    fin = {r["month"]: r for r in repo.monthly_finance(f.start, f.end, f.region)}
    dlv = {r["month"]: r for r in repo.monthly_delivery(f.start, f.end, f.region)}
    inv = {r["month"]: r["inventory_value"] for r in repo.monthly_inventory_value(f.start, f.end, f.region)}
    inv_months = sorted(inv)
    out = []
    for m in sorted(set(fin) | set(dlv)):
        r, d = fin.get(m, {}), dlv.get(m, {})
        prev = [x for x in inv_months if x < m]
        values = [inv[m]] if m in inv else []
        if prev:
            values.append(inv[prev[-1]])
        avg_inv = sum(values) / len(values) if values else 0
        cogs = r.get("cogs", 0.0) or 0.0
        out.append(
            {
                "month": m.isoformat(),
                "revenue": round(r.get("revenue", 0.0) or 0.0, 2),
                "gross_margin": round(r.get("gross_margin", 0.0) or 0.0, 2),
                "gross_margin_pct": _pct(r.get("gross_margin", 0.0) or 0.0, r.get("revenue", 0.0) or 0.0),
                "orders": int(r.get("orders", 0) or 0),
                "delivered": int(d.get("delivered", 0) or 0),
                "late": int(d.get("late", 0) or 0),
                "on_time_pct": round(100 - _pct(d["late"], d["delivered"]), 2) if d.get("delivered") else None,
                "cogs": round(cogs, 2),
                "avg_inventory_value": round(avg_inv, 2),
                "inventory_turnover_annualised": round(12 * cogs / avg_inv, 2) if avg_inv else None,
            }
        )
    return out


def summary(f: KpiFilter) -> dict:
    months = monthly_kpis(f)
    rev = sum(m["revenue"] for m in months)
    gm = sum(m["gross_margin"] for m in months)
    dlv = sum(m["delivered"] for m in months)
    late = sum(m["late"] for m in months)
    cogs = sum(m["cogs"] for m in months)
    avg_inv = sum(m["avg_inventory_value"] for m in months) / len(months) if months else 0
    n = len(months) or 1
    return {
        "start": f.start.isoformat(),
        "end": f.end.isoformat(),
        "region": f.region,
        "revenue": round(rev, 2),
        "gross_margin_pct": _pct(gm, rev),
        "on_time_pct": round(100 - _pct(late, dlv), 2) if dlv else None,
        "inventory_turnover_annualised": round((12 / n) * cogs / avg_inv, 2) if avg_inv else None,
        "orders": sum(m["orders"] for m in months),
        "months": months,
    }
