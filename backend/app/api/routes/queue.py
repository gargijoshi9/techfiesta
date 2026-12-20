from copy import copy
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
    entries: list[QueueEntryOut] = []
    next_entry: Optional[QueueEntryOut] = None

    # Build the deterministic review sequence by replaying the scheduler's
    # bypass updates on local counts. Never mutate persisted examinations here.
    remaining = list(pending)
    bypasses = {ex.id: ex.bypass_count for ex in remaining}
    review_sequence: list[tuple[object, str]] = []
    while remaining:
        simulated = []
        for ex in remaining:
            simulated_ex = copy(ex)
            simulated_ex.bypass_count = bypasses[ex.id]
            simulated.append(simulated_ex)
        chosen_idx, reason = select_next_index(simulated, cap, threshold)
        chosen = remaining[chosen_idx]
        review_sequence.append((chosen, reason))
        if not chosen.manual_priority:
            for earlier in remaining[:chosen_idx]:
                if not earlier.manual_priority:
                    bypasses[earlier.id] += 1
        remaining.pop(chosen_idx)

    for idx, (ex, reason) in enumerate(review_sequence):
        is_next = idx == 0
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
