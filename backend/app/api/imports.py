import io
import json
from datetime import datetime
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, log_audit
from app.database.session import get_db
from app.models.material import Material
from app.models.operations import Delivery, Disruption, PurchaseOrder
from app.models.relationship import SupplierRelationship
from app.models.supplier import Supplier
from app.models.user import User
from app.services.risk_engine import recalculate_all_risk_scores

router = APIRouter(prefix="/import", tags=["Data Import"])

TEMPLATES = {
    "suppliers": [
        "supplier_code", "supplier_name", "company_name", "tier", "industry",
        "supplier_category", "material_supplied", "country", "state", "city",
        "contact_email", "contact_number", "delivery_reliability", "avg_delivery_time",
        "historical_delay_count", "order_volume", "supplier_status",
    ],
    "deliveries": [
        "delivery_code", "supplier_code", "scheduled_date", "actual_date",
        "delay_days", "status", "ordered_quantity", "fulfilled_quantity", "rejected_quantity",
    ],
    "relationships": [
        "source_supplier_code", "target_supplier_code", "relationship_type",
        "material_category", "dependency_strength", "is_single_source",
    ],
    "purchase_orders": [
        "po_number", "supplier_code", "quantity", "total_amount", "order_date",
        "expected_delivery_date", "status",
    ],
    "materials": [
        "material_code", "name", "category", "criticality_score", "unit",
    ],
    "disruptions": [
        "supplier_code", "disruption_type", "severity", "impact_score",
        "start_date", "duration_days", "resolved", "description",
    ],
}

SAMPLE_ROWS = {
    "suppliers": [
        "SUP-IMP-001", "Precision Alloy Works", "Precision Alloy Corp", "Tier 1", "Automotive",
        "Precision Metals", "Aerospace Aluminum Alloy", "Germany", "Bavaria", "Munich",
        "ops@precisionalloy.example", "+49-89-555010", "94.5", "6.5", "1", "850", "Active",
    ],
    "deliveries": [
        "DEL-IMP-001", "SUP-0001", "2026-10-01", "2026-10-01", "0", "On-Time", "500", "500", "2",
    ],
    "relationships": [
        "SUP-0005", "SUP-0001", "supplies_to", "Semiconductors & ICs", "0.85", "true",
    ],
    "purchase_orders": [
        "PO-IMP-001", "SUP-0001", "400", "42000", "2026-09-15", "2026-09-25", "Completed",
    ],
    "materials": [
        "MAT-IMP-001", "High-Purity Silicon Wafer", "Semiconductors & ICs", "88.0", "wafers",
    ],
    "disruptions": [
        "SUP-0001", "Logistics Delay", "High", "72.0", "2026-08-10", "5", "true", "Port congestion delay",
    ],
}


def _read_upload_to_df(file: UploadFile) -> pd.DataFrame:
    filename = (file.filename or "").lower()
    raw = file.file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    try:
        if filename.endswith(".csv"):
            return pd.read_csv(io.BytesIO(raw))
        elif filename.endswith((".xlsx", ".xls")):
            return pd.read_excel(io.BytesIO(raw))
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format. Upload .csv, .xlsx, or .xls")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse file: {exc}")


def _apply_column_mapping(df: pd.DataFrame, column_mapping_json: Optional[str]) -> pd.DataFrame:
    if not column_mapping_json:
        return df
    try:
        mapping = json.loads(column_mapping_json)
        if isinstance(mapping, dict):
            # mapping: {target_field: source_col} -> invert to rename source_col -> target_field
            rename_map = {v: k for k, v in mapping.items() if v and v in df.columns}
            return df.rename(columns=rename_map)
    except Exception:
        pass
    return df


@router.get("/templates/{dataset_type}")
def download_template(dataset_type: str):
    if dataset_type not in TEMPLATES:
        raise HTTPException(status_code=404, detail=f"Unknown template type: {dataset_type}")
    cols = TEMPLATES[dataset_type]
    row = SAMPLE_ROWS[dataset_type]
    df = pd.DataFrame([row], columns=cols)
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={dataset_type}_template.csv"},
    )


