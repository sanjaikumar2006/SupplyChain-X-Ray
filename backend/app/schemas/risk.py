from typing import List, Optional
from pydantic import BaseModel, Field


class RiskConfigUpdate(BaseModel):
    delivery_reliability_weight: float = Field(ge=0.0, le=1.0)
    historical_disruption_weight: float = Field(ge=0.0, le=1.0)
    dependency_concentration_weight: float = Field(ge=0.0, le=1.0)
    geographic_concentration_weight: float = Field(ge=0.0, le=1.0)
    material_criticality_weight: float = Field(ge=0.0, le=1.0)
    supplier_performance_weight: float = Field(ge=0.0, le=1.0)


class RiskConfigOut(RiskConfigUpdate):
    id: int
    name: str

    model_config = {"from_attributes": True}


class SupplierRiskOut(BaseModel):
    supplier_id: int
    supplier_code: str
    supplier_name: str
    country: str
    industry: str
    tier: str
    data_source: str
    overall_score: float
    risk_category: str
    delivery_reliability_score: float
    historical_disruption_score: float
    dependency_concentration_score: float
    geographic_concentration_score: float
    material_criticality_score: float
    supplier_performance_score: float
    explanation: str
    mitigation_actions: List[str]
    scoring_method: str
    calculated_at: Optional[str] = None
