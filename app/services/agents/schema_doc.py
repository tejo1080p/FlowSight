"""Database description given to the SQL-writing agent."""

SCHEMA_DOC = """
PostgreSQL database of an Indian e-commerce distributor. Money is in INR (₹). Data covers 2025-12-01 to 2026-11-30.

suppliers(supplier_id int PK, name text, city text, country text, category text, onboarded_on date)
products(product_id int PK, sku text, name text, category text, supplier_id int FK->suppliers, unit_cost numeric, unit_price numeric)
  categories: Electronics, Home & Kitchen, Personal Care, Apparel, Grocery Staples, Sports, Office Supplies, Toys
warehouses(warehouse_id int PK, code text, city text, region text)   -- WH-DEL Delhi North, WH-MUM Mumbai West, WH-CHN Chennai South, WH-KOL Kolkata East, WH-BLR Bengaluru South
orders(order_id int PK, order_date date, customer_region text, product_id int FK, warehouse_id int FK, quantity int,
       unit_price numeric, discount_pct numeric, status text, is_returned bool)
  status in ('delivered','in_transit','cancelled'); regions: North, South, East, West
shipments(shipment_id int PK, order_id int FK->orders (one shipment per non-cancelled order), supplier_id int FK, warehouse_id int FK,
          carrier text, region text, ship_date date, planned_delivery date, actual_delivery date NULL while in transit,
          delay_days int NULL (actual - planned; negative = early), is_late bool NULL while in transit, status text)
  carriers: BlueDart, Delhivery, Ecom Express, Xpressbees, DTDC
inventory(snapshot_date date, product_id int, warehouse_id int, stock_on_hand int, reorder_level int)  PK(snapshot_date, product_id, warehouse_id)
  one snapshot per month-end; the latest snapshot is 2026-11-30. "Current stock" = latest snapshot. Stockout = stock_on_hand = 0.
finance(order_id int PK FK->orders, order_date date, revenue numeric, cogs numeric, shipping_cost numeric, gross_margin numeric, margin_pct numeric)
  one row per non-cancelled order. gross_margin = revenue - cogs - shipping_cost.

Business definitions:
- Revenue = SUM(finance.revenue). Gross margin % = 100 * SUM(gross_margin) / SUM(revenue).
- Late shipment: shipments.is_late = true. Late rate % = 100 * AVG(is_late::int) over delivered shipments (is_late IS NOT NULL).
- On-time delivery % = 100 - late rate %.
- Below reorder level: stock_on_hand <= reorder_level on the latest snapshot.
- Supplier of an order: shipments.supplier_id (same as products.supplier_id).
"""

SQL_RULES = """
Rules for the SQL you write:
- One PostgreSQL SELECT statement only (CTEs allowed). Never modify data.
- Only use the tables and columns listed. Qualify columns when joining.
- Use explicit date ranges (e.g. order_date >= '2026-07-01' AND order_date < '2026-10-01'). Quarters are calendar quarters.
- Round percentages and money to 2 decimals with ROUND(x::numeric, 2). Give every computed column a short snake_case alias.
- Return names (supplier name, product name) rather than only ids when the user asks "which".
- Order results sensibly (largest first for rankings, chronological for time series) and LIMIT to at most 50 rows unless asked otherwise.
- For monthly trends use DATE_TRUNC('month', <date>)::date AS month.
"""
