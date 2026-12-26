import math
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, log_audit, require_admin
from app.database.session import get_db
from app.graph.network_analyzer import SupplyChainGraphAnalyzer
from app.models.intelligence import MLPrediction, SupplierRiskScore
from app.models.operations import Delivery, Disruption, PurchaseOrder
from app.models.supplier import Supplier
from app.models.user import User
from app.schemas.supplier import PaginatedSuppliers, SupplierCreate, SupplierOut, SupplierUpdate
from app.services.risk_engine import recalculate_all_risk_scores

router = APIRouter(prefix="/suppliers", tags=["Suppliers"])


def _attach_latest_risk(db: Session, suppliers: list[Supplier]) -> list[SupplierOut]:
    if not suppliers:
        return []
    sup_ids = [s.id for s in suppliers]
    risk_rows = (
        db.query(SupplierRiskScore)
        .filter(SupplierRiskScore.supplier_id.in_(sup_ids))
        .order_by(SupplierRiskScore.calculated_at.desc())
        .all()
    )
    latest_risk = {}
    for r in risk_rows:
        if r.supplier_id not in latest_risk:
            latest_risk[r.supplier_id] = r

    out = []
    for s in suppliers:
        item = SupplierOut.model_validate(s)
        r = latest_risk.get(s.id)
        if r:
            item.latest_risk_score = r.overall_score
            item.latest_risk_category = r.risk_category
        out.append(item)
    return out


