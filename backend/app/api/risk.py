from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, log_audit, require_admin
from app.database.session import get_db
from app.models.intelligence import SupplierRiskScore
from app.models.supplier import Supplier
from app.models.user import User
from app.schemas.risk import RiskConfigOut, RiskConfigUpdate, SupplierRiskOut
from app.services.risk_engine import get_or_create_risk_config, recalculate_all_risk_scores

router = APIRouter(prefix="/risk", tags=["Risk Intelligence"])


def _to_risk_out(s: Supplier, r: SupplierRiskScore) -> SupplierRiskOut:
    return SupplierRiskOut(
        supplier_id=s.id,
        supplier_code=s.supplier_code,
        supplier_name=s.supplier_name,
        country=s.country,
        industry=s.industry,
        tier=s.tier,
        data_source=s.data_source,
        overall_score=r.overall_score,
        risk_category=r.risk_category,
        delivery_reliability_score=r.delivery_reliability_score,
        historical_disruption_score=r.historical_disruption_score,
        dependency_concentration_score=r.dependency_concentration_score,
        geographic_concentration_score=r.geographic_concentration_score,
        material_criticality_score=r.material_criticality_score,
        supplier_performance_score=r.supplier_performance_score,
        explanation=r.explanation,
        mitigation_actions=r.mitigation_actions or [],
        scoring_method=r.scoring_method,
        calculated_at=r.calculated_at.isoformat() if r.calculated_at else None,
    )


@router.get("/config", response_model=RiskConfigOut)
def get_risk_config(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return get_or_create_risk_config(db)


@router.put("/config", response_model=RiskConfigOut)
def update_risk_config(
    payload: RiskConfigUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    total = (
        payload.delivery_reliability_weight
        + payload.historical_disruption_weight
        + payload.dependency_concentration_weight
        + payload.geographic_concentration_weight
        + payload.material_criticality_weight
        + payload.supplier_performance_weight
    )
    if total <= 0:
        raise HTTPException(status_code=400, detail="Sum of risk weights must be greater than 0")

    cfg = get_or_create_risk_config(db)
    for k, v in payload.model_dump().items():
        setattr(cfg, k, v)
    db.commit()
    db.refresh(cfg)

    recalculate_all_risk_scores(db, generate_alerts=True)
    log_audit(db, current_user.id, "RISK_CONFIG_UPDATE", "risk_configuration", str(cfg.id), "Updated risk weights & recalculated")
    return cfg


@router.get("/suppliers", response_model=List[SupplierRiskOut])
def list_supplier_risks(
    risk_category: Optional[str] = None,
    limit: int = Query(250, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    suppliers_by_id = {s.id: s for s in db.query(Supplier).all()}
    risk_rows = db.query(SupplierRiskScore).order_by(SupplierRiskScore.calculated_at.desc()).all()

    seen = set()
    out: List[SupplierRiskOut] = []
    for r in risk_rows:
        if r.supplier_id in seen:
            continue
        seen.add(r.supplier_id)
        s = suppliers_by_id.get(r.supplier_id)
        if not s:
            continue
        if risk_category and r.risk_category != risk_category:
            continue
        out.append(_to_risk_out(s, r))

    out.sort(key=lambda x: x.overall_score, reverse=True)
    return out[:limit]


@router.get("/suppliers/{supplier_id}", response_model=SupplierRiskOut)
def get_supplier_risk(supplier_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    s = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Supplier not found")
    r = (
        db.query(SupplierRiskScore)
        .filter(SupplierRiskScore.supplier_id == supplier_id)
        .order_by(SupplierRiskScore.calculated_at.desc())
        .first()
    )
    if not r:
        recalculate_all_risk_scores(db, generate_alerts=False)
        r = (
            db.query(SupplierRiskScore)
            .filter(SupplierRiskScore.supplier_id == supplier_id)
            .order_by(SupplierRiskScore.calculated_at.desc())
            .first()
        )
    if not r:
        raise HTTPException(status_code=404, detail="Risk score not available")
    return _to_risk_out(s, r)


@router.post("/recalculate")
def recalculate_risks(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    count, _ = recalculate_all_risk_scores(db, generate_alerts=True)
    log_audit(db, current_user.id, "RISK_RECALCULATE", "supplier_risk_scores", None, f"Recalculated {count} suppliers")
    return {"status": "ok", "recalculated_count": count}
