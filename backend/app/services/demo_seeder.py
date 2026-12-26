import random
from datetime import date, timedelta
from typing import List

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.ml.disruption_predictor import generate_predictions, train_and_evaluate
from app.models.intelligence import Alert, AlternativeRecommendation, MLPrediction, RiskConfiguration, SupplierRiskScore
from app.models.material import Material, SupplierMaterial
from app.models.operations import Delivery, Disruption, PurchaseOrder
from app.models.organization import Organization
from app.models.relationship import SupplierRelationship
from app.models.supplier import Supplier
from app.models.user import User
from app.services.risk_engine import recalculate_all_risk_scores

INDUSTRIES = ["Automotive", "Semiconductors", "Aerospace", "Industrial Machinery", "Medical Devices", "Consumer Electronics"]
CATEGORIES = ["Semiconductors & ICs", "Precision Metals", "Polymers & Resins", "Battery & Power", "Sensors & Optics", "Packaging & Logistics", "PCB & Assemblies"]
COUNTRIES = [
    ("United States", "Texas", "Austin"),
    ("United States", "Michigan", "Detroit"),
    ("Germany", "Bavaria", "Munich"),
    ("Japan", "Aichi", "Nagoya"),
    ("Taiwan", "Hsinchu", "Hsinchu"),
    ("South Korea", "Gyeonggi", "Suwon"),
    ("China", "Guangdong", "Shenzhen"),
    ("India", "Tamil Nadu", "Chennai"),
    ("Mexico", "Nuevo Leon", "Monterrey"),
    ("United Kingdom", "West Midlands", "Birmingham"),
]
TIERS = ["Manufacturer", "Tier 1", "Tier 2", "Tier 3", "Raw Material"]
DISRUPTION_TYPES = [
    "Logistics Delay",
    "Raw Material Shortage",
    "Quality Failure",
    "Capacity Bottleneck",
    "Port Congestion",
    "Geopolitical Tariff",
]
MATERIAL_BASES = [
    "Silicon Wafer", "Lithium Carbonate", "Aerospace Aluminum Alloy", "Copper Foil", "Neodymium Magnet",
    "Microcontroller Unit", "Optical Lens Glass", "Carbon Fiber Composite", "High-Temp Polymer", "Ball Bearing Assembly",
    "Power MOSFET", "Ceramic Capacitor", "Stainless Steel Sheet", "Titanium Forging", "Epoxy Resin",
    "Display Driver IC", "Thermal Interface Pad", "Precision Gear", "Wire Harness", "Solenoid Valve",
]


def seed_default_users_and_org(db: Session) -> None:
    org = db.query(Organization).filter(Organization.name == "Apex Global Manufacturing").first()
    if not org:
        org = Organization(name="Apex Global Manufacturing", industry="Industrial Manufacturing", country="United States")
        db.add(org)
        db.commit()
        db.refresh(org)

    if not db.query(User).filter(User.email == "admin@supplychainxray.io").first():
        db.add(
            User(
                email="admin@supplychainxray.io",
                full_name="System Administrator",
                hashed_password=hash_password("Admin@123"),
                role="admin",
                organization_id=org.id,
            )
        )
    if not db.query(User).filter(User.email == "analyst@supplychainxray.io").first():
        db.add(
            User(
                email="analyst@supplychainxray.io",
                full_name="Supply Chain Analyst",
                hashed_password=hash_password("Analyst@123"),
                role="analyst",
                organization_id=org.id,
            )
        )
    if not db.query(RiskConfiguration).filter(RiskConfiguration.name == "default").first():
        db.add(RiskConfiguration(name="default"))
    db.commit()


