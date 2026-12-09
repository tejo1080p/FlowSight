"""Generate the synthetic dataset and load it into Postgres with COPY (fast, one transaction per table).

Usage: python -m scripts.seed
"""

import io
import time

import psycopg

from app.core.config import get_settings
from app.ml.synthetic_data import generate

ORDER = ["suppliers", "products", "warehouses", "orders", "shipments", "inventory", "finance"]


def main() -> None:
    url = get_settings().database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    ds = generate()
    with psycopg.connect(url, autocommit=False) as conn:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE " + ", ".join(reversed(ORDER)) + " CASCADE")
            for table in ORDER:
                df = getattr(ds, table)
                t0 = time.perf_counter()
                buf = io.StringIO()
                df.to_csv(buf, index=False, header=False, na_rep="\\N")
                buf.seek(0)
                cols = ", ".join(df.columns)
                with cur.copy(f"COPY {table} ({cols}) FROM STDIN WITH (FORMAT csv, NULL '\\N')") as cp:
                    while chunk := buf.read(1 << 20):
                        cp.write(chunk)
                print(f"{table}: {len(df):,} rows in {time.perf_counter() - t0:.1f}s")
            cur.execute("ANALYZE")
        conn.commit()


if __name__ == "__main__":
    main()
