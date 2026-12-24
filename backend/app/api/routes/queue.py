from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ...core.config import settings
from ...db.database import get_db
from ...schemas import QueueComparisonOut, QueueEntryOut, QueueResponse
from ...services.dataset_replay import compare_real_dataset_replay
from ...services.ingestion import serialize_examination
from ...services.scheduler import (
    compare_policies_on_db,
    get_ordered_pending,
    preview_order,
    session_eligibility_mode,
)

from ...services.queue_simulation import simulate

router = APIRouter(prefix="/api/queue", tags=["queue"])


@router.get("", response_model=QueueResponse)
def get_queue(db: Session = Depends(get_db)):
    pending = get_ordered_pending(db)
    cap = settings.VIGIL_BYPASS_CAP
    threshold = settings.VIGIL_FLAG_THRESHOLD
    entries: list[QueueEntryOut] = []
    next_entry: Optional[QueueEntryOut] = None

    now = datetime.now(timezone.utc)
    mode = session_eligibility_mode(db)
    review_sequence = preview_order(pending, now, mode=mode)

    for idx, (ex, reason) in enumerate(review_sequence):
        is_next = idx == 0
        entry = QueueEntryOut(
            position=idx + 1,
            examination=serialize_examination(ex, now, mode=mode),
            decision_reason=reason,
            is_next_suggested=is_next,
        )
        entries.append(entry)
        if is_next:
            next_entry = entry

    return QueueResponse(
        bypass_cap=cap,
        wait_protection_seconds=settings.VIGIL_WAIT_PROTECTION_SECONDS,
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


@router.get("/replay")
def get_dataset_replay(
    split: str = Query(default="demonstration", pattern="^(demonstration|evaluation)$"),
    cap: Optional[int] = Query(default=None, ge=0, le=12),
    mode: str = Query(default="research_calibrated_pneumo", pattern="^(live_global|research_calibrated_pneumo)$"),
):
    try:
        return compare_real_dataset_replay(split=split, cap=cap, mode=mode)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/simulate")
def simulate_queue(
    seed: int = Query(default=42, ge=0, le=1_000_000),
    count: int = Query(default=60, ge=5, le=300),
    arrival_mean: int = Query(default=90, ge=1, le=3600),
    service_mean: int = Query(default=180, ge=1, le=3600),
    cap: int = Query(default=2, ge=0, le=12),
    max_wait: int = Query(default=600, ge=1, le=86400),
    repeats: int = Query(default=5, ge=1, le=20),
):
    return simulate(seed, count, arrival_mean, service_mean, cap, max_wait, repeats)
