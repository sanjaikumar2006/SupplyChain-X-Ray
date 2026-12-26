from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import DateTime, Float, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Supplier(Base):
    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    supplier_code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    supplier_name: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    company_name: Mapped[str] = mapped_column(String(220), nullable=False)
    tier: Mapped[str] = mapped_column(String(40), default="Tier 1", index=True)  # Manufacturer, Tier 1, Tier 2, Tier 3, Raw Material
    industry: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    supplier_category: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    material_supplied: Mapped[str] = mapped_column(String(200), nullable=False)
    country: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    state: Mapped[str] = mapped_column(String(100), default="")
    city: Mapped[str] = mapped_column(String(100), default="")
    contact_email: Mapped[str] = mapped_column(String(255), default="")
    contact_number: Mapped[str] = mapped_column(String(64), default="")
    delivery_reliability: Mapped[float] = mapped_column(Float, default=90.0)  # percentage 0-100
    avg_delivery_time: Mapped[float] = mapped_column(Float, default=7.0)  # days
    historical_delay_count: Mapped[int] = mapped_column(Integer, default=0)
    order_volume: Mapped[int] = mapped_column(Integer, default=0)
    quality_rejection_rate: Mapped[float] = mapped_column(Float, default=1.5)  # percentage 0-100
    order_fulfillment_rate: Mapped[float] = mapped_column(Float, default=95.0)  # percentage 0-100
    unit_cost_index: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # only populated if imported/provided
    available_capacity_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    supplier_status: Mapped[str] = mapped_column(String(32), default="Active", index=True)  # Active, Watchlist, Suspended, Inactive
    data_source: Mapped[str] = mapped_column(String(32), default="manual", index=True)  # synthetic | imported | manual
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    supplier_materials = relationship("SupplierMaterial", back_populates="supplier", cascade="all, delete-orphan")
    purchase_orders = relationship("PurchaseOrder", back_populates="supplier", cascade="all, delete-orphan")
    deliveries = relationship("Delivery", back_populates="supplier", cascade="all, delete-orphan")
    disruptions = relationship("Disruption", back_populates="supplier", cascade="all, delete-orphan")
    risk_scores = relationship("SupplierRiskScore", back_populates="supplier", cascade="all, delete-orphan")
    ml_predictions = relationship("MLPrediction", back_populates="supplier", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="supplier", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_suppliers_country_industry", "country", "industry"),
    )
