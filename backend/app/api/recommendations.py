from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.services.recommendation_engine import recommend_alternatives

router = APIRouter(prefix="/recommendations", tags=["Alternative Suppliers"])


@router.get("/{supplier_id}")
def get_recommendations(
    supplier_id: int,
    limit: int = Query(8, ge=1, le=25),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    result = recommend_alternatives(db, target_supplier_id=supplier_id, limit=limit)
    if not result["found"]:
        raise HTTPException(status_code=404, detail="Target supplier not found")
    return result