@router.post("/preview")
def preview_file(
    file: UploadFile = File(...),
    _: User = Depends(get_current_user),
):
    df = _read_upload_to_df(file)
    missing_summary = {str(col): int(df[col].isna().sum()) for col in df.columns}
    duplicate_rows = int(df.duplicated().sum())
    preview_rows = df.head(10).fillna("").to_dict(orient="records")
    return {
        "filename": file.filename,
        "total_rows": int(len(df)),
        "columns": [str(c) for c in df.columns],
        "missing_values": missing_summary,
        "duplicate_rows": duplicate_rows,
        "preview": preview_rows,
    }


@router.post("/suppliers")
def import_suppliers(
    file: UploadFile = File(...),
    column_mapping: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    df = _apply_column_mapping(_read_upload_to_df(file), column_mapping)
    required = ["supplier_code", "supplier_name", "company_name", "industry", "supplier_category", "material_supplied", "country"]
    missing_cols = [c for c in required if c not in df.columns]
    if missing_cols:
        raise HTTPException(status_code=400, detail=f"Missing required columns: {missing_cols}")

    existing_codes = {s.supplier_code for s in db.query(Supplier.supplier_code).all()}
    seen_in_file = set()
    inserted = 0
    errors: List[Dict[str, Any]] = []

    for idx, row in df.iterrows():
        row_num = int(idx) + 2
        code = str(row.get("supplier_code", "")).strip()
        if not code or code == "nan":
            errors.append({"row": row_num, "reason": "Missing supplier_code"})
            continue
        if code in existing_codes or code in seen_in_file:
            errors.append({"row": row_num, "supplier_code": code, "reason": "Duplicate supplier_code"})
            continue

        try:
            name = str(row.get("supplier_name", "")).strip()
            comp = str(row.get("company_name", "")).strip()
            ind = str(row.get("industry", "")).strip()
            cat = str(row.get("supplier_category", "")).strip()
            mat = str(row.get("material_supplied", "")).strip()
            country = str(row.get("country", "")).strip()
            if any(not v or v == "nan" for v in [name, comp, ind, cat, mat, country]):
                errors.append({"row": row_num, "supplier_code": code, "reason": "Missing required text field"})
                continue

            sup = Supplier(
                supplier_code=code,
                supplier_name=name,
                company_name=comp,
                tier=str(row.get("tier", "Tier 1")) if pd.notna(row.get("tier")) else "Tier 1",
                industry=ind,
                supplier_category=cat,
                material_supplied=mat,
                country=country,
                state=str(row.get("state", "")) if pd.notna(row.get("state")) else "",
                city=str(row.get("city", "")) if pd.notna(row.get("city")) else "",
                contact_email=str(row.get("contact_email", "")) if pd.notna(row.get("contact_email")) else "",
                contact_number=str(row.get("contact_number", "")) if pd.notna(row.get("contact_number")) else "",
                delivery_reliability=float(row["delivery_reliability"]) if pd.notna(row.get("delivery_reliability")) else 90.0,
                avg_delivery_time=float(row["avg_delivery_time"]) if pd.notna(row.get("avg_delivery_time")) else 7.0,
                historical_delay_count=int(row["historical_delay_count"]) if pd.notna(row.get("historical_delay_count")) else 0,
                order_volume=int(row["order_volume"]) if pd.notna(row.get("order_volume")) else 0,
                supplier_status=str(row.get("supplier_status", "Active")) if pd.notna(row.get("supplier_status")) else "Active",
                data_source="imported",
            )
            db.add(sup)
            seen_in_file.add(code)
            inserted += 1
        except Exception as exc:
            errors.append({"row": row_num, "supplier_code": code, "reason": str(exc)})

    db.commit()
    if inserted > 0:
        recalculate_all_risk_scores(db, generate_alerts=True)

    log_audit(db, current_user.id, "IMPORT_SUPPLIERS", "suppliers", None, f"Inserted {inserted}, errors {len(errors)}")
    return {
        "dataset": "suppliers",
        "total_rows": int(len(df)),
        "inserted_count": inserted,
        "error_count": len(errors),
        "errors": errors[:100],
    }


@router.post("/deliveries")
def import_deliveries(
    file: UploadFile = File(...),
    column_mapping: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    df = _apply_column_mapping(_read_upload_to_df(file), column_mapping)
    required = ["delivery_code", "supplier_code", "scheduled_date", "status"]
    missing_cols = [c for c in required if c not in df.columns]
    if missing_cols:
        raise HTTPException(status_code=400, detail=f"Missing required columns: {missing_cols}")

    sup_by_code = {s.supplier_code: s.id for s in db.query(Supplier).all()}
    existing_codes = {d.delivery_code for d in db.query(Delivery.delivery_code).all()}
    inserted = 0
    errors: List[Dict[str, Any]] = []

    for idx, row in df.iterrows():
        row_num = int(idx) + 2
        d_code = str(row.get("delivery_code", "")).strip()
        s_code = str(row.get("supplier_code", "")).strip()
        if not d_code or d_code == "nan":
            errors.append({"row": row_num, "reason": "Missing delivery_code"})
            continue
        if d_code in existing_codes:
            errors.append({"row": row_num, "delivery_code": d_code, "reason": "Duplicate delivery_code"})
            continue
        if s_code not in sup_by_code:
            errors.append({"row": row_num, "delivery_code": d_code, "reason": f"Unknown supplier_code '{s_code}'"})
            continue

        try:
            sched = pd.to_datetime(row["scheduled_date"]).date()
            actual = pd.to_datetime(row["actual_date"]).date() if pd.notna(row.get("actual_date")) else None
            db.add(
                Delivery(
                    delivery_code=d_code,
                    supplier_id=sup_by_code[s_code],
                    scheduled_date=sched,
                    actual_date=actual,
                    delay_days=float(row["delay_days"]) if pd.notna(row.get("delay_days")) else 0.0,
                    status=str(row["status"]).strip(),
                    ordered_quantity=int(row["ordered_quantity"]) if pd.notna(row.get("ordered_quantity")) else 0,
                    fulfilled_quantity=int(row["fulfilled_quantity"]) if pd.notna(row.get("fulfilled_quantity")) else 0,
                    rejected_quantity=int(row["rejected_quantity"]) if pd.notna(row.get("rejected_quantity")) else 0,
                    data_source="imported",
                )
            )
            existing_codes.add(d_code)
            inserted += 1
        except Exception as exc:
            errors.append({"row": row_num, "delivery_code": d_code, "reason": str(exc)})

    db.commit()
    log_audit(db, current_user.id, "IMPORT_DELIVERIES", "deliveries", None, f"Inserted {inserted}, errors {len(errors)}")
    return {
        "dataset": "deliveries",
        "total_rows": int(len(df)),
        "inserted_count": inserted,
        "error_count": len(errors),
        "errors": errors[:100],
    }


@router.post("/relationships")
def import_relationships(
    file: UploadFile = File(...),
    column_mapping: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    df = _apply_column_mapping(_read_upload_to_df(file), column_mapping)
    required = ["source_supplier_code", "target_supplier_code"]
    missing_cols = [c for c in required if c not in df.columns]
    if missing_cols:
        raise HTTPException(status_code=400, detail=f"Missing required columns: {missing_cols}")

    sup_by_code = {s.supplier_code: s.id for s in db.query(Supplier).all()}
    existing_pairs = {(r.source_supplier_id, r.target_supplier_id) for r in db.query(SupplierRelationship).all()}
    inserted = 0
    errors: List[Dict[str, Any]] = []

    for idx, row in df.iterrows():
        row_num = int(idx) + 2
        src_code = str(row.get("source_supplier_code", "")).strip()
        dst_code = str(row.get("target_supplier_code", "")).strip()
        if src_code not in sup_by_code or dst_code not in sup_by_code:
            errors.append({"row": row_num, "reason": f"Unknown supplier code(s): {src_code} -> {dst_code}"})
            continue
        src_id, dst_id = sup_by_code[src_code], sup_by_code[dst_code]
        if src_id == dst_id:
            errors.append({"row": row_num, "reason": "Self-loop relationship is not allowed"})
            continue
        if (src_id, dst_id) in existing_pairs:
            errors.append({"row": row_num, "reason": f"Duplicate relationship {src_code} -> {dst_code}"})
            continue

        db.add(
            SupplierRelationship(
                source_supplier_id=src_id,
                target_supplier_id=dst_id,
                relationship_type=str(row.get("relationship_type", "supplies_to")) if pd.notna(row.get("relationship_type")) else "supplies_to",
                material_category=str(row.get("material_category", "General")) if pd.notna(row.get("material_category")) else "General",
                dependency_strength=float(row["dependency_strength"]) if pd.notna(row.get("dependency_strength")) else 0.5,
                is_single_source=str(row.get("is_single_source", "")).lower() in ("true", "1", "yes"),
                data_source="imported",
            )
        )
        existing_pairs.add((src_id, dst_id))
        inserted += 1

    db.commit()
    if inserted > 0:
        recalculate_all_risk_scores(db, generate_alerts=True)
    log_audit(db, current_user.id, "IMPORT_RELATIONSHIPS", "supplier_relationships", None, f"Inserted {inserted}, errors {len(errors)}")
    return {
        "dataset": "relationships",
        "total_rows": int(len(df)),
        "inserted_count": inserted,
        "error_count": len(errors),
        "errors": errors[:100],
    }


@router.post("/purchase-orders")
def import_purchase_orders(
    file: UploadFile = File(...),
    column_mapping: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    df = _apply_column_mapping(_read_upload_to_df(file), column_mapping)
    required = ["po_number", "supplier_code", "quantity", "order_date", "expected_delivery_date"]
    missing_cols = [c for c in required if c not in df.columns]
    if missing_cols:
        raise HTTPException(status_code=400, detail=f"Missing required columns: {missing_cols}")

    sup_by_code = {s.supplier_code: s.id for s in db.query(Supplier).all()}
    existing_pos = {p.po_number for p in db.query(PurchaseOrder.po_number).all()}
    inserted = 0
    errors: List[Dict[str, Any]] = []

    for idx, row in df.iterrows():
        row_num = int(idx) + 2
        po_num = str(row.get("po_number", "")).strip()
        s_code = str(row.get("supplier_code", "")).strip()
        if not po_num or po_num in existing_pos:
            errors.append({"row": row_num, "reason": f"Invalid or duplicate po_number '{po_num}'"})
            continue
        if s_code not in sup_by_code:
            errors.append({"row": row_num, "reason": f"Unknown supplier_code '{s_code}'"})
            continue
        try:
            db.add(
                PurchaseOrder(
                    po_number=po_num,
                    supplier_id=sup_by_code[s_code],
                    quantity=int(row["quantity"]),
                    total_amount=float(row["total_amount"]) if pd.notna(row.get("total_amount")) else None,
                    order_date=pd.to_datetime(row["order_date"]).date(),
                    expected_delivery_date=pd.to_datetime(row["expected_delivery_date"]).date(),
                    status=str(row.get("status", "Completed")) if pd.notna(row.get("status")) else "Completed",
                    data_source="imported",
                )
            )
            existing_pos.add(po_num)
            inserted += 1
        except Exception as exc:
            errors.append({"row": row_num, "reason": str(exc)})

    db.commit()
    log_audit(db, current_user.id, "IMPORT_POS", "purchase_orders", None, f"Inserted {inserted}, errors {len(errors)}")
    return {"dataset": "purchase_orders", "total_rows": int(len(df)), "inserted_count": inserted, "error_count": len(errors), "errors": errors[:100]}


@router.post("/materials")
def import_materials(
    file: UploadFile = File(...),
    column_mapping: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    df = _apply_column_mapping(_read_upload_to_df(file), column_mapping)
    required = ["material_code", "name", "category"]
    missing_cols = [c for c in required if c not in df.columns]
    if missing_cols:
        raise HTTPException(status_code=400, detail=f"Missing required columns: {missing_cols}")

    existing_codes = {m.material_code for m in db.query(Material.material_code).all()}
    inserted = 0
    errors: List[Dict[str, Any]] = []
    for idx, row in df.iterrows():
        row_num = int(idx) + 2
        m_code = str(row.get("material_code", "")).strip()
        if not m_code or m_code in existing_codes:
            errors.append({"row": row_num, "reason": f"Invalid or duplicate material_code '{m_code}'"})
            continue
        db.add(
            Material(
                material_code=m_code,
                name=str(row["name"]).strip(),
                category=str(row["category"]).strip(),
                criticality_score=float(row["criticality_score"]) if pd.notna(row.get("criticality_score")) else 50.0,
                unit=str(row.get("unit", "units")) if pd.notna(row.get("unit")) else "units",
                data_source="imported",
            )
        )
        existing_codes.add(m_code)
        inserted += 1

    db.commit()
    log_audit(db, current_user.id, "IMPORT_MATERIALS", "materials", None, f"Inserted {inserted}, errors {len(errors)}")
    return {"dataset": "materials", "total_rows": int(len(df)), "inserted_count": inserted, "error_count": len(errors), "errors": errors[:100]}


@router.post("/disruptions")
def import_disruptions(
    file: UploadFile = File(...),
    column_mapping: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    df = _apply_column_mapping(_read_upload_to_df(file), column_mapping)
    required = ["supplier_code", "disruption_type", "severity", "start_date"]
    missing_cols = [c for c in required if c not in df.columns]
    if missing_cols:
        raise HTTPException(status_code=400, detail=f"Missing required columns: {missing_cols}")

    sup_by_code = {s.supplier_code: s.id for s in db.query(Supplier).all()}
    inserted = 0
    errors: List[Dict[str, Any]] = []
    for idx, row in df.iterrows():
        row_num = int(idx) + 2
        s_code = str(row.get("supplier_code", "")).strip()
        if s_code not in sup_by_code:
            errors.append({"row": row_num, "reason": f"Unknown supplier_code '{s_code}'"})
            continue
        try:
            db.add(
                Disruption(
                    supplier_id=sup_by_code[s_code],
                    disruption_type=str(row["disruption_type"]).strip(),
                    severity=str(row["severity"]).strip(),
                    impact_score=float(row["impact_score"]) if pd.notna(row.get("impact_score")) else 50.0,
                    start_date=pd.to_datetime(row["start_date"]).date(),
                    duration_days=int(row["duration_days"]) if pd.notna(row.get("duration_days")) else 1,
                    resolved=str(row.get("resolved", "true")).lower() in ("true", "1", "yes"),
                    description=str(row.get("description", "")) if pd.notna(row.get("description")) else "",
                    data_source="imported",
                )
            )
            inserted += 1
        except Exception as exc:
            errors.append({"row": row_num, "reason": str(exc)})

    db.commit()
    if inserted > 0:
        recalculate_all_risk_scores(db, generate_alerts=True)
    log_audit(db, current_user.id, "IMPORT_DISRUPTIONS", "disruptions", None, f"Inserted {inserted}, errors {len(errors)}")
    return {"dataset": "disruptions", "total_rows": int(len(df)), "inserted_count": inserted, "error_count": len(errors), "errors": errors[:100]}
