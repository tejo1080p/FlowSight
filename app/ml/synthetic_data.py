"""Reproducible synthetic supply-chain dataset (Indian e-commerce distributor, INR).

12 months (2025-12-01 .. 2026-11-30), 32 suppliers, 400 products, 5 warehouses, ~36k orders.
Patterns planted on purpose so the risk agent has real things to find:
- 3 chronically bad suppliers (late rate ~25-38%) and 1 supplier that deteriorates from Sep 2026.
- Carrier DTDC slightly worse than the others.
- Monsoon (Jul-Aug) delays in West and East; festive peak (Oct-Nov) in volume and delays.
- A few products from slow suppliers run out of stock; one supplier with high returns.
Everything is driven by numpy's Generator with seed 42.
"""

from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import pandas as pd

SEED = 42
START = date(2025, 12, 1)
END = date(2026, 11, 30)

CATEGORIES: dict[str, dict] = {
    "Electronics": {
        "items": [
            "Bluetooth Earbuds",
            "Power Bank",
            "USB-C Cable",
            "Smart Watch",
            "Wireless Mouse",
            "LED Desk Lamp",
            "Phone Charger",
            "Portable Speaker",
        ],
        "price": (299, 4999),
    },
    "Home & Kitchen": {
        "items": [
            "Steel Water Bottle",
            "Non-stick Pan",
            "Pressure Cooker",
            "Glass Food Container",
            "Kitchen Knife Set",
            "Mixer Grinder Jar",
            "Tea Kettle",
            "Cutting Board",
        ],
        "price": (149, 2999),
    },
    "Personal Care": {
        "items": [
            "Herbal Shampoo",
            "Face Wash",
            "Body Lotion",
            "Hair Oil",
            "Sunscreen SPF50",
            "Beard Trimmer",
            "Toothpaste Pack",
            "Hand Wash",
        ],
        "price": (79, 1499),
    },
    "Apparel": {
        "items": [
            "Cotton T-Shirt",
            "Denim Jeans",
            "Kurta",
            "Running Shorts",
            "Hoodie",
            "Formal Shirt",
            "Track Pants",
            "Socks Pack",
        ],
        "price": (199, 1999),
    },
    "Grocery Staples": {
        "items": [
            "Basmati Rice",
            "Toor Dal",
            "Sunflower Oil",
            "Atta",
            "Green Tea",
            "Mixed Dry Fruits",
            "Jaggery Powder",
            "Masala Pack",
        ],
        "price": (59, 899),
    },
    "Sports": {
        "items": [
            "Yoga Mat",
            "Cricket Bat",
            "Football",
            "Skipping Rope",
            "Dumbbell Pair",
            "Badminton Racket",
            "Cycling Gloves",
            "Gym Bag",
        ],
        "price": (149, 3499),
    },
    "Office Supplies": {
        "items": [
            "A4 Paper Ream",
            "Gel Pen Pack",
            "Spiral Notebook",
            "Desk Organiser",
            "Stapler",
            "Whiteboard Marker",
            "Sticky Notes",
            "File Folder",
        ],
        "price": (49, 999),
    },
    "Toys": {
        "items": [
            "Building Blocks",
            "Puzzle 500pc",
            "RC Car",
            "Soft Toy",
            "Board Game",
            "Art Kit",
            "Doll House",
            "Science Kit",
        ],
        "price": (199, 2499),
    },
}
VARIANTS = ["Classic", "Pro", "Lite", "Plus", "Max", "Mini", "Eco", "Prime", "Neo", "Ultra"]

WAREHOUSES = [
    (1, "WH-DEL", "Delhi", "North"),
    (2, "WH-MUM", "Mumbai", "West"),
    (3, "WH-CHN", "Chennai", "South"),
    (4, "WH-KOL", "Kolkata", "East"),
    (5, "WH-BLR", "Bengaluru", "South"),
]
REGION_WH = {"North": [1], "West": [2], "South": [3, 5], "East": [4]}
REGION_WEIGHTS = {"North": 0.32, "West": 0.28, "South": 0.27, "East": 0.13}

