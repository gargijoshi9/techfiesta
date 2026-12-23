from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from ...db.database import get_db
from ...schemas import HealthOut
from ...ml.inference import model_service
from ...utils.storage import storage_mode

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthOut)
def health_check(db: Session = Depends(get_db)):
    db_status = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"
    dialect = db.get_bind().dialect.name
    mode = storage_mode(dialect)
    return HealthOut(
        status="ok" if db_status == "ok" else "degraded",
        database=db_status,
        database_dialect=dialect,
        storage_backend=mode,
        shared_images=dialect == "postgresql" and mode == "database" and db_status == "ok",
        model_loaded=model_service.loaded,
        device=model_service.device,
    )

