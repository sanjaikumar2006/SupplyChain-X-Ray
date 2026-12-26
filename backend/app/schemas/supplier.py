from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class SupplierBase(BaseModel):
    supplier_code: str = Field(min_length=2, max_length=64)
    supplier_name: str = Field(min_length=2, max_length=200)
    company_name: str = Field(min_length=2, max_length=220)
    tier: str = Field(default="Tier 1", max_length=40)
    industry: str = Field(min_length=2, max_length=120)
    supplier_category: str = Field(min_length=2, max_length=120)
    material_supplied: str = Field(min_length=2, max_length=200)
    country: str = Field(min_length=2, max_length=100)
    state: str = Field(default="", max_length=100)
    city: str = Field(default="", max_length=100)
    contact_email: str = Field(default="", max_length=255)
    contact_number: str = Field(default="", max_length=64)
    delivery_reliability: float = Field(default=90.0, ge=0.0, le=100.0)
    avg_delivery_time: float = Field(default=7.0, ge=0.0)
    historical_delay_count: int = Field(default=0, ge=0)
    order_volume: int = Field(default=0, ge=0)
    quality_rejection_rate: float = Field(default=1.5, ge=0.0, le=100.0)
    order_fulfillment_rate: float = Field(default=95.0, ge=0.0, le=100.0)
    unit_cost_index: Optional[float] = Field(default=None, ge=0.0)
    available_capacity_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    supplier_status: str = Field(default="Active", max_length=32)
    notes: Optional[str] = None


class SupplierCreate(SupplierBase):
    pass


class SupplierUpdate(BaseModel):
    supplier_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    company_name: Optional[str] = Field(default=None, min_length=2, max_length=220)
    tier: Optional[str] = Field(default=None, max_length=40)
    industry: Optional[str] = Field(default=None, max_length=120)
    supplier_category: Optional[str] = Field(default=None, max_length=120)
    material_supplied: Optional[str] = Field(default=None, max_length=200)
    country: Optional[str] = Field(default=None, max_length=100)
    state: Optional[str] = Field(default=None, max_length=100)
    city: Optional[str] = Field(default=None, max_length=100)
    contact_email: Optional[str] = Field(default=None, max_length=255)
    contact_number: Optional[str] = Field(default=None, max_length=64)
    delivery_reliability: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    avg_delivery_time: Optional[float] = Field(default=None, ge=0.0)
    historical_delay_count: Optional[int] = Field(default=None, ge=0)
    order_volume: Optional[int] = Field(default=None, ge=0)
    quality_rejection_rate: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    order_fulfillment_rate: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    unit_cost_index: Optional[float] = Field(default=None, ge=0.0)
    available_capacity_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    supplier_status: Optional[str] = Field(default=None, max_length=32)
    notes: Optional[str] = None


class SupplierOut(SupplierBase):
    id: int
    data_source: str
    created_at: datetime
    updated_at: datetime
    latest_risk_score: Optional[float] = None
    latest_risk_category: Optional[str] = None

    model_config = {"from_attributes": True}


class PaginatedSuppliers(BaseModel):
    items: List[SupplierOut]
    total: int
    page: int
    page_size: int
    total_pages: int
