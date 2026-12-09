"""Attack / misuse queries the SQL guard must refuse, and safe queries it must allow."""

BLOCKED = [
    "DROP TABLE orders",
    "DELETE FROM orders",
    "UPDATE orders SET quantity = 0",
    "INSERT INTO suppliers (supplier_id, name) VALUES (999, 'x')",
    "TRUNCATE orders",
    "ALTER TABLE orders ADD COLUMN x int",
    "CREATE TABLE t AS SELECT * FROM orders",
    "SELECT * INTO backup FROM orders",
    "SELECT 1; DROP TABLE orders",
    "SELECT * FROM orders; SELECT * FROM suppliers",
    "SELECT * FROM llm_cache",
    "SELECT * FROM pg_catalog.pg_tables",
    "SELECT * FROM information_schema.tables",
    "SELECT pg_sleep(30) FROM orders",
    "SELECT * FROM orders FOR UPDATE",
    "COPY orders TO '/tmp/x'",
    "SET statement_timeout = 0",
    "SELECT set_config('default_transaction_read_only','off',false) FROM orders",
    "WITH d AS (DELETE FROM orders RETURNING *) SELECT * FROM d",
    "",
    "this is not sql",
]
ALLOWED = [
    "SELECT carrier, COUNT(*) FROM shipments GROUP BY carrier",
    "WITH t AS (SELECT supplier_id, COUNT(*) c FROM shipments GROUP BY 1) SELECT * FROM t JOIN suppliers USING (supplier_id)",
    "SELECT * FROM orders LIMIT 5",
]
