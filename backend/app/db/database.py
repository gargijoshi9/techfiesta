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


def ensure_clinical_priority_columns():
    """Non-destructive additive migration; preserve legacy clinician flags."""
    columns_to_add = {
        "priority_level": "VARCHAR(16) NOT NULL DEFAULT 'unassigned'",
        "priority_reason": "TEXT",
        "priority_updated_at": "TIMESTAMP",
        "emergency_acknowledged_at": "TIMESTAMP",
        "priority_version": "INTEGER NOT NULL DEFAULT 0",
    }
    with engine.begin() as connection:
        if connection.dialect.name == "sqlite":
            connection.execute(text("BEGIN IMMEDIATE"))
        columns = {c["name"] for c in inspect(connection).get_columns("examinations")}
        for name, definition in columns_to_add.items():
            if name not in columns:
                connection.execute(text(f"ALTER TABLE examinations ADD COLUMN {name} {definition}"))
        connection.execute(text("""
            UPDATE examinations SET priority_level = 'emergency',
                priority_reason = COALESCE(priority_reason, 'Migrated clinician emergency flag')
            WHERE manual_priority = TRUE AND priority_level = 'unassigned'
        """))


def ensure_region_columns():
    """Preserve legacy images but require confirmation before AI routing."""
    with engine.begin() as connection:
        if connection.dialect.name == "sqlite":
            connection.execute(text("BEGIN IMMEDIATE"))
        columns = {c["name"] for c in inspect(connection).get_columns("examinations")}
        for name, definition in {
            "body_part": "VARCHAR(24) NOT NULL DEFAULT 'unknown'",
            "region_source": "VARCHAR(32) NOT NULL DEFAULT 'unassigned'",
            "region_version": "INTEGER NOT NULL DEFAULT 0",
        }.items():
            if name not in columns:
                connection.execute(text(f"ALTER TABLE examinations ADD COLUMN {name} {definition}"))
        if "body_part" not in columns:
            connection.execute(text("UPDATE examinations SET body_part='chest', region_source='legacy_unconfirmed'"))
        connection.execute(text("""
            UPDATE examinations SET needs_manual_review = TRUE
            WHERE review_status='pending'
              AND (body_part != 'chest' OR region_source NOT IN ('operator', 'sample_manifest'))
        """))
