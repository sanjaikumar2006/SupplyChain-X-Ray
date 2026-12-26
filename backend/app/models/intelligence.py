from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class RiskConfiguration(Base):
    __tablename__ = "risk_configurations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, default="default")
    delivery_reliability_weight: Mapped[float] = mapped_column(Float, default=0.25)
    historical_disruption_weight: Mapped[float] = mapped_column(Float, default=0.20)
    dependency_concentration_weight: Mapped[float] = mapped_column(Float, default=0.20)
    geographic_concentration_weight: Mapped[float] = mapped_column(Float, default=0.10)
    material_criticality_weight: Mapped[float] = mapped_column(Float, default=0.15)
    supplier_performance_weight: Mapped[float] = mapped_column(Float, default=0.10)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )


class SupplierRiskScore(Base):
    __tablename__ = "supplier_risk_scores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id", ondelete="CASCADE"), nullable=False, index=True)
    overall_score: Mapped[float] = mapped_column(Float, index=True, nullable=False)  # 0-100
    risk_category: Mapped[str] = mapped_column(String(32), index=True, nullable=False)  # Low Risk | Medium Risk | High Risk | Critical Risk
    delivery_reliability_score: Mapped[float] = mapped_column(Float, default=0.0)
    historical_disruption_score: Mapped[float] = mapped_column(Float, default=0.0)
    dependency_concentration_score: Mapped[float] = mapped_column(Float, default=0.0)
    geographic_concentration_score: Mapped[float] = mapped_column(Float, default=0.0)
    material_criticality_score: Mapped[float] = mapped_column(Float, default=0.0)
    supplier_performance_score: Mapped[float] = mapped_column(Float, default=0.0)
    explanation: Mapped[str] = mapped_column(Text, default="")
    mitigation_actions: Mapped[list] = mapped_column(JSON, default=list)
    scoring_method: Mapped[str] = mapped_column(String(32), default="rule_based_weighted")
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)

    supplier = relationship("Supplier", back_populates="risk_scores")


class MLPrediction(Base):
    __tablename__ = "ml_predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id", ondelete="CASCADE"), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)  # RandomForest | XGBoost | Baseline
    disruption_probability: Mapped[float] = mapped_column(Float, nullable=False)  # 0.0 - 1.0
    predicted_risk_category: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    contributing_features: Mapped[list] = mapped_column(JSON, default=list)
    is_baseline_fallback: Mapped[bool] = mapped_column(Boolean, default=False)
    predicted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)

    supplier = relationship("Supplier", back_populates="ml_predictions")


class AlternativeRecommendation(Base):
    __tablename__ = "alternative_recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    target_supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id", ondelete="CASCADE"), nullable=False, index=True)
    recommended_supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id", ondelete="CASCADE"), nullable=False, index=True)
    recommendation_score: Mapped[float] = mapped_column(Float, nullable=False)  # 0-100
    material_compatibility: Mapped[float] = mapped_column(Float, default=0.0)
    delivery_reliability: Mapped[float] = mapped_column(Float, default=0.0)
    geographic_proximity_score: Mapped[float] = mapped_column(Float, default=0.0)
    risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    explanation: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    supplier_id: Mapped[Optional[int]] = mapped_column(ForeignKey("suppliers.id", ondelete="CASCADE"), nullable=True, index=True)
    alert_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    severity: Mapped[str] = mapped_column(String(32), index=True, nullable=False)  # Info | Warning | High | Critical
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)

    supplier = relationship("Supplier", back_populates="alerts")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    resource_type: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)

    user = relationship("User", back_populates="audit_logs")
