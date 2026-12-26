import io
from datetime import datetime, timezone
from typing import Any, Dict, List

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database.session import get_db
from app.graph.network_analyzer import SupplyChainGraphAnalyzer
from app.models.intelligence import MLPrediction, SupplierRiskScore
from app.models.supplier import Supplier
from app.models.user import User

router = APIRouter(prefix="/reports", tags=["Reports & Exports"])


def _build_report_rows(db: Session, report_type: str) -> List[Dict[str, Any]]:
    suppliers = {s.id: s for s in db.query(Supplier).all()}

    if report_type == "risk":
        seen = set()
        rows = []
        for r in db.query(SupplierRiskScore).order_by(SupplierRiskScore.calculated_at.desc()).all():
            if r.supplier_id in seen:
                continue
            seen.add(r.supplier_id)
            s = suppliers.get(r.supplier_id)
            if not s:
                continue
            rows.append(
                {
                    "Supplier Code": s.supplier_code,
                    "Supplier Name": s.supplier_name,
                    "Tier": s.tier,
                    "Country": s.country,
                    "Overall Risk Score": r.overall_score,
                    "Risk Category": r.risk_category,
                    "Delivery Reliability Risk": r.delivery_reliability_score,
                    "Dependency Risk": r.dependency_concentration_score,
                    "Data Source": s.data_source,
                }
            )
        rows.sort(key=lambda x: x["Overall Risk Score"], reverse=True)
        return rows

    if report_type == "performance":
        rows = [
            {
                "Supplier Code": s.supplier_code,
                "Supplier Name": s.supplier_name,
                "Category": s.supplier_category,
                "Country": s.country,
                "Delivery Reliability (%)": s.delivery_reliability,
                "Avg Delivery Time (d)": s.avg_delivery_time,
                "Fulfillment Rate (%)": s.order_fulfillment_rate,
                "Rejection Rate (%)": s.quality_rejection_rate,
                "Data Source": s.data_source,
            }
            for s in suppliers.values()
        ]
        rows.sort(key=lambda x: x["Delivery Reliability (%)"], reverse=True)
        return rows

    if report_type == "dependencies":
        analyzer = SupplyChainGraphAnalyzer(db)
        crit = analyzer.get_critical_suppliers(limit=100)
        return [
            {
                "Supplier Code": n["supplier_code"],
                "Supplier Name": n["supplier_name"],
                "Tier": n["tier"],
                "In-Degree": n["in_degree"],
                "Out-Degree": n["out_degree"],
                "Betweenness": n["betweenness_centrality"],
                "PageRank": n["pagerank"],
                "Single-Source Dependent": "Yes" if n["is_single_source_dependent"] else "No",
                "Dependency Risk Score": n["dependency_risk_score"],
            }
            for n in crit
        ]

    if report_type == "disruptions":
        seen = set()
        rows = []
        for p in db.query(MLPrediction).order_by(MLPrediction.predicted_at.desc()).all():
            if p.supplier_id in seen:
                continue
            seen.add(p.supplier_id)
            s = suppliers.get(p.supplier_id)
            if not s:
                continue
            rows.append(
                {
                    "Supplier Code": s.supplier_code,
                    "Supplier Name": s.supplier_name,
                    "Model": p.model_name,
                    "Disruption Probability (%)": round(p.disruption_probability * 100, 1),
                    "Predicted Category": p.predicted_risk_category,
                    "Confidence (%)": round(p.confidence * 100, 1),
                    "Baseline Fallback": "Yes" if p.is_baseline_fallback else "No",
                }
            )
        rows.sort(key=lambda x: x["Disruption Probability (%)"], reverse=True)
        return rows

    raise HTTPException(status_code=400, detail=f"Unknown report type: {report_type}")


@router.get("/risk")
def get_risk_report(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    rows = _build_report_rows(db, "risk")
    return {"report_type": "risk", "generated_at": datetime.now(timezone.utc).isoformat(), "count": len(rows), "rows": rows}


@router.get("/performance")
def get_performance_report(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    rows = _build_report_rows(db, "performance")
    return {"report_type": "performance", "generated_at": datetime.now(timezone.utc).isoformat(), "count": len(rows), "rows": rows}


@router.get("/dependencies")
def get_dependencies_report(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    rows = _build_report_rows(db, "dependencies")
    return {"report_type": "dependencies", "generated_at": datetime.now(timezone.utc).isoformat(), "count": len(rows), "rows": rows}


@router.get("/disruptions")
def get_disruptions_report(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    rows = _build_report_rows(db, "disruptions")
    return {"report_type": "disruptions", "generated_at": datetime.now(timezone.utc).isoformat(), "count": len(rows), "rows": rows}


@router.get("/export")
def export_report(
    report_type: str = Query("risk", pattern="^(risk|performance|dependencies|disruptions)$"),
    format: str = Query("csv", pattern="^(csv|xlsx|pdf)$"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = _build_report_rows(db, report_type)
    df = pd.DataFrame(rows)

    if format == "csv":
        buf = io.StringIO()
        df.to_csv(buf, index=False)
        buf.seek(0)
        return StreamingResponse(
            iter([buf.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=supplychain_{report_type}_report.csv"},
        )

    if format == "xlsx":
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name=report_type.capitalize())
        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename=supplychain_{report_type}_report.xlsx"},
        )

    # PDF export via ReportLab
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, leftMargin=24, rightMargin=24, topMargin=30, bottomMargin=30)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"SupplyChain X-Ray — {report_type.capitalize()} Intelligence Report", styles["Title"]),
        Paragraph(f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} | Total Records: {len(rows)}", styles["Normal"]),
        Spacer(1, 12),
    ]

    if rows:
        headers = list(rows[0].keys())[:7]
        table_data = [headers] + [[str(r.get(h, ""))[:26] for h in headers] for r in rows[:40]]
        table = Table(table_data, repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#101B32")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(table)
    else:
        elements.append(Paragraph("No records available for this report.", styles["Normal"]))

    doc.build(elements)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=supplychain_{report_type}_report.pdf"},
    )
