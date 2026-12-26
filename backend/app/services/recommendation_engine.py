from typing import Any, Dict, List
from sqlalchemy.orm import Session

from app.models.intelligence import AlternativeRecommendation, SupplierRiskScore
from app.models.supplier import Supplier


def recommend_alternatives(db: Session, target_supplier_id: int, limit: int = 8) -> Dict[str, Any]:
    target = db.query(Supplier).filter(Supplier.id == target_supplier_id).first()
    if not target:
        return {"found": False, "target_supplier": None, "recommendations": []}

    # Latest risk score per supplier
    risk_map: Dict[int, SupplierRiskScore] = {}
    for r in db.query(SupplierRiskScore).order_by(SupplierRiskScore.calculated_at.desc()).all():
        if r.supplier_id not in risk_map:
            risk_map[r.supplier_id] = r

    target_risk = risk_map.get(target.id)
    candidates = (
        db.query(Supplier)
        .filter(Supplier.id != target.id, Supplier.supplier_status == "Active")
        .all()
    )

    scored: List[Dict[str, Any]] = []
    target_mat_lower = target.material_supplied.lower()
    target_cat_lower = target.supplier_category.lower()

    for c in candidates:
        c_mat_lower = c.material_supplied.lower()
        c_cat_lower = c.supplier_category.lower()

        # Material compatibility (0-100)
        if c_mat_lower == target_mat_lower:
            mat_compat = 100.0
        elif any(tok in c_mat_lower for tok in target_mat_lower.split() if len(tok) > 3):
            mat_compat = 80.0
        elif c_cat_lower == target_cat_lower:
            mat_compat = 65.0
        elif c.industry.lower() == target.industry.lower():
            mat_compat = 40.0
        else:
            continue  # Not compatible enough to recommend

        c_risk = risk_map.get(c.id)
        c_risk_score = c_risk.overall_score if c_risk else 35.0

        # Geographic proximity (same country = 90, else 55 - diversification is also valid)
        geo_score = 90.0 if c.country.lower() == target.country.lower() else 55.0

        # Performance & reliability
        perf_score = max(0.0, min(100.0, 0.6 * c.delivery_reliability + 0.4 * c.order_fulfillment_rate - c.quality_rejection_rate * 2.0))

        # Cost & capacity only if actually present in data
        cost_competitiveness = None
        if c.unit_cost_index is not None and target.unit_cost_index is not None and target.unit_cost_index > 0:
            ratio = target.unit_cost_index / max(c.unit_cost_index, 0.01)
            cost_competitiveness = round(min(100.0, max(20.0, ratio * 75.0)), 1)

        rec_score = (
            0.35 * mat_compat
            + 0.25 * c.delivery_reliability
            + 0.20 * (100.0 - c_risk_score)
            + 0.10 * perf_score
            + 0.10 * geo_score
        )
        rec_score = round(max(0.0, min(100.0, rec_score)), 2)

        reasons = []
        if mat_compat >= 80:
            reasons.append(f"High material compatibility ({mat_compat:.0f}%)")
        else:
            reasons.append(f"Same supplier category ({c.supplier_category})")
        reasons.append(f"Delivery reliability {c.delivery_reliability:.1f}%")
        reasons.append(f"Risk score {c_risk_score:.1f}/100 ({c_risk.risk_category if c_risk else 'Unscored'})")
        if c.country.lower() != target.country.lower():
            reasons.append(f"Geographic diversification ({c.country})")
        else:
            reasons.append(f"Domestic proximity ({c.country})")

        scored.append(
            {
                "supplier_id": c.id,
                "supplier_code": c.supplier_code,
                "supplier_name": c.supplier_name,
                "company_name": c.company_name,
                "tier": c.tier,
                "country": c.country,
                "material_supplied": c.material_supplied,
                "supplier_category": c.supplier_category,
                "material_compatibility": round(mat_compat, 1),
                "delivery_reliability": round(c.delivery_reliability, 1),
                "order_fulfillment_rate": round(c.order_fulfillment_rate, 1),
                "geographic_proximity_score": round(geo_score, 1),
                "risk_score": round(c_risk_score, 2),
                "risk_category": c_risk.risk_category if c_risk else "Unscored",
                "unit_cost_index": c.unit_cost_index,  # None if not in dataset
                "available_capacity_pct": c.available_capacity_pct,  # None if not in dataset
                "cost_competitiveness_score": cost_competitiveness,
                "recommendation_score": rec_score,
                "explanation": "; ".join(reasons) + ".",
            }
        )

    scored.sort(key=lambda x: x["recommendation_score"], reverse=True)
    top = scored[:limit]

    # Persist top recommendations
    db.query(AlternativeRecommendation).filter(
        AlternativeRecommendation.target_supplier_id == target.id
    ).delete()
    for item in top:
        db.add(
            AlternativeRecommendation(
                target_supplier_id=target.id,
                recommended_supplier_id=item["supplier_id"],
                recommendation_score=item["recommendation_score"],
                material_compatibility=item["material_compatibility"],
                delivery_reliability=item["delivery_reliability"],
                geographic_proximity_score=item["geographic_proximity_score"],
                risk_score=item["risk_score"],
                explanation=item["explanation"],
            )
        )
    db.commit()

    return {
        "found": True,
        "target_supplier": {
            "id": target.id,
            "supplier_code": target.supplier_code,
            "supplier_name": target.supplier_name,
            "material_supplied": target.material_supplied,
            "supplier_category": target.supplier_category,
            "country": target.country,
            "risk_score": target_risk.overall_score if target_risk else None,
            "risk_category": target_risk.risk_category if target_risk else "Unscored",
        },
        "recommendations": top,
    }
