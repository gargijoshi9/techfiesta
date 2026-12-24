from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from ...core.config import settings
from ...db.database import get_db
from ...models import AuditEvent, Examination, ModelPrediction, ReviewHistory
from ...schemas import AuditEventOut, DashboardStatsOut
from ...ml.inference import model_service
from ...services.clinical_priority import effective_level
from ...services.scheduler import (
    compute_wait_seconds,
    examination_eligibility,
    is_flagged,
    protection_reason,
    session_eligibility_mode,
)

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard/stats", response_model=DashboardStatsOut)
def get_dashboard_stats(db: Session = Depends(get_db)):
    exams = db.query(Examination).options(joinedload(Examination.prediction)).all()
    pending = [ex for ex in exams if ex.review_status == "pending"]
    reviewed = [ex for ex in exams if ex.review_status == "reviewed"]

    mode = session_eligibility_mode(db)
    flagged_pending = sum(1 for ex in pending if is_flagged(ex, settings.VIGIL_FLAG_THRESHOLD, mode=mode))
    now = datetime.now(timezone.utc)
    protected_pending = sum(1 for ex in pending if protection_reason(ex, now, mode=mode))
    manual_pending = sum(
        1
        for ex in pending
        if examination_eligibility(ex, settings.VIGIL_FLAG_THRESHOLD, mode=mode)["manual_review_required"]
    )

    waits = [compute_wait_seconds(ex, now) for ex in pending]
    avg_wait = round(sum(waits) / len(waits), 1) if waits else 0.0

    latencies = [
        ex.prediction.inference_latency_ms
        for ex in exams
        if ex.prediction is not None and ex.prediction.inference_latency_ms is not None
    ]
    avg_lat = round(sum(latencies) / len(latencies), 2) if latencies else None
    dist_warnings = sum(
        1 for ex in exams if ex.prediction is not None and ex.prediction.shift_status == "Unfamiliarity warning"
    )

    return DashboardStatsOut(
        total_examinations=len(exams),
        total_pending=len(pending),
        total_reviewed=len(reviewed),
        flagged_pending=flagged_pending,
        protected_pending=protected_pending,
        manual_review_pending=manual_pending,
        emergency_pending=sum(effective_level(ex.priority_level, ex.manual_priority) == "emergency" for ex in pending),
        emergency_unacknowledged=sum(effective_level(ex.priority_level, ex.manual_priority) == "emergency"
                                     and ex.emergency_acknowledged_at is None for ex in pending),
        urgent_pending=sum(effective_level(ex.priority_level, ex.manual_priority) == "urgent" for ex in pending),
        priority_unassigned=sum(effective_level(ex.priority_level, ex.manual_priority) == "unassigned" for ex in pending),
        avg_wait_seconds=avg_wait,
        avg_inference_latency_ms=avg_lat,
        model_available=model_service.loaded,
        model_name=model_service.weights_name,
        device=model_service.device,
        distribution_warning_count=dist_warnings,
    )


@router.get("/audit", response_model=list[AuditEventOut])
def get_audit_events(limit: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db)):
    return (
        db.query(AuditEvent)
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
        .limit(limit)
        .all()
    )


@router.get("/reviews")
def get_review_history(limit: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db)):
    rows = (
        db.query(ReviewHistory)
        .options(joinedload(ReviewHistory.examination))
        .order_by(ReviewHistory.reviewed_at.desc(), ReviewHistory.id.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": r.id,
            "case_code": r.examination.case_code if r.examination else f"EX-{r.examination_id:04d}",
            "action_type": r.action_type,
            "decision_reason": r.decision_reason,
            "displaced_case_codes": r.displaced_case_codes or [],
            "prior_bypass_count": r.prior_bypass_count,
            "wait_seconds": r.wait_seconds,
            "reviewed_at": r.reviewed_at,
        }
        for r in rows
    ]
