from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

from ..core.config import settings

connect_args = {"check_same_thread": False} if settings.VIGIL_DB_URL.startswith("sqlite") else {}

engine = create_engine(settings.VIGIL_DB_URL, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_model_evidence_column():
    """Add nullable evidence field to existing databases; preserve previous cases."""
    with engine.begin() as connection:
        columns = {c["name"] for c in inspect(connection).get_columns("model_predictions")}
        if "model_evidence" not in columns:
            connection.execute(text("ALTER TABLE model_predictions ADD COLUMN model_evidence JSON"))
        # Old pending cases have no agreement evidence. Keep them in the ordinary
        # review queue; never claim they passed the new model checks.
        connection.execute(text("""
            UPDATE examinations SET needs_manual_review = TRUE
            WHERE review_status = 'pending' AND NOT EXISTS (
                SELECT 1 FROM model_predictions p
                WHERE p.examination_id = examinations.id AND p.model_evidence IS NOT NULL
            )
        """))
