from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from .api.routes import analysis, cases, dashboard, health, queue, triage
from .core.config import settings
from .db.database import (
    Base,
    SessionLocal,
    engine,
    ensure_clinical_priority_columns,
    ensure_model_evidence_column,
    ensure_region_columns,
)
from .models import ModelMetadata
from .utils.storage import validate_storage
from .ml.inference import model_service


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if engine.dialect.name == "sqlite":
        Base.metadata.create_all(bind=engine)
        ensure_model_evidence_column()
        ensure_clinical_priority_columns()
        ensure_region_columns()
    else:
        # Production PostgreSQL (Neon): verify connectivity explicitly; schema is managed via Alembic.
        # Never fall back silently to SQLite if the configured Neon database is unreachable.
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    validate_storage(engine)
    model_service.load()
    db = SessionLocal()
    try:
        meta = ModelMetadata(
            model_name=model_service.weights_name,
            checkpoint=model_service.model_version,
            device=model_service.device,
            loaded=model_service.loaded,
            load_error=model_service.load_error,
            pathologies=model_service.pathologies,
        )
        db.add(meta)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    yield


app = FastAPI(
    title="VIGIL · Medical Imaging Triage API",
    version="0.2.0",
    description="Research prototype for uncertainty-aware chest radiograph triage with bounded displacement.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(analysis.router)
app.include_router(cases.router)
app.include_router(queue.router)
app.include_router(triage.router)
app.include_router(dashboard.router)