CARRIERS = {"BlueDart": 0.0, "Delhivery": 0.01, "Ecom Express": 0.015, "Xpressbees": 0.02, "DTDC": 0.06}
CARRIER_WEIGHTS = [0.22, 0.30, 0.16, 0.17, 0.15]

SUPPLIER_PREFIX = [
    "Shakti",
    "Apex",
    "Vardhman",
    "Sundaram",
    "Kaveri",
    "Nilgiri",
    "Pioneer",
    "Trident",
    "Ganga",
    "Orbit",
    "Lotus",
    "Everest",
    "Sahyadri",
    "Meridian",
    "Indus",
    "Saffron",
    "Zenith",
    "Coromandel",
    "Narmada",
    "Vertex",
    "Konark",
    "Aravalli",
    "Brahmaputra",
    "Deccan",
    "Malabar",
    "Sterling",
    "Chola",
    "Tapti",
    "Unity",
    "Horizon",
    "Pragati",
    "Vindhya",
]
SUPPLIER_SUFFIX = [
    "Traders",
    "Industries",
    "Enterprises",
    "Exports",
    "Manufacturing",
    "Supplies",
    "Distributors",
    "Pvt Ltd",
]
SUPPLIER_CITIES = [
    "Ludhiana",
    "Surat",
    "Coimbatore",
    "Rajkot",
    "Pune",
    "Noida",
    "Tiruppur",
    "Jaipur",
    "Indore",
    "Hyderabad",
    "Ahmedabad",
    "Kanpur",
    "Vadodara",
    "Nashik",
    "Moradabad",
    "Panipat",
]

# supplier_id -> (base late probability, mean delay days when late)
BAD_SUPPLIERS = {7: (0.36, 5.5), 19: (0.30, 4.5), 26: (0.24, 4.0)}
DETERIORATING_SUPPLIER = 12  # late rate climbs from Sep 2026
HIGH_RETURN_SUPPLIER = 23


@dataclass
class Dataset:
    suppliers: pd.DataFrame
    products: pd.DataFrame
    warehouses: pd.DataFrame
    orders: pd.DataFrame
    shipments: pd.DataFrame
    inventory: pd.DataFrame
    finance: pd.DataFrame


def _season_volume(d: date) -> float:
    m = d.month
    factor = {10: 1.45, 11: 1.6, 12: 1.1, 1: 1.0, 3: 1.2, 6: 0.9, 7: 0.85, 8: 0.9}.get(m, 1.0)
    return factor * (0.8 if d.weekday() == 6 else 1.0)


