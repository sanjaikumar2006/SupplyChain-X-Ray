from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import analytics, auth, dependencies, imports, predictions, recommendations, reports, risk, suppliers
from app.core.config import settings
from app.database.base import Base
from app.database.session import SessionLocal, engine
import app.models  # noqa: F401
from app.services.demo_seeder import seed_default_users_and_org, seed_demo_dataset


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if settings.AUTO_SEED_DEMO:
            seed_demo_dataset(db, force_reset=False)
        else:
            seed_default_users_and_org(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="SupplyChain X-Ray API",
    description="Supplier Dependency Discovery and Supply Chain Disruption Risk Intelligence Platform",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api")
app.include_router(suppliers.router, prefix="/api")
app.include_router(analytics.router, prefix="/api")
app.include_router(dependencies.router, prefix="/api")
app.include_router(risk.router, prefix="/api")
app.include_router(predictions.router, prefix="/api")
app.include_router(recommendations.router, prefix="/api")
app.include_router(imports.router, prefix="/api")
app.include_router(reports.router, prefix="/api")


@app.get("/api/health", tags=["Health"])
def health_check():
    return {"status": "ok", "app": settings.APP_NAME}
