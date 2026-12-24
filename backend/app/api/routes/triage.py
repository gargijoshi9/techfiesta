from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ...db.database import get_db
from ...models import Examination, AuditEvent
from ...schemas import ExaminationOut, PriorityRequest, AcknowledgeRequest, AuditEventOut
from ...services.clinical_triage import set_priority, acknowledge
from ...services.ingestion import serialize_examination
from ...services.scheduler import session_eligibility_mode

router = APIRouter(prefix="/api/cases", tags=["clinical priority"])


@router.post("/{case_id}/priority", response_model=ExaminationOut)
def update_priority(case_id: int, body: PriorityRequest, db: Session = Depends(get_db)):
    if not body.reason.strip():
        raise HTTPException(status_code=422, detail="A priority change requires a reason.")
    try:
        return serialize_examination(set_priority(db, case_id, body.level, body.reason, body.expected_version), mode=session_eligibility_mode(db))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{case_id}/priority/acknowledge", response_model=ExaminationOut)
def acknowledge_priority(case_id: int, body: AcknowledgeRequest, db: Session = Depends(get_db)):
    try:
        return serialize_examination(acknowledge(db, case_id, body.expected_version), mode=session_eligibility_mode(db))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/{case_id}/priority/history", response_model=list[AuditEventOut])
def priority_history(case_id: int, db: Session = Depends(get_db)):
    exam = db.get(Examination, case_id)
    if exam is None:
        raise HTTPException(status_code=404, detail="Examination not found.")
    return (db.query(AuditEvent)
            .filter(AuditEvent.examination_id == case_id,
                    AuditEvent.created_at >= exam.upload_timestamp,
                    AuditEvent.event_type.in_(["clinical_priority_changed", "emergency_acknowledged",
                                               "manual_priority_updated", "examination_reviewed"]))
            .order_by(AuditEvent.id.desc()).limit(100).all())
