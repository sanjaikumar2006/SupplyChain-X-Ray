import io
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

os.environ["DATABASE_URL"] = f"sqlite:///{(BACKEND_DIR / 'test_supplychain_xray.db').as_posix()}"
os.environ["AUTO_SEED_DEMO"] = "true"

from app.main import app  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.session import engine  # noqa: E402


@pytest.fixture(scope="module")
def client():
    test_db = BACKEND_DIR / "test_supplychain_xray.db"
    if test_db.exists():
        test_db.unlink()
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c
    engine.dispose()
    if test_db.exists():
        test_db.unlink()


def get_auth_headers(client: TestClient, email: str, password: str) -> dict:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_auth_and_rbac(client: TestClient):
    # Register new analyst
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "testanalyst@example.com",
            "full_name": "Test Analyst",
            "password": "Password123",
            "role": "analyst",
        },
    )
    assert reg.status_code == 201
    analyst_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Me endpoint
    me = client.get("/api/auth/me", headers=analyst_headers)
    assert me.status_code == 200
    assert me.json()["role"] == "analyst"

    # Analyst cannot access admin-only audit logs
    forbidden = client.get("/api/analytics/audit-logs", headers=analyst_headers)
    assert forbidden.status_code == 403

    # Admin can access audit logs
    admin_headers = get_auth_headers(client, "admin@supplychainxray.io", "Admin@123")
    ok = client.get("/api/analytics/audit-logs", headers=admin_headers)
    assert ok.status_code == 200


def test_overview_and_suppliers_crud(client: TestClient):
    admin_headers = get_auth_headers(client, "admin@supplychainxray.io", "Admin@123")

    ov = client.get("/api/analytics/overview", headers=admin_headers)
    assert ov.status_code == 200
    ov_data = ov.json()
    assert ov_data["kpis"]["total_suppliers"] >= 250
    assert len(ov_data["charts"]["risk_distribution"]) == 4

    # Create supplier
    create_res = client.post(
        "/api/suppliers",
        headers=admin_headers,
        json={
            "supplier_code": "SUP-TEST-999",
            "supplier_name": "Test Precision Corp",
            "company_name": "Test Precision Holdings",
            "tier": "Tier 1",
            "industry": "Automotive",
            "supplier_category": "Precision Metals",
            "material_supplied": "Aerospace Aluminum Alloy Grade-1",
            "country": "Germany",
            "delivery_reliability": 95.0,
            "avg_delivery_time": 5.0,
        },
    )
    assert create_res.status_code == 201
    sup_id = create_res.json()["id"]
    assert create_res.json()["data_source"] == "manual"

    # Get profile
    prof = client.get(f"/api/suppliers/{sup_id}/profile", headers=admin_headers)
    assert prof.status_code == 200
    assert prof.json()["supplier"]["supplier_code"] == "SUP-TEST-999"

    # Update supplier
    upd = client.put(f"/api/suppliers/{sup_id}", headers=admin_headers, json={"delivery_reliability": 88.5})
    assert upd.status_code == 200
    assert upd.json()["delivery_reliability"] == 88.5

    # Delete supplier
    dele = client.delete(f"/api/suppliers/{sup_id}", headers=admin_headers)
    assert dele.status_code == 204


def test_dependency_network_and_analytics(client: TestClient):
    headers = get_auth_headers(client, "admin@supplychainxray.io", "Admin@123")
    net = client.get("/api/dependencies/network", headers=headers)
    assert net.status_code == 200
    data = net.json()
    assert data["summary"]["total_nodes"] >= 250
    assert data["summary"]["total_edges"] >= 500

    crit = client.get("/api/dependencies/critical", headers=headers)
    assert crit.status_code == 200
    assert len(crit.json()["critical_suppliers"]) > 0


def test_risk_scoring_and_ml_predictions(client: TestClient):
    headers = get_auth_headers(client, "admin@supplychainxray.io", "Admin@123")

    risk_list = client.get("/api/risk/suppliers", headers=headers)
    assert risk_list.status_code == 200
    assert len(risk_list.json()) >= 250

    eval_res = client.get("/api/predictions/evaluation", headers=headers)
    assert eval_res.status_code == 200
    assert eval_res.json()["status"] == "trained"
    assert "accuracy" in eval_res.json()["metrics"]

    hist = client.get("/api/predictions/history", headers=headers)
    assert hist.status_code == 200
    assert len(hist.json()) >= 250


def test_recommendations_and_imports_and_reports(client: TestClient):
    headers = get_auth_headers(client, "admin@supplychainxray.io", "Admin@123")

    # Recommendations
    sups = client.get("/api/suppliers?page=1&page_size=5", headers=headers).json()["items"]
    rec = client.get(f"/api/recommendations/{sups[0]['id']}", headers=headers)
    assert rec.status_code == 200
    assert "recommendations" in rec.json()

    # CSV import with 1 valid + 1 duplicate error
    csv_content = (
        "supplier_code,supplier_name,company_name,tier,industry,supplier_category,material_supplied,country\n"
        "SUP-IMP-777,Imported Alloy Partner,Imported Corp,Tier 2,Automotive,Precision Metals,Copper Foil Grade-1,Japan\n"
        "SUP-0001,Duplicate Code,Dup Corp,Tier 1,Automotive,Precision Metals,Copper Foil Grade-1,Japan\n"
    )
    imp = client.post(
        "/api/import/suppliers",
        headers=headers,
        files={"file": ("suppliers.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")},
    )
    assert imp.status_code == 200
    assert imp.json()["inserted_count"] == 1
    assert imp.json()["error_count"] == 1

    # PDF Report export
    pdf = client.get("/api/reports/export?report_type=risk&format=pdf", headers=headers)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
