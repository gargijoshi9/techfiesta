"""Persist explicit research clinician actions and audit events atomically on SQLite."""
from datetime import datetime, timezone
from sqlalchemy import text
from sqlalchemy.orm import Session
from ..models import Examination, AuditEvent
from .clinical_priority import PriorityState, change_priority, acknowledge_emergency, effective_level


def _load_pending(db: Session, case_id: int) -> Examination:
    # Serialize priority edits: BEGIN IMMEDIATE on SQLite, row-level FOR UPDATE on PostgreSQL.
    if db.in_transaction():
        db.rollback()
    dialect = db.get_bind().dialect.name
    if dialect == "sqlite":
        db.execute(text("BEGIN IMMEDIATE"))
    q = db.query(Examination).filter(Examination.id == case_id)
    if dialect == "postgresql":
        q = q.with_for_update()
    exam = q.first()
    if exam is None:
        db.rollback()
        raise LookupError("Examination not found.")
    if exam.review_status != "pending":
        db.rollback()
        raise ValueError("Reviewed examinations cannot be reprioritized.")
    return exam


def _state(exam: Examination) -> PriorityState:
    return PriorityState(effective_level(exam.priority_level, exam.manual_priority),
                         exam.priority_reason, exam.priority_updated_at,
                         exam.emergency_acknowledged_at, exam.priority_version)


def _persist(db: Session, exam: Examination, old: PriorityState, new: PriorityState,
             event_type: str) -> Examination:
    exam.priority_level = new.level
    exam.manual_priority = new.level == "emergency"
    exam.priority_reason = new.reason
    exam.priority_updated_at = new.updated_at
    exam.emergency_acknowledged_at = new.acknowledged_at
    exam.priority_version = new.version
    db.add(AuditEvent(event_type=event_type, examination_id=exam.id, case_code=exam.case_code,
                      details={"previous_level": old.level, "level": new.level,
                               "reason": new.reason, "version": new.version,
                               "acknowledged_at": new.acknowledged_at.isoformat() if new.acknowledged_at else None,
                               "source": "local_operator_research_demo"}))
    db.commit()
    db.refresh(exam)
    return exam


def set_priority(db: Session, case_id: int, level, reason: str, expected_version: int | None) -> Examination:
    exam = _load_pending(db, case_id)
    try:
        old = _state(exam)
        new = change_priority(old, level, reason, datetime.now(timezone.utc),
                              old.version if expected_version is None else expected_version)
        return _persist(db, exam, old, new, "clinical_priority_changed")
    except Exception:
        db.rollback()
        raise


def acknowledge(db: Session, case_id: int, expected_version: int) -> Examination:
    exam = _load_pending(db, case_id)
    try:
        old = _state(exam)
        new = acknowledge_emergency(old, datetime.now(timezone.utc), expected_version)
        return _persist(db, exam, old, new, "emergency_acknowledged")
    except Exception:
        db.rollback()
        raise


def legacy_priority(db: Session, case_id: int, emergency: bool, reason: str) -> Examination:
    """Compatibility with the previous API; false clears only an emergency."""
    exam = _load_pending(db, case_id)
    try:
        old = _state(exam)
        level = "emergency" if emergency else ("unassigned" if old.level == "emergency" else old.level)
        if old.level == level:
            db.commit()
            db.refresh(exam)
            return exam
        new = change_priority(old, level, reason, datetime.now(timezone.utc), old.version)
        return _persist(db, exam, old, new, "clinical_priority_changed")
    except Exception:
        db.rollback()
        raise
