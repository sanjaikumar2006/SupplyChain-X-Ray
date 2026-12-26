import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sqlalchemy.orm import Session

try:
    from xgboost import XGBClassifier
    HAS_XGBOOST = True
except Exception:
    HAS_XGBOOST = False

from app.core.config import settings
from app.graph.network_analyzer import SupplyChainGraphAnalyzer
from app.models.intelligence import Alert, MLPrediction
from app.models.material import Material, SupplierMaterial
from app.models.operations import Delivery, Disruption
from app.models.supplier import Supplier


FEATURE_COLUMNS = [
    "delivery_reliability",
    "avg_delivery_time",
    "historical_delay_count",
    "order_volume",
    "quality_rejection_rate",
    "order_fulfillment_rate",
    "delivery_delay_frequency",
    "avg_delay_days",
    "dependency_degree",
    "geographic_concentration",
    "material_criticality",
]


def _classify_probability(prob: float) -> str:
    if prob >= 0.75:
        return "Critical Risk"
    if prob >= 0.50:
        return "High Risk"
    if prob >= 0.25:
        return "Medium Risk"
    return "Low Risk"


def build_feature_dataframe(db: Session) -> Tuple[pd.DataFrame, pd.Series, List[int]]:
    """
    Constructs leakage-free feature matrix X and binary target y from database records.
    Target y = 1 if supplier has >= 1 recorded Disruption, else 0.
    Disruption counts/severity are strictly excluded from X to prevent data leakage.
    """
    suppliers = db.query(Supplier).all()
    if not suppliers:
        return pd.DataFrame(columns=FEATURE_COLUMNS), pd.Series(dtype=int), []

    country_counts = Counter(s.country for s in suppliers)
    total_sup = max(len(suppliers), 1)

    # Delivery stats per supplier
    deliveries = db.query(Delivery).all()
    deliv_stats: Dict[int, Dict[str, float]] = {}
    for d in deliveries:
        st = deliv_stats.setdefault(d.supplier_id, {"total": 0, "delayed_or_failed": 0, "delay_sum": 0.0})
        st["total"] += 1
        if d.status in ("Delayed", "Failed"):
            st["delayed_or_failed"] += 1
        st["delay_sum"] += max(0.0, d.delay_days)

    # Graph degree
    analyzer = SupplyChainGraphAnalyzer(db)
    metrics = analyzer.compute_metrics()
    in_deg = metrics["in_degree"]
    out_deg = metrics["out_degree"]

    # Material criticality
    materials_by_id = {m.id: m for m in db.query(Material).all()}
    mat_crit_map: Dict[int, float] = {}
    for sm in db.query(SupplierMaterial).all():
        m = materials_by_id.get(sm.material_id)
        if m:
            mat_crit_map[sm.supplier_id] = max(mat_crit_map.get(sm.supplier_id, 0.0), m.criticality_score)

    # Target: has historical disruption
    disrupted_ids = {d.supplier_id for d in db.query(Disruption).all()}

    rows = []
    targets = []
    supplier_ids = []
    for s in suppliers:
        ds = deliv_stats.get(s.id, {"total": 0, "delayed_or_failed": 0, "delay_sum": 0.0})
        delay_freq = (ds["delayed_or_failed"] / ds["total"]) if ds["total"] > 0 else np.nan
        avg_delay = (ds["delay_sum"] / ds["total"]) if ds["total"] > 0 else np.nan
        dep_deg = in_deg.get(s.id, 0) + out_deg.get(s.id, 0)
        geo_conc = (country_counts[s.country] / total_sup) * 100.0
        mat_crit = mat_crit_map.get(s.id, np.nan)

        rows.append(
            {
                "delivery_reliability": s.delivery_reliability,
                "avg_delivery_time": s.avg_delivery_time,
                "historical_delay_count": s.historical_delay_count,
                "order_volume": s.order_volume,
                "quality_rejection_rate": s.quality_rejection_rate,
                "order_fulfillment_rate": s.order_fulfillment_rate,
                "delivery_delay_frequency": delay_freq,
                "avg_delay_days": avg_delay,
                "dependency_degree": dep_deg,
                "geographic_concentration": geo_conc,
                "material_criticality": mat_crit,
            }
        )
        targets.append(1 if s.id in disrupted_ids else 0)
        supplier_ids.append(s.id)

    df = pd.DataFrame(rows, columns=FEATURE_COLUMNS)
    y = pd.Series(targets, name="had_disruption", dtype=int)
    return df, y, supplier_ids


def _model_paths() -> Tuple[Path, Path]:
    model_path = settings.ml_models_dir / "disruption_model.joblib"
    eval_path = settings.ml_models_dir / "model_evaluation.json"
    return model_path, eval_path


