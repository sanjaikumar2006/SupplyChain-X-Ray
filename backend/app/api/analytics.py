from collections import Counter, defaultdict
from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, log_audit, require_admin
from app.database.session import get_db
from app.graph.network_analyzer import SupplyChainGraphAnalyzer
from app.models.intelligence import Alert, AuditLog, MLPrediction, SupplierRiskScore
from app.models.operations import Delivery, Disruption
from app.models.supplier import Supplier
from app.models.user import User
from app.services.demo_seeder import seed_demo_dataset

router = APIRouter(prefix="/analytics", tags=["Analytics"])


def _latest_risk_map(db: Session) -> dict[int, SupplierRiskScore]:
    risk_map = {}
    for r in db.query(SupplierRiskScore).order_by(SupplierRiskScore.calculated_at.desc()).all():
        if r.supplier_id not in risk_map:
            risk_map[r.supplier_id] = r
    return risk_map


def _latest_ml_map(db: Session) -> dict[int, MLPrediction]:
    ml_map = {}
    for m in db.query(MLPrediction).order_by(MLPrediction.predicted_at.desc()).all():
        if m.supplier_id not in ml_map:
            ml_map[m.supplier_id] = m
    return ml_map


@router.get("/overview")
def get_overview(
    industry: Optional[str] = None,
    category: Optional[str] = None,
    country: Optional[str] = None,
    risk_level: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    sup_q = db.query(Supplier)
    if industry:
        sup_q = sup_q.filter(Supplier.industry == industry)
    if category:
        sup_q = sup_q.filter(Supplier.supplier_category == category)
    if country:
        sup_q = sup_q.filter(Supplier.country == country)
    suppliers = sup_q.all()

    risk_map = _latest_risk_map(db)
    if risk_level:
        suppliers = [s for s in suppliers if (risk_map.get(s.id) and risk_map[s.id].risk_category == risk_level)]

    sup_ids = {s.id for s in suppliers}
    ml_map = _latest_ml_map(db)

    total_suppliers = len(suppliers)
    active_suppliers = sum(1 for s in suppliers if s.supplier_status == "Active")
    high_risk_suppliers = sum(
        1 for s in suppliers
        if s.id in risk_map and risk_map[s.id].risk_category in ("High Risk", "Critical Risk")
    )
    predicted_disruption_cases = sum(
        1 for s in suppliers
        if s.id in ml_map and ml_map[s.id].disruption_probability >= 0.50
    )

    # Deliveries filtered by supplier and optional date range
    deliv_q = db.query(Delivery)
    if start_date:
        deliv_q = deliv_q.filter(Delivery.scheduled_date >= start_date)
    if end_date:
        deliv_q = deliv_q.filter(Delivery.scheduled_date <= end_date)
    deliveries = [d for d in deliv_q.all() if d.supplier_id in sup_ids]

    avg_delivery_delay = round(
        sum(d.delay_days for d in deliveries) / len(deliveries), 2
    ) if deliveries else 0.0

    # Graph critical dependencies
    analyzer = SupplyChainGraphAnalyzer(db)
    network = analyzer.get_network_payload()
    critical_dependencies = sum(
        1 for n in network["nodes"]
        if n["supplier_id"] in sup_ids and (n["is_critical_hub"] or n["is_single_source_dependent"])
    )

    # Chart A: Risk Distribution
    risk_counts = Counter(
        risk_map[s.id].risk_category if s.id in risk_map else "Low Risk"
        for s in suppliers
    )
    risk_distribution = [
        {"category": cat, "count": risk_counts.get(cat, 0)}
        for cat in ["Low Risk", "Medium Risk", "High Risk", "Critical Risk"]
    ]

    # Chart B: Monthly Delivery Performance
    monthly_deliv = defaultdict(lambda: {"on_time": 0, "delayed": 0, "failed": 0})
    for d in deliveries:
        ym = d.scheduled_date.strftime("%Y-%m")
        if d.status == "On-Time":
            monthly_deliv[ym]["on_time"] += 1
        elif d.status == "Delayed":
            monthly_deliv[ym]["delayed"] += 1
        else:
            monthly_deliv[ym]["failed"] += 1
    monthly_delivery_performance = [
        {"month": m, **monthly_deliv[m]}
        for m in sorted(monthly_deliv.keys())[-12:]
    ]

    # Chart C: Supplier Dependency Distribution (by tier)
    tier_counts = Counter(s.tier for s in suppliers)
    dependency_distribution = [
        {"tier": t, "count": tier_counts.get(t, 0)}
        for t in ["Manufacturer", "Tier 1", "Tier 2", "Tier 3", "Raw Material"]
    ]

    # Chart D: Supplier Performance Trends (monthly avg reliability / on-time rate)
    performance_trends = []
    for m in sorted(monthly_deliv.keys())[-12:]:
        tot = monthly_deliv[m]["on_time"] + monthly_deliv[m]["delayed"] + monthly_deliv[m]["failed"]
        otd = round((monthly_deliv[m]["on_time"] / tot) * 100.0, 1) if tot > 0 else 0.0
        performance_trends.append({"month": m, "on_time_rate": otd, "total_deliveries": tot})

    # Chart E: Material Category Risk Analysis
    cat_scores = defaultdict(list)
    for s in suppliers:
        if s.id in risk_map:
            cat_scores[s.supplier_category].append(risk_map[s.id].overall_score)
    category_risk = [
        {
            "category": cat,
            "avg_risk_score": round(sum(scores) / len(scores), 1),
            "supplier_count": len(scores),
        }
        for cat, scores in sorted(cat_scores.items())
    ]

    # Chart F: Disruption Trend Analysis
    dis_q = db.query(Disruption)
    if start_date:
        dis_q = dis_q.filter(Disruption.start_date >= start_date)
    if end_date:
        dis_q = dis_q.filter(Disruption.start_date <= end_date)
    disruptions = [dis for dis in dis_q.all() if dis.supplier_id in sup_ids]
    monthly_dis = defaultdict(int)
    for dis in disruptions:
        monthly_dis[dis.start_date.strftime("%Y-%m")] += 1
    disruption_trends = [
        {"month": m, "disruptions": monthly_dis[m]}
        for m in sorted(monthly_dis.keys())[-12:]
    ]

    # Recent Alerts
    alerts = (
        db.query(Alert)
        .filter(Alert.is_resolved == False)
        .order_by(Alert.created_at.desc())
        .limit(8)
        .all()
    )

    # Filter options
    all_sups = db.query(Supplier).all()
    filter_options = {
        "industries": sorted({s.industry for s in all_sups}),
        "categories": sorted({s.supplier_category for s in all_sups}),
        "countries": sorted({s.country for s in all_sups}),
    }

    return {
        "kpis": {
            "total_suppliers": total_suppliers,
            "active_suppliers": active_suppliers,
            "high_risk_suppliers": high_risk_suppliers,
            "critical_dependencies": critical_dependencies,
            "avg_delivery_delay": avg_delivery_delay,
            "predicted_disruption_cases": predicted_disruption_cases,
        },
        "charts": {
            "risk_distribution": risk_distribution,
            "monthly_delivery_performance": monthly_delivery_performance,
            "dependency_distribution": dependency_distribution,
            "performance_trends": performance_trends,
            "category_risk": category_risk,
            "disruption_trends": disruption_trends,
        },
        "recent_alerts": [
            {
                "id": a.id,
                "supplier_id": a.supplier_id,
                "alert_type": a.alert_type,
                "severity": a.severity,
                "title": a.title,
                "message": a.message,
                "created_at": a.created_at.isoformat(),
            }
            for a in alerts
        ],
        "filter_options": filter_options,
        "data_source_summary": dict(Counter(s.data_source for s in all_sups)),
    }


@router.get("/risk-distribution")
def get_risk_distribution(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    risk_map = _latest_risk_map(db)
    counts = Counter(r.risk_category for r in risk_map.values())
    return [
        {"category": cat, "count": counts.get(cat, 0)}
        for cat in ["Low Risk", "Medium Risk", "High Risk", "Critical Risk"]
    ]


@router.get("/performance")
def get_supplier_performance(
    category: Optional[str] = None,
    limit: int = Query(50, ge=1, le=300),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    sup_q = db.query(Supplier)
    if category:
        sup_q = sup_q.filter(Supplier.supplier_category == category)
    suppliers = sup_q.all()

    deliveries_by_sup = defaultdict(list)
    for d in db.query(Delivery).all():
        deliveries_by_sup[d.supplier_id].append(d)

    leaderboard = []
    cat_perf = defaultdict(lambda: {"reliability": [], "fulfillment": [], "rejection": []})

    for s in suppliers:
        ds = deliveries_by_sup.get(s.id, [])
        if ds:
            on_time = sum(1 for d in ds if d.status == "On-Time")
            otd_rate = round((on_time / len(ds)) * 100.0, 1)
            avg_delay = round(sum(d.delay_days for d in ds) / len(ds), 2)
        else:
            otd_rate = round(s.delivery_reliability, 1)
            avg_delay = round(s.avg_delivery_time * 0.15, 2)

        perf_score = round(
            max(0.0, min(100.0, 0.45 * otd_rate + 0.35 * s.order_fulfillment_rate + 0.20 * max(0.0, 100.0 - s.quality_rejection_rate * 8.0))),
            1,
        )

        leaderboard.append(
            {
                "supplier_id": s.id,
                "supplier_code": s.supplier_code,
                "supplier_name": s.supplier_name,
                "category": s.supplier_category,
                "country": s.country,
                "tier": s.tier,
                "on_time_delivery_rate": otd_rate,
                "avg_delivery_delay": avg_delay,
                "order_fulfillment_rate": round(s.order_fulfillment_rate, 1),
                "quality_rejection_rate": round(s.quality_rejection_rate, 2),
                "historical_reliability": round(s.delivery_reliability, 1),
                "performance_score": perf_score,
                "data_source": s.data_source,
            }
        )
        cat_perf[s.supplier_category]["reliability"].append(otd_rate)
        cat_perf[s.supplier_category]["fulfillment"].append(s.order_fulfillment_rate)
        cat_perf[s.supplier_category]["rejection"].append(s.quality_rejection_rate)

    leaderboard.sort(key=lambda x: x["performance_score"], reverse=True)

    category_summary = [
        {
            "category": cat,
            "avg_on_time_rate": round(sum(v["reliability"]) / len(v["reliability"]), 1),
            "avg_fulfillment_rate": round(sum(v["fulfillment"]) / len(v["fulfillment"]), 1),
            "avg_rejection_rate": round(sum(v["rejection"]) / len(v["rejection"]), 2),
        }
        for cat, v in sorted(cat_perf.items())
    ]

    return {
        "leaderboard": leaderboard[:limit],
        "category_summary": category_summary,
    }


@router.post("/alerts/{alert_id}/resolve")
def resolve_alert(alert_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.is_resolved = True
    db.commit()
    log_audit(db, current_user.id, "ALERT_RESOLVE", "alert", str(alert_id), f"Resolved: {alert.title}")
    return {"status": "resolved", "id": alert_id}


@router.get("/audit-logs")
def get_audit_logs(limit: int = 50, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": l.id,
            "user_id": l.user_id,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "details": l.details,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]


@router.post("/demo/reset")
def reset_demo(db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    result = seed_demo_dataset(db, force_reset=True)
    log_audit(db, current_user.id, "DEMO_RESET", "system", None, "Reset synthetic demonstration dataset")
    return result
