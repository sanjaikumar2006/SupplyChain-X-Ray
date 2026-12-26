from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class SupplierRelationship(Base):
    __tablename__ = "supplier_relationships"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    source_supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id", ondelete="CASCADE"), nullable=False, index=True)
    target_supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id", ondelete="CASCADE"), nullable=False, index=True)
    relationship_type: Mapped[str] = mapped_column(String(64), default="supplies_to")  # supplies_to | sub_component | raw_material
    material_category: Mapped[str] = mapped_column(String(120), default="General")
    dependency_strength: Mapped[float] = mapped_column(Float, default=0.5)  # 0.0 - 1.0
    is_single_source: Mapped[bool] = mapped_column(Boolean, default=False)
    lead_time_days: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    data_source: Mapped[str] = mapped_column(String(32), default="manual", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        UniqueConstraint("source_supplier_id", "target_supplier_id", name="uq_supplier_relationship"),
    )
