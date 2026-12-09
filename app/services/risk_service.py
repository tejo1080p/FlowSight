"""Supplier risk scoring (reuses the original RiskAgent weights and severity bands) and anomaly flags.

Each component is a rate scaled to 0..1 against a level we treat as "clearly bad":
  delivery  = late rate / 30%            (weight 0.4)
  inventory = share of stock lines at or below reorder level / 30%   (weight 0.3)
  quality   = return rate / 12%          (weight 0.2)
  financial = share of loss-making orders / 25%   (weight 0.1)
score = sum(weight * min(1, component)); CRITICAL >= 0.7, HIGH >= 0.5, MEDIUM >= 0.3, else LOW.
"""

import statistics
from datetime import date

from pydantic import BaseModel, Field

from app.repositories import analytics_repo as repo
from app.services import llm

WEIGHTS = {"delivery": 0.4, "inventory": 0.3, "quality": 0.2, "financial": 0.1}
BAD_LEVEL = {"delivery": 0.30, "inventory": 0.30, "quality": 0.12, "financial": 0.25}
SEVERITY = [("CRITICAL", 0.7), ("HIGH", 0.5), ("MEDIUM", 0.3), ("LOW", 0.0)]
ANOMALY_Z = 2.0


def classify(score: float) -> str:
    return next(name for name, threshold in SEVERITY if score >= threshold)


def _rate(a: float, b: float) -> float:
    return a / b if b else 0.0


def supplier_scores(start: date, end: date) -> list[dict]:
    out = []
    for r in repo.supplier_risk_inputs(start, end):
        rates = {
            "delivery": _rate(r["late"], r["delivered"]),
            "inventory": _rate(r["below_reorder"], r["inv_lines"]),
            "quality": _rate(r["returned"], r["orders"]),
            "financial": _rate(r["negative_margin"], r["orders"]),
        }
        score = sum(WEIGHTS[k] * min(1.0, rates[k] / BAD_LEVEL[k]) for k in WEIGHTS)
        out.append(
            {
                "supplier_id": r["supplier_id"],
                "supplier": r["name"],
                "category": r["category"],
                "late_pct": round(100 * rates["delivery"], 2),
                "avg_delay_days": round(r["avg_delay"], 1),
                "below_reorder_pct": round(100 * rates["inventory"], 2),
                "stockouts": r["stockouts"],
                "return_pct": round(100 * rates["quality"], 2),
                "loss_order_pct": round(100 * rates["financial"], 2),
                "revenue": round(r["revenue"], 2),
                "score": round(score, 3),
                "severity": classify(score),
            }
        )
    return sorted(out, key=lambda x: x["score"], reverse=True)


def heatmap(start: date, end: date) -> dict:
    rows = repo.supplier_month_late(start, end)
    months = sorted({r["month"] for r in rows})
    by_sup: dict[str, dict] = {}
    for r in rows:
        by_sup.setdefault(r["name"], {})[r["month"]] = round(100 * _rate(r["late"], r["delivered"]), 1)
    order = sorted(by_sup, key=lambda s: statistics.mean(by_sup[s].values()), reverse=True)
    return {
        "months": [m.isoformat()[:7] for m in months],
        "suppliers": order,
        "values": [[by_sup[s].get(m) for m in months] for s in order],
    }


def anomalies(start: date, end: date, min_shipments: int = 30) -> list[dict]:
    """Flag a supplier-month whose late rate is > 2 standard deviations above that supplier's earlier months."""
    rows = repo.supplier_month_late(start, end)
    by_sup: dict[int, list[dict]] = {}
    for r in rows:
        by_sup.setdefault(r["supplier_id"], []).append(r)
    flags = []
    for series in by_sup.values():
        series.sort(key=lambda r: r["month"])
        for i in range(4, len(series)):
            cur = series[i]
            if cur["delivered"] < min_shipments:
                continue
            hist = [_rate(h["late"], h["delivered"]) for h in series[:i] if h["delivered"] >= min_shipments]
            if len(hist) < 3:
                continue
            mu, sd = statistics.mean(hist), statistics.pstdev(hist) or 0.01
            rate = _rate(cur["late"], cur["delivered"])
            z = (rate - mu) / sd
            if z >= ANOMALY_Z and rate - mu >= 0.05:
                flags.append(
                    {
                        "supplier": cur["name"],
                        "month": cur["month"].isoformat()[:7],
                        "late_pct": round(100 * rate, 1),
                        "baseline_pct": round(100 * mu, 1),
                        "z_score": round(z, 1),
                    }
                )
    return sorted(flags, key=lambda f: f["z_score"], reverse=True)


class RiskSummary(BaseModel):
    headline: str = Field(description="One sentence on the overall supply-chain risk")
    actions: list[str] = Field(
        description="3 to 5 concrete actions, most urgent first, with supplier names and numbers"
    )


def agent_summary(scores: list[dict], flags: list[dict], below: int) -> tuple[RiskSummary | None, bool]:
    top = [
        {k: s[k] for k in ("supplier", "severity", "late_pct", "below_reorder_pct", "return_pct", "stockouts")}
        for s in scores[:6]
    ]
    prompt = (
        f"Top supplier risks (score-ranked): {top}\nAnomalies (late rate spikes): {flags[:5]}\n"
        f"Stock lines at or below reorder level today: {below}\n"
        "Write a short risk briefing for a supply-chain manager."
    )
    try:
        res = llm.complete(
            prompt, RiskSummary, tier="strong", system="You are FlowSight's risk agent. Use only the numbers given."
        )
        return res.data, res.cached
    except llm.LlmUnavailableError:
        return None, False
