from collections import Counter
from datetime import datetime, timezone
from typing import Dict, List, Tuple

from sqlalchemy.orm import Session

from app.graph.network_analyzer import SupplyChainGraphAnalyzer
from app.models.intelligence import Alert, RiskConfiguration, SupplierRiskScore
from app.models.material import Material, SupplierMaterial
from app.models.operations import Disruption
from app.models.supplier import Supplier


def classify_risk(score: float) -> str:
    if score >= 75.0:
        return "Critical Risk"
    if score >= 50.0:
        return "High Risk"
    if score >= 25.0:
        return "Medium Risk"
    return "Low Risk"


def get_or_create_risk_config(db: Session) -> RiskConfiguration:
    cfg = db.query(RiskConfiguration).filter(RiskConfiguration.name == "default").first()
    if not cfg:
        cfg = RiskConfiguration(name="default")
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    return cfg


def recalculate_all_risk_scores(db: Session, generate_alerts: bool = False) -> Tuple[int, List[SupplierRiskScore]]:
    """
    Explainable weighted rule-based risk scoring engine (0-100).
    Distinct from ML disruption prediction.
    """
    cfg = get_or_create_risk_config(db)
    suppliers = db.query(Supplier).all()
    if not suppliers:
        return 0, []

    # Geographic concentration: % of suppliers in same country
    country_counts = Counter(s.country for s in suppliers)
    total_suppliers = max(len(suppliers), 1)

    # Graph dependency metrics
    analyzer = SupplyChainGraphAnalyzer(db)
    graph_metrics = analyzer.compute_metrics()
    out_degrees = graph_metrics["out_degree"]
    in_degrees = graph_metrics["in_degree"]
    betweenness = graph_metrics["betweenness_centrality"]
    single_source_nodes = set(graph_metrics["single_source_nodes"])

    # Material criticality lookup
    materials_by_id = {m.id: m for m in db.query(Material).all()}
    sup_mats = db.query(SupplierMaterial).all()
    mat_crit_by_supplier: Dict[int, float] = {}
    for sm in sup_mats:
        mat = materials_by_id.get(sm.material_id)
        if mat:
            prev = mat_crit_by_supplier.get(sm.supplier_id, 0.0)
            mat_crit_by_supplier[sm.supplier_id] = max(prev, mat.criticality_score)

    # Disruption counts
    disruption_counts: Dict[int, Tuple[int, float]] = {}
    for d in db.query(Disruption).all():
        cnt, max_imp = disruption_counts.get(d.supplier_id, (0, 0.0))
        disruption_counts[d.supplier_id] = (cnt + 1, max(max_imp, d.impact_score))

    now = datetime.now(timezone.utc)
    created_scores: List[SupplierRiskScore] = []

    # Normalize weights to sum to 1.0
    total_w = (
        cfg.delivery_reliability_weight
        + cfg.historical_disruption_weight
        + cfg.dependency_concentration_weight
        + cfg.geographic_concentration_weight
        + cfg.material_criticality_weight
        + cfg.supplier_performance_weight
    ) or 1.0

    for s in suppliers:
        # 1. Delivery reliability risk (inverse of reliability + delay penalty)
        rel_risk = max(0.0, min(100.0, (100.0 - s.delivery_reliability) * 1.35 + min(s.historical_delay_count * 2.5, 25.0)))

        # 2. Historical disruption risk
        d_cnt, d_max_imp = disruption_counts.get(s.id, (0, 0.0))
        hist_disruption_risk = max(0.0, min(100.0, d_cnt * 18.0 + d_max_imp * 0.35))

        # 3. Dependency concentration risk (upstream single-source or downstream critical hub)
        out_d = out_degrees.get(s.id, 0)
        in_d = in_degrees.get(s.id, 0)
        bet = betweenness.get(s.id, 0.0)
        dep_risk = min(100.0, (out_d * 10.0) + (bet * 400.0) + (25.0 if s.id in single_source_nodes else 0.0) + (15.0 if in_d == 1 else 0.0))

        # 4. Geographic concentration risk
        geo_share = country_counts[s.country] / total_suppliers
        geo_risk = min(100.0, geo_share * 220.0)

        # 5. Material criticality risk
        mat_crit = mat_crit_by_supplier.get(s.id, 50.0)

        # 6. Supplier performance risk (quality rejection + fulfillment gap + lead time)
        perf_risk = max(
            0.0,
            min(
                100.0,
                (100.0 - s.order_fulfillment_rate) * 1.4
                + s.quality_rejection_rate * 4.5
                + max(0.0, (s.avg_delivery_time - 10.0) * 1.5),
            ),
        )

        overall = (
            rel_risk * cfg.delivery_reliability_weight
            + hist_disruption_risk * cfg.historical_disruption_weight
            + dep_risk * cfg.dependency_concentration_weight
            + geo_risk * cfg.geographic_concentration_weight
            + mat_crit * cfg.material_criticality_weight
            + perf_risk * cfg.supplier_performance_weight
        ) / total_w
        overall = round(max(0.0, min(100.0, overall)), 2)
        category = classify_risk(overall)

        # Build human-readable explanation & mitigation actions
        drivers = [
            ("Delivery reliability", rel_risk),
            ("Historical disruptions", hist_disruption_risk),
            ("Dependency concentration", dep_risk),
            ("Geographic concentration", geo_risk),
            ("Material criticality", mat_crit),
            ("Supplier performance", perf_risk),
        ]
        drivers.sort(key=lambda x: x[1], reverse=True)
        top_two = [f"{name} ({val:.1f}/100)" for name, val in drivers[:2]]
        explanation = (
            f"Rule-based weighted score is {overall:.1f}/100 ({category}). "
            f"Primary risk drivers: {top_two[0]} and {top_two[1]}."
        )

        mitigations: List[str] = []
        if rel_risk >= 50:
            mitigations.append("Establish SLA penalty clauses and buffer safety stock for delivery delays.")
        if dep_risk >= 50:
            mitigations.append("Qualify secondary/alternative suppliers to eliminate single-source dependency.")
        if hist_disruption_risk >= 50:
            mitigations.append("Conduct quarterly operational resilience audit and contingency planning.")
        if geo_risk >= 50:
            mitigations.append("Diversify sourcing across multiple geographic regions.")
        if perf_risk >= 50:
            mitigations.append("Initiate supplier quality improvement program (CAPA).")
        if not mitigations:
            mitigations.append("Maintain standard quarterly monitoring and performance reviews.")

        score_obj = SupplierRiskScore(
            supplier_id=s.id,
            overall_score=overall,
            risk_category=category,
            delivery_reliability_score=round(rel_risk, 2),
            historical_disruption_score=round(hist_disruption_risk, 2),
            dependency_concentration_score=round(dep_risk, 2),
            geographic_concentration_score=round(geo_risk, 2),
            material_criticality_score=round(mat_crit, 2),
            supplier_performance_score=round(perf_risk, 2),
            explanation=explanation,
            mitigation_actions=mitigations,
            scoring_method="rule_based_weighted",
            calculated_at=now,
        )
        db.add(score_obj)
        created_scores.append(score_obj)

        if generate_alerts and category in ("Critical Risk", "High Risk"):
            existing = (
                db.query(Alert)
                .filter(Alert.supplier_id == s.id, Alert.is_resolved == False, Alert.alert_type == "HIGH_RISK_SCORE")
                .first()
            )
            if not existing:
                db.add(
                    Alert(
                        supplier_id=s.id,
                        alert_type="HIGH_RISK_SCORE",
                        severity="Critical" if category == "Critical Risk" else "High",
                        title=f"{category}: {s.supplier_name}",
                        message=f"Rule-based risk score reached {overall:.1f}/100. {top_two[0]} is elevated.",
                    )
                )

    db.commit()
    return len(created_scores), created_scores
