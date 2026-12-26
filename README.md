# SupplyChain X-Ray

**Supplier Dependency Discovery and Supply Chain Disruption Risk Intelligence Platform**

SupplyChain X-Ray is an enterprise supply chain analytics and risk intelligence platform combining multi-tier supplier network graph analysis (NetworkX), explainable weighted risk scoring, machine learning disruption prediction (Random Forest & XGBoost), supplier performance analytics, alternative supplier recommendations, and CSV/Excel data ingestion with PDF/Excel/CSV reporting.

---

## Architecture & Tech Stack

- **Frontend:** React 18, Vite, TypeScript, Tailwind CSS, Recharts, React Router, Lucide React, `@xyflow/react` (React Flow)
- **Backend:** Python 3.13, FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic
- **Database:** PostgreSQL (via Docker Compose or `DATABASE_URL`) with automatic local SQLite fallback for zero-config local execution
- **Data Science & ML:** Pandas, NumPy, Scikit-learn (Random Forest, Stratified K-Fold CV), XGBoost, NetworkX, ReportLab (PDF), OpenPyXL (Excel)

---

## Project Structure

```text
supplychain-xray/
├── frontend/               # React + TypeScript + Tailwind + React Flow UI
├── backend/
│   ├── alembic/            # Database migrations
│   └── app/
│       ├── api/            # FastAPI REST endpoints
│       ├── core/           # Config, JWT security, RBAC dependencies
│       ├── database/       # SQLAlchemy engine & session
│       ├── graph/          # NetworkX multi-tier dependency analyzer
│       ├── ml/             # Stratified ML training, evaluation & prediction
│       ├── models/         # 15 normalized SQLAlchemy tables
│       ├── schemas/        # Pydantic validation schemas
│       └── services/       # Risk scoring, recommendations, demo seeder
├── datasets/               # Sample & template datasets
├── ml_models/              # Persisted joblib models & evaluation JSON
├── reports/                # Generated exports
├── tests/                  # Pytest integration & ML test suite
├── docker-compose.yml      # PostgreSQL + Backend + Frontend stack
└── .env.example            # Environment variable template
```

---

## Quick Start (Local Development)

### 1. Backend Setup & Run
```powershell
cd backend
.\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
```
On first startup (`AUTO_SEED_DEMO=true`), the backend automatically:
- Creates all database tables
- Seeds the reproducible synthetic demonstration dataset (250 suppliers, 100 materials, 500 relationships, 1,000 purchase orders, 1,500 deliveries, 100 disruptions)
- Computes rule-based risk scores and trains/evaluates the Random Forest disruption model

Swagger API documentation is available at: `http://localhost:8000/docs`

### 2. Frontend Setup & Run
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## Docker Compose (PostgreSQL + Backend + Frontend)
```bash
docker-compose up --build
```

---

## Demo Accounts

- **Admin:** `admin@supplychainxray.io` / `Admin@123` (Full access: weight configuration, supplier deletion, demo reset, audit logs)
- **Analyst:** `analyst@supplychainxray.io` / `Analyst@123` (Read, create/edit suppliers, import data, run ML predictions, export reports)

---

## Running Tests

```powershell
.\backend\.venv\Scripts\python -m pytest tests\test_platform.py -v
```