@router.get("", response_model=PaginatedSuppliers)
def list_suppliers(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    search: Optional[str] = None,
    industry: Optional[str] = None,
    category: Optional[str] = None,
    country: Optional[str] = None,
    tier: Optional[str] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    data_source: Optional[str] = None,
    sort_by: str = Query("id"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(Supplier)
    if search:
        pattern = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Supplier.supplier_name.ilike(pattern),
                Supplier.supplier_code.ilike(pattern),
                Supplier.company_name.ilike(pattern),
                Supplier.material_supplied.ilike(pattern),
                Supplier.country.ilike(pattern),
            )
        )
    if industry:
        q = q.filter(Supplier.industry == industry)
    if category:
        q = q.filter(Supplier.supplier_category == category)
    if country:
        q = q.filter(Supplier.country == country)
    if tier:
        q = q.filter(Supplier.tier == tier)
    if status_filter:
        q = q.filter(Supplier.supplier_status == status_filter)
    if data_source:
        q = q.filter(Supplier.data_source == data_source)

    allowed_sorts = {
        "id": Supplier.id,
        "supplier_name": Supplier.supplier_name,
        "delivery_reliability": Supplier.delivery_reliability,
        "avg_delivery_time": Supplier.avg_delivery_time,
        "historical_delay_count": Supplier.historical_delay_count,
        "order_volume": Supplier.order_volume,
        "country": Supplier.country,
    }
    sort_col = allowed_sorts.get(sort_by, Supplier.id)
    q = q.order_by(desc(sort_col) if sort_order == "desc" else asc(sort_col))

    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()
    total_pages = max(1, math.ceil(total / page_size))

    return PaginatedSuppliers(
        items=_attach_latest_risk(db, items),
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post("", response_model=SupplierOut, status_code=status.HTTP_201_CREATED)
def create_supplier(
    payload: SupplierCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if db.query(Supplier).filter(Supplier.supplier_code == payload.supplier_code).first():
        raise HTTPException(status_code=400, detail="Supplier code already exists")

    sup = Supplier(**payload.model_dump(), data_source="manual")
    db.add(sup)
    db.commit()
    db.refresh(sup)

    recalculate_all_risk_scores(db, generate_alerts=False)
    log_audit(db, current_user.id, "SUPPLIER_CREATE", "supplier", str(sup.id), f"Created {sup.supplier_code}")
    return _attach_latest_risk(db, [sup])[0]


@router.get("/{supplier_id}", response_model=SupplierOut)
def get_supplier(
    supplier_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    sup = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not sup:
        raise HTTPException(status_code=404, detail="Supplier not found")
    return _attach_latest_risk(db, [sup])[0]


@router.get("/{supplier_id}/profile")
def get_supplier_profile(
    supplier_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    sup = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not sup:
        raise HTTPException(status_code=404, detail="Supplier not found")

    sup_out = _attach_latest_risk(db, [sup])[0]
    latest_risk = (
        db.query(SupplierRiskScore)
        .filter(SupplierRiskScore.supplier_id == supplier_id)
        .order_by(SupplierRiskScore.calculated_at.desc())
        .first()
    )
    latest_ml = (
        db.query(MLPrediction)
        .filter(MLPrediction.supplier_id == supplier_id)
        .order_by(MLPrediction.predicted_at.desc())
        .first()
    )
    deliveries = (
        db.query(Delivery)
        .filter(Delivery.supplier_id == supplier_id)
        .order_by(Delivery.scheduled_date.desc())
        .limit(30)
        .all()
    )
    disruptions = (
        db.query(Disruption)
        .filter(Disruption.supplier_id == supplier_id)
        .order_by(Disruption.start_date.desc())
        .all()
    )
    pos = (
        db.query(PurchaseOrder)
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .order_by(PurchaseOrder.order_date.desc())
        .limit(20)
        .all()
    )
    analyzer = SupplyChainGraphAnalyzer(db)
    dep_info = analyzer.get_supplier_dependencies(supplier_id)

    return {
        "supplier": sup_out.model_dump(),
        "risk_score": {
            "overall_score": latest_risk.overall_score,
            "risk_category": latest_risk.risk_category,
            "delivery_reliability_score": latest_risk.delivery_reliability_score,
            "historical_disruption_score": latest_risk.historical_disruption_score,
            "dependency_concentration_score": latest_risk.dependency_concentration_score,
            "geographic_concentration_score": latest_risk.geographic_concentration_score,
            "material_criticality_score": latest_risk.material_criticality_score,
            "supplier_performance_score": latest_risk.supplier_performance_score,
            "explanation": latest_risk.explanation,
            "mitigation_actions": latest_risk.mitigation_actions,
        } if latest_risk else None,
        "ml_prediction": {
            "model_name": latest_ml.model_name,
            "disruption_probability": latest_ml.disruption_probability,
            "predicted_risk_category": latest_ml.predicted_risk_category,
            "confidence": latest_ml.confidence,
            "is_baseline_fallback": latest_ml.is_baseline_fallback,
            "predicted_at": latest_ml.predicted_at.isoformat(),
        } if latest_ml else None,
        "dependencies": dep_info,
        "deliveries": [
            {
                "id": d.id,
                "delivery_code": d.delivery_code,
                "scheduled_date": d.scheduled_date.isoformat(),
                "actual_date": d.actual_date.isoformat() if d.actual_date else None,
                "delay_days": d.delay_days,
                "status": d.status,
                "ordered_quantity": d.ordered_quantity,
                "fulfilled_quantity": d.fulfilled_quantity,
                "rejected_quantity": d.rejected_quantity,
            }
            for d in deliveries
        ],
        "disruptions": [
            {
                "id": dis.id,
                "disruption_type": dis.disruption_type,
                "severity": dis.severity,
                "impact_score": dis.impact_score,
                "start_date": dis.start_date.isoformat(),
                "duration_days": dis.duration_days,
                "resolved": dis.resolved,
                "description": dis.description,
            }
            for dis in disruptions
        ],
        "purchase_orders": [
            {
                "id": po.id,
                "po_number": po.po_number,
                "quantity": po.quantity,
                "total_amount": po.total_amount,
                "order_date": po.order_date.isoformat(),
                "expected_delivery_date": po.expected_delivery_date.isoformat(),
                "status": po.status,
            }
            for po in pos
        ],
    }


@router.put("/{supplier_id}", response_model=SupplierOut)
def update_supplier(
    supplier_id: int,
    payload: SupplierUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sup = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not sup:
        raise HTTPException(status_code=404, detail="Supplier not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(sup, field, value)
    db.commit()
    db.refresh(sup)

    recalculate_all_risk_scores(db, generate_alerts=False)
    log_audit(db, current_user.id, "SUPPLIER_UPDATE", "supplier", str(sup.id), f"Updated {sup.supplier_code}")
    return _attach_latest_risk(db, [sup])[0]


@router.delete("/{supplier_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_supplier(
    supplier_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    sup = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not sup:
        raise HTTPException(status_code=404, detail="Supplier not found")
    code = sup.supplier_code
    db.delete(sup)
    db.commit()
    log_audit(db, current_user.id, "SUPPLIER_DELETE", "supplier", str(supplier_id), f"Deleted {code}")
    return None
