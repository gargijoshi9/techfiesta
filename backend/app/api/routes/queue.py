from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ...core.config import settings
from ...db.database import get_db
from ...schemas import QueueComparisonOut, QueueEntryOut, QueueResponse
from ...services.ingestion import serialize_examination
from ...services.scheduler import (
    compare_policies_on_db,
    get_ordered_pending,
    is_flagged,
    select_next_index,
)

router = APIRouter(prefix="/api/queue", tags=["queue"])


@router.get("", response_model=QueueResponse)
def get_queue(db: Session = Depends(get_db)):
    pending = get_ordered_pending(db)
    cap = settings.VIGIL_BYPASS_CAP
    threshold = settings.VIGIL_FLAG_THRESHOLD
    next_idx, next_reason = select_next_index(pending, cap, threshold)

    entries: list[QueueEntryOut] = []
    next_entry: Optional[QueueEntryOut] = None

    for idx, ex in enumerate(pending):
        is_next = idx == next_idx
        if is_next:
            reason = next_reason
        elif ex.manual_priority:
            reason = "Clinician emergency priority"
        elif ex.bypass_count >= cap:
            reason = f"Protected ({ex.bypass_count}/{cap} bypasses used)"
        elif is_flagged(ex, threshold):
            reason = "Flagged by model (waiting behind protected/earlier cases)"
        elif ex.needs_manual_review or (ex.prediction and ex.prediction.status != "available"):
            reason = "Needs manual review"
        else:
            reason = "Waiting in arrival order"

        entry = QueueEntryOut(
            position=idx + 1,
            examination=serialize_examination(ex),
            decision_reason=reason,
            is_next_suggested=is_next,
        )
        entries.append(entry)
        if is_next:
            next_entry = entry

    return QueueResponse(
        bypass_cap=cap,
        flag_threshold=threshold,
        total_pending=len(pending),
        next_suggested=next_entry,
        entries=entries,
    )


@router.get("/next")
def get_next_in_queue(db: Session = Depends(get_db)):
    q = get_queue(db)
    return {"next_suggested": q.next_suggested, "total_pending": q.total_pending}


@router.get("/compare", response_model=QueueComparisonOut)
def get_queue_comparison(
    cap: Optional[int] = Query(default=None, ge=0, le=12),
    db: Session = Depends(get_db),
):
    return compare_policies_on_db(db, cap=cap)
