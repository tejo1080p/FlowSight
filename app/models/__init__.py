"""SQLAlchemy 2.0 models.

Business tables (read by the agent through the read-only role):
suppliers, products, warehouses, orders, shipments, inventory, finance.

App tables (owner role only): llm_cache, answer_cache, reports.
"""

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import JSON

JsonType = JSON().with_variant(JSONB(), "postgresql")


class Base(DeclarativeBase):
    pass


class Supplier(Base):
    __tablename__ = "suppliers"
    supplier_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    city: Mapped[str] = mapped_column(String(60))
    country: Mapped[str] = mapped_column(String(60))
    category: Mapped[str] = mapped_column(String(60), index=True)
    onboarded_on: Mapped[date] = mapped_column(Date)


class Product(Base):
    __tablename__ = "products"
    product_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sku: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(60), index=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.supplier_id"), index=True)
    unit_cost: Mapped[float] = mapped_column(Numeric(12, 2))
    unit_price: Mapped[float] = mapped_column(Numeric(12, 2))


class Warehouse(Base):
    __tablename__ = "warehouses"
    warehouse_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(10), unique=True)
    city: Mapped[str] = mapped_column(String(60))
    region: Mapped[str] = mapped_column(String(20), index=True)


class Order(Base):
    __tablename__ = "orders"
    order_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_date: Mapped[date] = mapped_column(Date, index=True)
    customer_region: Mapped[str] = mapped_column(String(20), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.product_id"), index=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.warehouse_id"), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[float] = mapped_column(Numeric(12, 2))
    discount_pct: Mapped[float] = mapped_column(Numeric(5, 2))
    status: Mapped[str] = mapped_column(String(20), index=True)  # delivered | in_transit | cancelled
    is_returned: Mapped[bool] = mapped_column(Boolean, default=False)


class Shipment(Base):
    __tablename__ = "shipments"
    shipment_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.order_id"), unique=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.supplier_id"), index=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.warehouse_id"), index=True)
    carrier: Mapped[str] = mapped_column(String(40), index=True)
    region: Mapped[str] = mapped_column(String(20), index=True)
    ship_date: Mapped[date] = mapped_column(Date, index=True)
    planned_delivery: Mapped[date] = mapped_column(Date)
    actual_delivery: Mapped[date | None] = mapped_column(Date, nullable=True)
    delay_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_late: Mapped[bool | None] = mapped_column(Boolean, nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(20))  # delivered | in_transit


class Inventory(Base):
    __tablename__ = "inventory"
    snapshot_date: Mapped[date] = mapped_column(Date, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.product_id"), primary_key=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.warehouse_id"), primary_key=True)
    stock_on_hand: Mapped[int] = mapped_column(Integer)
    reorder_level: Mapped[int] = mapped_column(Integer)
    __table_args__ = (Index("ix_inventory_product", "product_id"), Index("ix_inventory_wh", "warehouse_id"))


class Finance(Base):
    __tablename__ = "finance"
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.order_id"), primary_key=True)
    order_date: Mapped[date] = mapped_column(Date, index=True)
    revenue: Mapped[float] = mapped_column(Numeric(14, 2))
    cogs: Mapped[float] = mapped_column(Numeric(14, 2))
    shipping_cost: Mapped[float] = mapped_column(Numeric(12, 2))
    gross_margin: Mapped[float] = mapped_column(Numeric(14, 2))
    margin_pct: Mapped[float] = mapped_column(Numeric(6, 2))


class LlmCache(Base):
    __tablename__ = "llm_cache"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    provider: Mapped[str] = mapped_column(String(40))
    model: Mapped[str] = mapped_column(String(80))
    response: Mapped[dict] = mapped_column(JsonType)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AnswerCache(Base):
    """Full answers for the demo example questions so the demo never depends on LLM quota."""

    __tablename__ = "answer_cache"
    question_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    question: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict] = mapped_column(JsonType)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Report(Base):
    __tablename__ = "reports"
    report_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200))
    period_start: Mapped[date] = mapped_column(Date, index=True)
    period_end: Mapped[date] = mapped_column(Date)
    markdown: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


BUSINESS_TABLES = ["suppliers", "products", "warehouses", "orders", "shipments", "inventory", "finance"]
