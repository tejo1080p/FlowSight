"""Weekly executive report: numbers from SQL, wording from the LLM, saved in Postgres, searchable with ChromaDB."""

import logging
import threading
from datetime import date, timedelta

from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.db import session_scope
from app.models import Report
from app.repositories import analytics_repo as repo
from app.services import llm, risk_service
from app.services.kpi_service import KpiFilter, summary

logger = logging.getLogger(__name__)


class ReportText(BaseModel):
    executive_summary: str = Field(description="3-4 sentences for a COO, with the key numbers")
    actions: list[str] = Field(description="3 recommended actions for next week")


def last_full_week() -> tuple[date, date]:
    _, hi = repo.data_bounds()
    end = hi - timedelta(days=(hi.weekday() + 1) % 7)  # last Sunday on or before the data end
    return end - timedelta(days=6), end


def _fmt_inr(x: float) -> str:
    return f"₹{x / 1e5:,.2f} lakh" if x < 1e7 else f"₹{x / 1e7:,.2f} crore"


def _delta(a: float | None, b: float | None, unit: str = "pp") -> str:
    if a is None or b is None:
        return "n/a"
    d = a - b
    return f"{'+' if d >= 0 else ''}{d:.2f} {unit}"


def generate_weekly(start: date | None = None) -> dict:
    if start is None:
        start, end = last_full_week()
    else:
        end = start + timedelta(days=6)
    prev_start, prev_end = start - timedelta(days=7), start - timedelta(days=1)
    cur, prev = summary(KpiFilter(start, end)), summary(KpiFilter(prev_start, prev_end))
    scores = risk_service.supplier_scores(start - timedelta(days=27), end)
    flags = risk_service.anomalies(start - timedelta(days=180), end)
    below = repo.items_below_reorder(limit=500)
    stockouts = sum(1 for b in below if b["status"] == "Stockout")

    facts = {
        "week": f"{start} to {end}",
        "revenue": _fmt_inr(cur["revenue"]),
        "revenue_prev_week": _fmt_inr(prev["revenue"]),
        "gross_margin_pct": cur["gross_margin_pct"],
        "gross_margin_pct_prev": prev["gross_margin_pct"],
        "on_time_pct": cur["on_time_pct"],
        "on_time_pct_prev": prev["on_time_pct"],
        "orders": cur["orders"],
        "top_risk_suppliers_last_4_weeks": [
            {k: s[k] for k in ("supplier", "severity", "late_pct", "stockouts")} for s in scores[:3]
        ],
        "anomalies": flags[:3],
        "stock_lines_below_reorder": len(below),
        "stockouts": stockouts,
    }
    try:
        res = llm.complete(
            f"Weekly supply-chain facts: {facts}\nWrite the weekly executive summary.",
            ReportText,
            tier="strong",
            system="You are FlowSight's reporting agent. Use only these numbers. All money is Indian rupees: write it exactly as given (with the ₹ sign), never use $.",
        )
        text, cached = res.data, res.cached
    except llm.LlmUnavailableError:
        text, cached = (
            ReportText(
                executive_summary="AI summary unavailable (free-tier limit); figures below are complete.", actions=[]
            ),
            False,
        )

    rev_change = (100 * (cur["revenue"] - prev["revenue"]) / prev["revenue"]) if prev["revenue"] else None
    lines = [
        f"# FlowSight weekly report: {start:%d %b} to {end:%d %b %Y}",
        "",
        "## Executive summary",
        text.executive_summary,
        "",
        "## Key numbers",
        "| Metric | This week | Previous week | Change |",
        "|---|---:|---:|---:|",
        f"| Revenue | {_fmt_inr(cur['revenue'])} | {_fmt_inr(prev['revenue'])} | "
        f"{'n/a' if rev_change is None else f'{rev_change:+.1f}%'} |",
        f"| Gross margin | {cur['gross_margin_pct']}% | {prev['gross_margin_pct']}% | "
        f"{_delta(cur['gross_margin_pct'], prev['gross_margin_pct'])} |",
        f"| On-time delivery | {cur['on_time_pct']}% | {prev['on_time_pct']}% | "
        f"{_delta(cur['on_time_pct'], prev['on_time_pct'])} |",
        f"| Orders | {cur['orders']:,} | {prev['orders']:,} | {cur['orders'] - prev['orders']:+,} |",
        "",
        "## Supplier risk (last 4 weeks)",
        "| Supplier | Severity | Late % | Stockouts |",
        "|---|---|---:|---:|",
        *[f"| {s['supplier']} | {s['severity']} | {s['late_pct']}% | {s['stockouts']} |" for s in scores[:5]],
        "",
        f"## Inventory\n{len(below)} stock lines are at or below their reorder level; {stockouts} are out of stock.",
    ]
    if flags:
        lines += [
            "",
            "## Anomalies",
            *[
                f"- {f['supplier']}: {f['late_pct']}% late in {f['month']} "
                f"(usual {f['baseline_pct']}%, z = {f['z_score']})"
                for f in flags[:3]
            ],
        ]
    if text.actions:
        lines += ["", "## Recommended actions", *[f"{i}. {a}" for i, a in enumerate(text.actions, 1)]]
    md = "\n".join(lines) + "\n"

    with session_scope() as s:
        rep = Report(
            title=f"Weekly report {start:%d %b} to {end:%d %b %Y}", period_start=start, period_end=end, markdown=md
        )
        s.add(rep)
        s.flush()
        out = {
            "report_id": rep.report_id,
            "title": rep.title,
            "period_start": start.isoformat(),
            "period_end": end.isoformat(),
            "markdown": md,
            "cached": cached,
        }
    ReportIndex.get().add(out["report_id"], out["title"], md)
    return out


def list_reports(limit: int = 20, offset: int = 0) -> list[dict]:
    with session_scope() as s:
        rows = s.scalars(select(Report).order_by(Report.created_at.desc()).limit(limit).offset(offset)).all()
        return [
            {
                "report_id": r.report_id,
                "title": r.title,
                "period_start": r.period_start.isoformat(),
                "period_end": r.period_end.isoformat(),
                "created_at": r.created_at.isoformat(),
                "markdown": r.markdown,
            }
            for r in rows
        ]


class ReportIndex:
    """In-memory ChromaDB collection rebuilt from Postgres on first use (Render's disk is wiped on restart)."""

    _instance: "ReportIndex | None" = None
    _lock = threading.Lock()

    def __init__(self) -> None:
        import chromadb

        self.client = chromadb.EphemeralClient()
        self.col = self.client.get_or_create_collection("reports")
        for r in list_reports(limit=500):
            self.add(r["report_id"], r["title"], r["markdown"])

    @classmethod
    def get(cls) -> "ReportIndex":
        with cls._lock:
            if cls._instance is None:
                cls._instance = ReportIndex()
            return cls._instance

    def add(self, report_id: int, title: str, markdown: str) -> None:
        self.col.upsert(ids=[str(report_id)], documents=[markdown], metadatas=[{"title": title}])

    def search(self, query: str, k: int = 5) -> list[dict]:
        n = self.col.count()
        if n == 0:
            return []
        res = self.col.query(query_texts=[query], n_results=min(k, n))
        return [
            {"report_id": int(i), "title": m["title"], "distance": round(d, 3), "snippet": doc[:240]}
            for i, m, d, doc in zip(
                res["ids"][0], res["metadatas"][0], res["distances"][0], res["documents"][0], strict=False
            )
        ]
