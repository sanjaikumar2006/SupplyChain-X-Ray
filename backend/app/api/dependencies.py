from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database.session import get_db
from app.graph.network_analyzer import SupplyChainGraphAnalyzer
from app.models.user import User

router = APIRouter(prefix="/dependencies", tags=["Dependencies"])


@router.get("/network")
def get_dependency_network(
    tier: Optional[str] = None,
    material_category: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    analyzer = SupplyChainGraphAnalyzer(db, tier_filter=tier, material_category=material_category)
    return analyzer.get_network_payload()


@router.get("/critical")
def get_critical_dependencies(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    analyzer = SupplyChainGraphAnalyzer(db)
    return {
        "critical_suppliers": analyzer.get_critical_suppliers(limit=limit),
        "summary": analyzer.get_network_payload()["summary"],
    }


@router.get("/shortest-path")
def get_shortest_path(
    source_id: int,
    target_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    analyzer = SupplyChainGraphAnalyzer(db)
    return analyzer.shortest_path(source_id=source_id, target_id=target_id)


@router.get("/{supplier_id}")
def get_supplier_dependencies(
    supplier_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    analyzer = SupplyChainGraphAnalyzer(db)
    return analyzer.get_supplier_dependencies(supplier_id)