class ImputedClassifier:
    """Wraps SimpleImputer + classifier to avoid sklearn 1.6 Pipeline tag incompatibility with XGBoost 2.1."""

    def __init__(self, clf: Any):
        self.imputer = SimpleImputer(strategy="median")
        self.clf = clf

    def fit(self, X: Any, y: Any) -> "ImputedClassifier":
        X_imp = self.imputer.fit_transform(X)
        self.clf.fit(X_imp, y)
        return self

    def predict(self, X: Any) -> np.ndarray:
        return self.clf.predict(self.imputer.transform(X))

    def predict_proba(self, X: Any) -> np.ndarray:
        return self.clf.predict_proba(self.imputer.transform(X))


def train_and_evaluate(db: Session, model_type: str = "RandomForest") -> Dict[str, Any]:
    X, y, _ = build_feature_dataframe(db)
    model_path, eval_path = _model_paths()

    n_samples = len(X)
    class_counts = y.value_counts().to_dict()

    if n_samples < 20 or len(class_counts) < 2 or min(class_counts.values()) < 4:
        eval_report = {
            "status": "insufficient_data",
            "is_baseline_fallback": True,
            "model_name": "RuleBasedBaseline",
            "message": (
                f"Insufficient labelled training data (samples={n_samples}, classes={class_counts}). "
                "Using rule-based baseline until at least 20 suppliers with >=4 positive and >=4 negative disruption labels exist."
            ),
            "sample_count": n_samples,
            "class_distribution": {str(k): int(v) for k, v in class_counts.items()},
            "trained_at": datetime.now(timezone.utc).isoformat(),
        }
        eval_path.write_text(json.dumps(eval_report, indent=2))
        return eval_report

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=42, stratify=y
    )

    def build_pipeline(m_type: str) -> ImputedClassifier:
        if m_type == "XGBoost" and HAS_XGBOOST:
            clf = XGBClassifier(
                n_estimators=120,
                max_depth=4,
                learning_rate=0.08,
                subsample=0.85,
                colsample_bytree=0.85,
                random_state=42,
                eval_metric="logloss",
            )
        else:
            clf = RandomForestClassifier(
                n_estimators=150,
                max_depth=7,
                min_samples_leaf=3,
                class_weight="balanced",
                random_state=42,
            )
        return ImputedClassifier(clf)

    chosen_name = "XGBoost" if (model_type == "XGBoost" and HAS_XGBOOST) else "RandomForest"
    pipeline = build_pipeline(chosen_name)
    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    y_prob = pipeline.predict_proba(X_test)[:, 1]

    acc = float(accuracy_score(y_test, y_pred))
    prec = float(precision_score(y_test, y_pred, zero_division=0))
    rec = float(recall_score(y_test, y_pred, zero_division=0))
    f1 = float(f1_score(y_test, y_pred, zero_division=0))
    try:
        roc = float(roc_auc_score(y_test, y_prob))
    except Exception:
        roc = 0.5
    cm = confusion_matrix(y_test, y_pred).tolist()

    # Cross-validation on training set
    n_splits = min(5, int(min(y_train.value_counts())))
    cv_scores = []
    if n_splits >= 2:
        cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
        for tr_idx, va_idx in cv.split(X_train, y_train):
            cv_model = build_pipeline(chosen_name)
            cv_model.fit(X_train.iloc[tr_idx], y_train.iloc[tr_idx])
            cv_pred = cv_model.predict(X_train.iloc[va_idx])
            cv_scores.append(round(float(f1_score(y_train.iloc[va_idx], cv_pred, zero_division=0)), 4))

    # Optional comparison model
    comparison: Dict[str, Any] = {}
    alt_name = "XGBoost" if chosen_name == "RandomForest" and HAS_XGBOOST else "RandomForest"
    if alt_name != chosen_name:
        alt_pipe = build_pipeline(alt_name)
        alt_pipe.fit(X_train, y_train)
        alt_pred = alt_pipe.predict(X_test)
        alt_prob = alt_pipe.predict_proba(X_test)[:, 1]
        comparison[alt_name] = {
            "accuracy": round(float(accuracy_score(y_test, alt_pred)), 4),
            "precision": round(float(precision_score(y_test, alt_pred, zero_division=0)), 4),
            "recall": round(float(recall_score(y_test, alt_pred, zero_division=0)), 4),
            "f1_score": round(float(f1_score(y_test, alt_pred, zero_division=0)), 4),
            "roc_auc": round(float(roc_auc_score(y_test, alt_prob)), 4),
        }

    # Feature importances
    clf_step = pipeline.clf
    importances = getattr(clf_step, "feature_importances_", np.zeros(len(FEATURE_COLUMNS)))
    feat_imp = [
        {"feature": col, "importance": round(float(imp), 4)}
        for col, imp in sorted(zip(FEATURE_COLUMNS, importances), key=lambda x: x[1], reverse=True)
    ]

    # Refit on full data for production inference after honest evaluation
    final_pipeline = build_pipeline(chosen_name)
    final_pipeline.fit(X, y)
    joblib.dump({"pipeline": final_pipeline, "model_name": chosen_name, "features": FEATURE_COLUMNS}, model_path)

    eval_report = {
        "status": "trained",
        "is_baseline_fallback": False,
        "model_name": chosen_name,
        "sample_count": n_samples,
        "train_count": int(len(X_train)),
        "test_count": int(len(X_test)),
        "class_distribution": {str(k): int(v) for k, v in class_counts.items()},
        "metrics": {
            "accuracy": round(acc, 4),
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1_score": round(f1, 4),
            "roc_auc": round(roc, 4),
        },
        "confusion_matrix": cm,
        "cv_f1_scores": cv_scores,
        "cv_f1_mean": round(float(np.mean(cv_scores)), 4) if cv_scores else None,
        "feature_importances": feat_imp,
        "model_comparison": comparison,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    eval_path.write_text(json.dumps(eval_report, indent=2))
    return eval_report


def get_evaluation_report() -> Dict[str, Any]:
    _, eval_path = _model_paths()
    if eval_path.exists():
        return json.loads(eval_path.read_text())
    return {
        "status": "not_trained",
        "is_baseline_fallback": True,
        "model_name": "None",
        "message": "No ML model has been trained yet. Run training to evaluate on current database records.",
    }


def generate_predictions(db: Session, supplier_ids_filter: Optional[List[int]] = None) -> List[Dict[str, Any]]:
    X, _, supplier_ids = build_feature_dataframe(db)
    if len(X) == 0:
        return []

    model_path, _ = _model_paths()
    is_baseline = False
    model_name = "RuleBasedBaseline"
    probs: np.ndarray
    top_features_global: List[Dict[str, Any]] = []

    if model_path.exists():
        bundle = joblib.load(model_path)
        pipeline = bundle["pipeline"]
        model_name = bundle["model_name"]
        probs = pipeline.predict_proba(X)[:, 1]
        clf_step = pipeline.clf
        importances = getattr(clf_step, "feature_importances_", np.zeros(len(FEATURE_COLUMNS)))
        top_features_global = [
            {"feature": col, "importance": round(float(imp), 4)}
            for col, imp in sorted(zip(FEATURE_COLUMNS, importances), key=lambda x: x[1], reverse=True)[:5]
        ]
    else:
        is_baseline = True
        # Transparent rule-based baseline probability when no model is trained
        rel_gap = (100.0 - X["delivery_reliability"].fillna(90.0)) / 100.0
        delay_norm = np.minimum(1.0, X["historical_delay_count"].fillna(0) / 10.0)
        rej_norm = np.minimum(1.0, X["quality_rejection_rate"].fillna(1.5) / 10.0)
        probs = np.clip(0.5 * rel_gap + 0.3 * delay_norm + 0.2 * rej_norm, 0.02, 0.98)
        top_features_global = [
            {"feature": "delivery_reliability", "importance": 0.5},
            {"feature": "historical_delay_count", "importance": 0.3},
            {"feature": "quality_rejection_rate", "importance": 0.2},
        ]

    suppliers_by_id = {s.id: s for s in db.query(Supplier).all()}
    now = datetime.now(timezone.utc)
    results = []

    for idx, sid in enumerate(supplier_ids):
        if supplier_ids_filter and sid not in supplier_ids_filter:
            continue
        prob = round(float(probs[idx]), 4)
        risk_cat = _classify_probability(prob)
        confidence = round(float(max(prob, 1.0 - prob)), 4)

        row = X.iloc[idx]
        contrib = [
            {
                "feature": f["feature"],
                "importance": f["importance"],
                "value": None if pd.isna(row[f["feature"]]) else round(float(row[f["feature"]]), 3),
            }
            for f in top_features_global
        ]

        pred_record = MLPrediction(
            supplier_id=sid,
            model_name=model_name,
            disruption_probability=prob,
            predicted_risk_category=risk_cat,
            confidence=confidence,
            contributing_features=contrib,
            is_baseline_fallback=is_baseline,
            predicted_at=now,
        )
        db.add(pred_record)

        s = suppliers_by_id.get(sid)
        if s and prob >= 0.75:
            existing = (
                db.query(Alert)
                .filter(Alert.supplier_id == sid, Alert.is_resolved == False, Alert.alert_type == "ML_DISRUPTION_WARNING")
                .first()
            )
            if not existing:
                db.add(
                    Alert(
                        supplier_id=sid,
                        alert_type="ML_DISRUPTION_WARNING",
                        severity="Critical",
                        title=f"High Disruption Probability: {s.supplier_name}",
                        message=f"{model_name} predicts {prob*100:.1f}% disruption probability.",
                    )
                )

        results.append(
            {
                "supplier_id": sid,
                "supplier_name": s.supplier_name if s else f"Supplier {sid}",
                "supplier_code": s.supplier_code if s else "",
                "model_name": model_name,
                "disruption_probability": prob,
                "predicted_risk_category": risk_cat,
                "confidence": confidence,
                "contributing_features": contrib,
                "is_baseline_fallback": is_baseline,
                "predicted_at": now.isoformat(),
            }
        )

    db.commit()
    results.sort(key=lambda x: x["disruption_probability"], reverse=True)
    return results