def seed_demo_dataset(db: Session, force_reset: bool = False) -> dict:
    seed_default_users_and_org(db)

    existing_count = db.query(Supplier).count()
    if existing_count > 0 and not force_reset:
        return {"seeded": False, "message": f"Database already contains {existing_count} suppliers."}

    if force_reset:
        # Clear synthetic and derived records cleanly
        db.query(AlternativeRecommendation).delete()
        db.query(MLPrediction).delete()
        db.query(SupplierRiskScore).delete()
        db.query(Alert).delete()
        db.query(Disruption).filter(Disruption.data_source == "synthetic").delete()
        db.query(Delivery).filter(Delivery.data_source == "synthetic").delete()
        db.query(PurchaseOrder).filter(PurchaseOrder.data_source == "synthetic").delete()
        db.query(SupplierRelationship).filter(SupplierRelationship.data_source == "synthetic").delete()
        db.query(SupplierMaterial).delete()
        db.query(Material).filter(Material.data_source == "synthetic").delete()
        db.query(Supplier).filter(Supplier.data_source == "synthetic").delete()
        db.commit()

    rng = random.Random(settings.DEMO_RANDOM_SEED)

    # 1. Create 100 materials
    materials: List[Material] = []
    for i in range(1, 101):
        base = MATERIAL_BASES[(i - 1) % len(MATERIAL_BASES)]
        cat = CATEGORIES[(i - 1) % len(CATEGORIES)]
        mat = Material(
            material_code=f"MAT-{i:04d}",
            name=f"{base} Grade-{(i // len(MATERIAL_BASES)) + 1}",
            category=cat,
            criticality_score=round(rng.uniform(30.0, 96.0), 1),
            unit="units",
            data_source="synthetic",
        )
        db.add(mat)
        materials.append(mat)
    db.flush()

    # 2. Create 250 suppliers across tiers (5 Manufacturers, 60 Tier 1, 85 Tier 2, 60 Tier 3, 40 Raw Material)
    tier_distribution = (
        ["Manufacturer"] * 5
        + ["Tier 1"] * 60
        + ["Tier 2"] * 85
        + ["Tier 3"] * 60
        + ["Raw Material"] * 40
    )

    suppliers: List[Supplier] = []
    for idx, tier in enumerate(tier_distribution, start=1):
        country, state, city = COUNTRIES[rng.randint(0, len(COUNTRIES) - 1)]
        industry = INDUSTRIES[idx % len(INDUSTRIES)]
        category = CATEGORIES[idx % len(CATEGORIES)]
        mat = materials[idx % len(materials)]

        # Profile archetype: normal (65%), delayed/risky (20%), high-performing alternative (15%)
        roll = rng.random()
        if roll < 0.20:
            reliability = round(rng.uniform(54.0, 76.0), 1)
            avg_time = round(rng.uniform(12.0, 26.0), 1)
            delay_cnt = rng.randint(5, 18)
            rej_rate = round(rng.uniform(3.5, 9.5), 2)
            fulfill_rate = round(rng.uniform(74.0, 88.0), 1)
            status = "Watchlist" if rng.random() < 0.45 else "Active"
        elif roll < 0.35:
            reliability = round(rng.uniform(94.0, 99.5), 1)
            avg_time = round(rng.uniform(3.0, 7.0), 1)
            delay_cnt = rng.randint(0, 2)
            rej_rate = round(rng.uniform(0.2, 1.2), 2)
            fulfill_rate = round(rng.uniform(96.0, 99.8), 1)
            status = "Active"
        else:
            reliability = round(rng.uniform(82.0, 94.0), 1)
            avg_time = round(rng.uniform(6.0, 14.0), 1)
            delay_cnt = rng.randint(1, 5)
            rej_rate = round(rng.uniform(1.0, 3.2), 2)
            fulfill_rate = round(rng.uniform(89.0, 96.5), 1)
            status = "Active"

        sup = Supplier(
            supplier_code=f"SUP-{idx:04d}",
            supplier_name=f"{mat.name.split()[0]} {tier.replace(' ', '')} Partner {idx}",
            company_name=f"{country[:2].upper()} {category.split()[0]} Corp #{idx}",
            tier=tier,
            industry=industry,
            supplier_category=category,
            material_supplied=mat.name,
            country=country,
            state=state,
            city=city,
            contact_email=f"supply{idx}@partner{idx}.demo",
            contact_number=f"+1-555-{1000 + idx:04d}",
            delivery_reliability=reliability,
            avg_delivery_time=avg_time,
            historical_delay_count=delay_cnt,
            order_volume=rng.randint(120, 4500),
            quality_rejection_rate=rej_rate,
            order_fulfillment_rate=fulfill_rate,
            unit_cost_index=round(rng.uniform(85.0, 130.0), 2),
            available_capacity_pct=round(rng.uniform(25.0, 92.0), 1),
            supplier_status=status,
            data_source="synthetic",
            notes="Synthetic demonstration supplier record.",
        )
        db.add(sup)
        suppliers.append(sup)
    db.flush()

    # Link supplier_materials
    for idx, sup in enumerate(suppliers):
        primary_mat = materials[idx % len(materials)]
        db.add(
            SupplierMaterial(
                supplier_id=sup.id,
                material_id=primary_mat.id,
                lead_time_days=sup.avg_delivery_time,
                unit_price=sup.unit_cost_index,
                is_primary=True,
            )
        )

    # 3. Create ~500 multi-tier supplier relationships (Raw Material -> Tier 3 -> Tier 2 -> Tier 1 -> Manufacturer)
    by_tier = {t: [s for s in suppliers if s.tier == t] for t in TIERS}
    edge_pairs = set()

    def add_rel(src: Supplier, dst: Supplier, rel_type: str, single_src: bool = False):
        if src.id == dst.id or (src.id, dst.id) in edge_pairs:
            return
        edge_pairs.add((src.id, dst.id))
        db.add(
            SupplierRelationship(
                source_supplier_id=src.id,
                target_supplier_id=dst.id,
                relationship_type=rel_type,
                material_category=src.supplier_category,
                dependency_strength=round(rng.uniform(0.4, 0.98), 2),
                is_single_source=single_src,
                lead_time_days=src.avg_delivery_time,
                data_source="synthetic",
            )
        )

    # Create critical upstream hubs (common upstream suppliers)
    hub_raw = by_tier["Raw Material"][:6]
    hub_t3 = by_tier["Tier 3"][:8]
    hub_t2 = by_tier["Tier 2"][:10]

    for t1 in by_tier["Tier 1"]:
        mfg = rng.choice(by_tier["Manufacturer"])
        add_rel(t1, mfg, "supplies_to", single_src=(rng.random() < 0.2))

    for t2 in by_tier["Tier 2"]:
        targets = rng.sample(by_tier["Tier 1"], k=rng.randint(1, 3))
        for t1 in targets:
            add_rel(t2, t1, "sub_component")

    for t3 in by_tier["Tier 3"]:
        targets = rng.sample(by_tier["Tier 2"], k=rng.randint(1, 2))
        for t2 in targets:
            add_rel(t3, t2, "sub_component")

    for raw in by_tier["Raw Material"]:
        targets = rng.sample(by_tier["Tier 3"], k=rng.randint(1, 3))
        for t3 in targets:
            add_rel(raw, t3, "raw_material")

    # Add extra hub fan-out to reach ~500 relationships
    for hub in hub_raw:
        for t3 in rng.sample(by_tier["Tier 3"], k=min(8, len(by_tier["Tier 3"]))):
            add_rel(hub, t3, "raw_material", single_src=(rng.random() < 0.35))
    for hub in hub_t3:
        for t2 in rng.sample(by_tier["Tier 2"], k=min(7, len(by_tier["Tier 2"]))):
            add_rel(hub, t2, "sub_component", single_src=(rng.random() < 0.3))
    for hub in hub_t2:
        for t1 in rng.sample(by_tier["Tier 1"], k=min(6, len(by_tier["Tier 1"]))):
            add_rel(hub, t1, "supplies_to", single_src=(rng.random() < 0.25))

    while len(edge_pairs) < 500:
        src = rng.choice(by_tier["Tier 2"] + by_tier["Tier 3"] + by_tier["Raw Material"])
        dst = rng.choice(by_tier["Tier 1"] + by_tier["Tier 2"])
        add_rel(src, dst, "supplies_to")

    # 4. Create 1,000 purchase orders and 1,500 deliveries over the last 12 months
    today = date.today()
    pos: List[PurchaseOrder] = []
    for i in range(1, 1001):
        sup = rng.choice(suppliers)
        order_dt = today - timedelta(days=rng.randint(5, 360))
        exp_dt = order_dt + timedelta(days=int(max(2, sup.avg_delivery_time)))
        qty = rng.randint(50, 1200)
        po = PurchaseOrder(
            po_number=f"PO-2026-{i:05d}",
            supplier_id=sup.id,
            quantity=qty,
            total_amount=round(qty * (sup.unit_cost_index or 100.0), 2),
            order_date=order_dt,
            expected_delivery_date=exp_dt,
            status="Completed" if exp_dt < today else "In Transit",
            data_source="synthetic",
        )
        db.add(po)
        pos.append(po)
    db.flush()

    for i in range(1, 1501):
        po = pos[(i - 1) % len(pos)]
        sup = next(s for s in suppliers if s.id == po.supplier_id)
        sched = po.expected_delivery_date
        is_delayed = rng.random() > (sup.delivery_reliability / 100.0)
        if is_delayed:
            if rng.random() < 0.14:
                status = "Failed"
                delay = float(rng.randint(7, 21))
                actual = None
                fulfilled = 0
            else:
                status = "Delayed"
                delay = float(rng.randint(2, 14))
                actual = sched + timedelta(days=int(delay))
                fulfilled = int(po.quantity * rng.uniform(0.8, 1.0))
        else:
            status = "On-Time"
            delay = 0.0
            actual = sched
            fulfilled = po.quantity

        rejected = int(fulfilled * (sup.quality_rejection_rate / 100.0)) if fulfilled > 0 else 0
        db.add(
            Delivery(
                delivery_code=f"DEL-{i:05d}",
                supplier_id=sup.id,
                purchase_order_id=po.id,
                scheduled_date=sched,
                actual_date=actual,
                delay_days=delay,
                status=status,
                fulfilled_quantity=fulfilled,
                ordered_quantity=po.quantity,
                rejected_quantity=rejected,
                data_source="synthetic",
            )
        )

    # 5. Create 100 historical disruption records (correlated with risky suppliers so ML learns real signal)
    risky_pool = [s for s in suppliers if s.delivery_reliability < 82.0 or s.historical_delay_count >= 5]
    other_pool = [s for s in suppliers if s not in risky_pool]
    for i in range(1, 101):
        sup = rng.choice(risky_pool) if (rng.random() < 0.78 and risky_pool) else rng.choice(other_pool)
        start_dt = today - timedelta(days=rng.randint(10, 350))
        dur = rng.randint(2, 24)
        sev = rng.choices(["Low", "Medium", "High", "Critical"], weights=[15, 35, 32, 18])[0]
        imp = {"Low": 25.0, "Medium": 50.0, "High": 75.0, "Critical": 92.0}[sev]
        db.add(
            Disruption(
                supplier_id=sup.id,
                disruption_type=rng.choice(DISRUPTION_TYPES),
                severity=sev,
                impact_score=imp,
                start_date=start_dt,
                end_date=start_dt + timedelta(days=dur),
                duration_days=dur,
                resolved=True,
                description=f"Synthetic historical disruption event #{i} affecting {sup.material_supplied}.",
                data_source="synthetic",
            )
        )

    db.commit()

    # 6. Calculate risk scores, train ML model, and generate predictions & alerts
    recalculate_all_risk_scores(db, generate_alerts=True)
    eval_report = train_and_evaluate(db, model_type="RandomForest")
    generate_predictions(db)

    return {
        "seeded": True,
        "suppliers": len(suppliers),
        "materials": len(materials),
        "relationships": len(edge_pairs),
        "purchase_orders": len(pos),
        "deliveries": 1500,
        "disruptions": 100,
        "ml_status": eval_report.get("status"),
    }