def _month_ends() -> list[date]:
    out, d = [], START
    while d <= END:
        nxt = date(d.year + (d.month // 12), d.month % 12 + 1, 1)
        out.append(nxt - timedelta(days=1))
        d = nxt
    return out


def generate() -> Dataset:
    rng = np.random.default_rng(SEED)
    cats = list(CATEGORIES)

    # --- suppliers: 4 per category
    sup_rows = []
    for i in range(32):
        sid = i + 1
        sup_rows.append(
            {
                "supplier_id": sid,
                "name": f"{SUPPLIER_PREFIX[i]} {SUPPLIER_SUFFIX[i % len(SUPPLIER_SUFFIX)]}",
                "city": SUPPLIER_CITIES[i % len(SUPPLIER_CITIES)],
                "country": "India",
                "category": cats[i % len(cats)],
                "onboarded_on": date(2021 + int(rng.integers(0, 4)), int(rng.integers(1, 13)), 1),
            }
        )
    suppliers = pd.DataFrame(sup_rows)
    sup_by_cat = suppliers.groupby("category")["supplier_id"].apply(list).to_dict()

    # --- products: 50 per category
    prod_rows, pid = [], 0
    for cat, spec in CATEGORIES.items():
        lo, hi = spec["price"]
        for k in range(50):
            pid += 1
            item = spec["items"][k % len(spec["items"])]
            variant = VARIANTS[(k // len(spec["items"])) % len(VARIANTS)]
            price = float(np.round(np.exp(rng.uniform(np.log(lo), np.log(hi))), 0))
            margin = rng.uniform(0.18, 0.45)
            prod_rows.append(
                {
                    "product_id": pid,
                    "sku": f"{cat[:3].upper()}-{pid:04d}",
                    "name": f"{item} {variant}",
                    "category": cat,
                    "supplier_id": int(rng.choice(sup_by_cat[cat])),
                    "unit_cost": round(price * (1 - margin), 2),
                    "unit_price": price,
                }
            )
    products = pd.DataFrame(prod_rows)
    popularity = rng.zipf(1.6, len(products)).clip(1, 60).astype(float)
    popularity /= popularity.sum()

    warehouses = pd.DataFrame(WAREHOUSES, columns=["warehouse_id", "code", "city", "region"])

    # --- orders + shipments + finance
    days = pd.date_range(START, END, freq="D").date
    regions = list(REGION_WEIGHTS)
    reg_p = np.array(list(REGION_WEIGHTS.values()))
    carriers = list(CARRIERS)
    p_idx = products.set_index("product_id")
    orders, ships, fin = [], [], []
    oid = 0
    for d in days:
        n = int(rng.poisson(95 * _season_volume(d)))
        prod_ids = rng.choice(products["product_id"].to_numpy(), size=n, p=popularity)
        for prod_id in prod_ids:
            oid += 1
            prod = p_idx.loc[prod_id]
            region = regions[int(rng.choice(4, p=reg_p))]
            wh = int(rng.choice(REGION_WH[region]))
            qty = int(rng.choice([1, 1, 1, 2, 2, 3, 4, 5, 10]))
            disc = float(rng.choice([0, 0, 0, 5, 10, 15, 20])) + (5.0 if d.month in (10, 11) else 0.0)
            sid = int(prod["supplier_id"])
            cancelled = rng.random() < 0.025
            in_transit = (END - d).days < 4 and not cancelled
            ret_p = 0.04 + (0.05 if prod["category"] == "Apparel" else 0) + (0.09 if sid == HIGH_RETURN_SUPPLIER else 0)
            returned = (not cancelled) and (not in_transit) and rng.random() < ret_p
            status = "cancelled" if cancelled else ("in_transit" if in_transit else "delivered")
            orders.append((oid, d, region, int(prod_id), wh, qty, float(prod["unit_price"]), disc, status, returned))
            if cancelled:
                continue
            # lateness model
            late_p, mean_delay = BAD_SUPPLIERS.get(sid, (0.06 + 0.04 * rng.random(), 2.0))
            if sid == DETERIORATING_SUPPLIER and d >= date(2026, 9, 1):
                late_p += 0.08 * (d.month - 8)
                mean_delay = 3.5
            carrier = carriers[int(rng.choice(5, p=CARRIER_WEIGHTS))]
            late_p += CARRIERS[carrier]
            if d.month in (7, 8) and region in ("West", "East"):
                late_p += 0.09
            if d.month in (10, 11):
                late_p += 0.05
            ship_date = d + timedelta(days=int(rng.integers(0, 2)))
            transit = 2 if region == REGION_WH.get(region) else int(rng.integers(2, 5))
            planned = ship_date + timedelta(days=transit)
            if in_transit:
                actual, delay, late = None, None, None
            else:
                late = bool(rng.random() < min(late_p, 0.9))
                delay = int(max(1, rng.poisson(mean_delay))) if late else -int(rng.random() < 0.15)
                actual = planned + timedelta(days=delay)
            ships.append(
                (
                    oid,
                    oid,
                    sid,
                    wh,
                    carrier,
                    region,
                    ship_date,
                    planned,
                    actual,
                    delay,
                    late,
                    "in_transit" if in_transit else "delivered",
                )
            )
            gross = qty * float(prod["unit_price"])
            revenue = round(gross * (1 - disc / 100), 2)
            cogs = round(qty * float(prod["unit_cost"]), 2)
            ship_cost = round(float(rng.uniform(35, 90)) + 12 * qty**0.5 + (25 if carrier == "BlueDart" else 0), 2)
            gm = round(revenue - cogs - ship_cost, 2)
            fin.append((oid, d, revenue, cogs, ship_cost, gm, round(100 * gm / revenue, 2) if revenue else 0.0))

    orders_df = pd.DataFrame(
        orders,
        columns=[
            "order_id",
            "order_date",
            "customer_region",
            "product_id",
            "warehouse_id",
            "quantity",
            "unit_price",
            "discount_pct",
            "status",
            "is_returned",
        ],
    )
    ships_df = pd.DataFrame(
        ships,
        columns=[
            "shipment_id",
            "order_id",
            "supplier_id",
            "warehouse_id",
            "carrier",
            "region",
            "ship_date",
            "planned_delivery",
            "actual_delivery",
            "delay_days",
            "is_late",
            "status",
        ],
    )
    ships_df["delay_days"] = ships_df["delay_days"].astype("Int64")
    fin_df = pd.DataFrame(
        fin, columns=["order_id", "order_date", "revenue", "cogs", "shipping_cost", "gross_margin", "margin_pct"]
    )

    inventory = _simulate_inventory(rng, products, orders_df)
    return Dataset(suppliers, products, warehouses, orders_df, ships_df, inventory, fin_df)


def _simulate_inventory(rng: np.random.Generator, products: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    """Month-end stock per product x warehouse. Slow suppliers restock late, so some items run out."""
    o = orders[orders["status"] != "cancelled"].copy()
    o["month_end"] = pd.to_datetime(o["order_date"]) + pd.offsets.MonthEnd(0)
    demand = o.groupby(["month_end", "product_id", "warehouse_id"])["quantity"].sum()
    avg_monthly = demand.groupby(["product_id", "warehouse_id"]).mean()
    slow = set(BAD_SUPPLIERS) | {DETERIORATING_SUPPLIER}
    sup = products.set_index("product_id")["supplier_id"]
    rows = []
    for (pid, wh), avg in avg_monthly.items():
        reorder = max(5, int(round(avg * 0.6)))
        stock = int(avg * rng.uniform(1.2, 2.2)) + reorder
        is_slow = int(sup.loc[pid]) in slow
        for me in _month_ends():
            ts = pd.Timestamp(me)
            stock -= int(demand.get((ts, pid, wh), 0))
            stock = max(stock, 0)
            if stock <= reorder:
                fill_chance = 0.45 if is_slow else 0.9
                if rng.random() < fill_chance:
                    stock += int(avg * rng.uniform(1.5, 2.5)) + reorder
            rows.append((me, int(pid), int(wh), int(stock), reorder))
    return pd.DataFrame(rows, columns=["snapshot_date", "product_id", "warehouse_id", "stock_on_hand", "reorder_level"])


if __name__ == "__main__":
    ds = generate()
    for name in ("suppliers", "products", "warehouses", "orders", "shipments", "inventory", "finance"):
        print(name, getattr(ds, name).shape)
    s = ds.shipments.dropna(subset=["is_late"])
    print("late rate overall", round(s["is_late"].mean(), 3))
    print(s.groupby("supplier_id")["is_late"].mean().sort_values(ascending=False).head(5).round(3).to_dict())
    last = ds.inventory[ds.inventory["snapshot_date"] == END]
    print(
        "stockouts at end",
        int((last["stock_on_hand"] == 0).sum()),
        "below reorder",
        int((last["stock_on_hand"] <= last["reorder_level"]).sum()),
    )
