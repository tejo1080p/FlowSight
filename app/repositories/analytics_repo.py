"""Fixed, parameterised analytics queries (KPIs, risk). No LLM involved."""

from datetime import date
from typing import Any

from sqlalchemy import text

from app.core.db import get_engine


def _rows(sql: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    with get_engine().connect() as conn:
        return [dict(r._mapping) for r in conn.execute(text(sql), params)]


def data_bounds() -> tuple[date, date]:
    r = _rows("SELECT MIN(order_date) AS lo, MAX(order_date) AS hi FROM orders", {})[0]
    return r["lo"], r["hi"]


def monthly_finance(start: date, end: date, region: str | None) -> list[dict]:
    return _rows(
        """
        SELECT DATE_TRUNC('month', f.order_date)::date AS month,
               SUM(f.revenue)::float AS revenue, SUM(f.gross_margin)::float AS gross_margin,
               SUM(f.cogs)::float AS cogs, COUNT(*) AS orders
        FROM finance f JOIN orders o ON o.order_id = f.order_id
        WHERE f.order_date BETWEEN :start AND :end
          AND (CAST(:region AS text) IS NULL OR o.customer_region = :region)
        GROUP BY 1 ORDER BY 1
        """,
        {"start": start, "end": end, "region": region},
    )


def monthly_delivery(start: date, end: date, region: str | None) -> list[dict]:
    return _rows(
        """
        SELECT DATE_TRUNC('month', ship_date)::date AS month,
               COUNT(*) FILTER (WHERE is_late IS NOT NULL) AS delivered,
               COUNT(*) FILTER (WHERE is_late) AS late
        FROM shipments
        WHERE ship_date BETWEEN :start AND :end
          AND (CAST(:region AS text) IS NULL OR region = :region)
        GROUP BY 1 ORDER BY 1
        """,
        {"start": start, "end": end, "region": region},
    )


def monthly_inventory_value(start: date, end: date, region: str | None) -> list[dict]:
    return _rows(
        """
        SELECT DATE_TRUNC('month', i.snapshot_date)::date AS month,
               SUM(i.stock_on_hand * p.unit_cost)::float AS inventory_value
        FROM inventory i
        JOIN products p ON p.product_id = i.product_id
        JOIN warehouses w ON w.warehouse_id = i.warehouse_id
        WHERE i.snapshot_date BETWEEN :start AND (CAST(:end AS date) + INTERVAL '31 days')
          AND (CAST(:region AS text) IS NULL OR w.region = :region)
        GROUP BY 1 ORDER BY 1
        """,
        {"start": start, "end": end, "region": region},
    )


def supplier_month_late(start: date, end: date) -> list[dict]:
    return _rows(
        """
        SELECT s.supplier_id, sup.name, DATE_TRUNC('month', s.ship_date)::date AS month,
               COUNT(*) FILTER (WHERE s.is_late IS NOT NULL) AS delivered,
               COUNT(*) FILTER (WHERE s.is_late) AS late
        FROM shipments s JOIN suppliers sup ON sup.supplier_id = s.supplier_id
        WHERE s.ship_date BETWEEN :start AND :end
        GROUP BY 1, 2, 3 ORDER BY 1, 3
        """,
        {"start": start, "end": end},
    )


def supplier_risk_inputs(start: date, end: date) -> list[dict]:
    return _rows(
        """
        WITH ship AS (
            SELECT supplier_id, COUNT(*) FILTER (WHERE is_late IS NOT NULL) AS delivered,
                   COUNT(*) FILTER (WHERE is_late) AS late,
                   AVG(delay_days) FILTER (WHERE is_late) AS avg_delay
            FROM shipments WHERE ship_date BETWEEN :start AND :end GROUP BY supplier_id),
        ord AS (
            SELECT p.supplier_id, COUNT(*) AS orders, COUNT(*) FILTER (WHERE o.is_returned) AS returned,
                   COUNT(*) FILTER (WHERE f.gross_margin < 0) AS negative_margin,
                   SUM(f.revenue) AS revenue
            FROM orders o JOIN products p ON p.product_id = o.product_id
            JOIN finance f ON f.order_id = o.order_id
            WHERE o.order_date BETWEEN :start AND :end GROUP BY p.supplier_id),
        inv AS (
            SELECT p.supplier_id, COUNT(*) AS lines,
                   COUNT(*) FILTER (WHERE i.stock_on_hand <= i.reorder_level) AS below_reorder,
                   COUNT(*) FILTER (WHERE i.stock_on_hand = 0) AS stockouts
            FROM inventory i JOIN products p ON p.product_id = i.product_id
            WHERE i.snapshot_date = (SELECT MAX(snapshot_date) FROM inventory WHERE snapshot_date <= :end)
            GROUP BY p.supplier_id)
        SELECT sup.supplier_id, sup.name, sup.category,
               COALESCE(ship.delivered, 0) AS delivered, COALESCE(ship.late, 0) AS late,
               COALESCE(ship.avg_delay, 0)::float AS avg_delay,
               COALESCE(ord.orders, 0) AS orders, COALESCE(ord.returned, 0) AS returned,
               COALESCE(ord.negative_margin, 0) AS negative_margin, COALESCE(ord.revenue, 0)::float AS revenue,
               COALESCE(inv.lines, 0) AS inv_lines, COALESCE(inv.below_reorder, 0) AS below_reorder,
               COALESCE(inv.stockouts, 0) AS stockouts
        FROM suppliers sup
        LEFT JOIN ship ON ship.supplier_id = sup.supplier_id
        LEFT JOIN ord ON ord.supplier_id = sup.supplier_id
        LEFT JOIN inv ON inv.supplier_id = sup.supplier_id
        """,
        {"start": start, "end": end},
    )


def items_below_reorder(limit: int = 200, offset: int = 0) -> list[dict]:
    return _rows(
        """
        SELECT p.sku, p.name AS product, p.category, w.code AS warehouse, w.region,
               sup.name AS supplier, i.stock_on_hand, i.reorder_level,
               CASE WHEN i.stock_on_hand = 0 THEN 'Stockout' ELSE 'Below reorder' END AS status
        FROM inventory i
        JOIN products p ON p.product_id = i.product_id
        JOIN warehouses w ON w.warehouse_id = i.warehouse_id
        JOIN suppliers sup ON sup.supplier_id = p.supplier_id
        WHERE i.snapshot_date = (SELECT MAX(snapshot_date) FROM inventory)
          AND i.stock_on_hand <= i.reorder_level
        ORDER BY i.stock_on_hand ASC, (i.reorder_level - i.stock_on_hand) DESC
        LIMIT :limit OFFSET :offset
        """,
        {"limit": limit, "offset": offset},
    )


def region_month_late(start: date, end: date) -> list[dict]:
    return _rows(
        """
        SELECT region, DATE_TRUNC('month', ship_date)::date AS month,
               ROUND(100.0 * AVG(is_late::int), 2)::float AS late_pct
        FROM shipments WHERE is_late IS NOT NULL AND ship_date BETWEEN :start AND :end
        GROUP BY 1, 2 ORDER BY 1, 2
        """,
        {"start": start, "end": end},
    )
