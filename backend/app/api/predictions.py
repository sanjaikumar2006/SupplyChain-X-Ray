from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, log_audit
from app.database.session import get_db
from app.ml.disruption_predictor import generate_predictions, get_evaluation_report, train_and_evaluate
from app.models.intelligence import MLPrediction
from app.models.supplier import Supplier
from app.models.user import User

router = APIRouter(prefix="/predictions", tags=["ML Disruption Prediction"])


class TrainRequest(BaseModel):
    model_type: str = "RandomForest"  # RandomForest | XGBoost


class PredictRequest(BaseModel):
    supplier_ids: Optional[List[int]] = None


@router.post("/train")
def train_model(
    payload: TrainRequest = TrainRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = train_and_evaluate(db, model_type=payload.model_type)
    log_audit(db, current_user.id, "ML_TRAIN", "ml_model", payload.model_type, f"Status: {report.get('status')}")
    return report


@router.post("/predict")
def run_predictions(
    payload: PredictRequest = PredictRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    results = generate_predictions(db, supplier_ids_filter=payload.supplier_ids)
    log_audit(db, current_user.id, "ML_PREDICT", "ml_predictions", None, f"Generated {len(results)} predictions")
    return {"count": len(results), "predictions": results}


@router.get("/history")
def get_prediction_history(
    limit: int = Query(250, ge=1, le=500),
    latest_only: bool = True,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    suppliers_by_id = {s.id: s for s in db.query(Supplier).all()}
    rows = db.query(MLPrediction).order_by(MLPrediction.predicted_at.desc()).all()

    out = []
    seen = set()
    for r in rows:
        if latest_only and r.supplier_id in seen:
            continue
        seen.add(r.supplier_id)
        s = suppliers_by_id.get(r.supplier_id)
        out.append(
            {
                "id": r.id,
                "supplier_id": r.supplier_id,
                "supplier_code": s.supplier_code if s else "",
                "supplier_name": s.supplier_name if s else f"Supplier {r.supplier_id}",
                "country": s.country if s else "",
                "tier": s.tier if s else "",
                "data_source": s.data_source if s else "unknown",
                "model_name": r.model_name,
                "disruption_probability": r.disruption_probability,
                "predicted_risk_category": r.predicted_risk_category,
                "confidence": r.confidence,
                "contributing_features": r.contributing_features or [],
                "is_baseline_fallback": r.is_baseline_fallback,
                "predicted_at": r.predicted_at.isoformat(),
            }
        )
        if len(out) >= limit:
            break

    out.sort(key=lambda x: x["disruption_probability"], reverse=True)
    return out


@router.get("/evaluation")
def get_model_evaluation(_: User = Depends(get_current_user)):
    return get_evaluation_report()
