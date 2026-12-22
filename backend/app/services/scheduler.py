from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session, joinedload

from ..core.config import settings
from ..models import AuditEvent, Examination, ReviewHistory


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def compute_wait_seconds(exam: Examination, now: Optional[datetime] = None) -> float:
    now_dt = now or datetime.now(timezone.utc)
    if exam.review_status == "reviewed" and exam.reviewed_at is not None:
        end_dt = _ensure_utc(exam.reviewed_at)
    else:
        end_dt = now_dt
    start_dt = _ensure_utc(exam.upload_timestamp)
    return max(0.0, round((end_dt - start_dt).total_seconds(), 1))


def is_flagged(exam: Examination, threshold: float) -> bool:
    pred = exam.prediction
    return bool(
        pred is not None
        and not exam.needs_manual_review
        and pred.status == "available"
        and pred.pneumothorax_score is not None
        and pred.pneumothorax_score >= threshold
    )


def select_next_index(
    pending: list[Examination],
    cap: int,
    threshold: float,
) -> tuple[int, str]:
    """
    VIGIL bounded-displacement scheduler:
    1. Clinician-assigned emergency priority (`manual_priority`) first, in arrival order.
    2. Otherwise, routine bounded-displacement:
       Find the first protected case (`bypass_count >= cap`).
       Select the first eligible flagged scan strictly before that protected case,
       or if none, select the earliest pending arrival (which may itself be protected
       or flagged or model-unavailable).
    """
    if not pending:
        return -1, "Queue is empty"

    # 1. Clinician emergency priority overrides routine AI ordering
    for idx, ex in enumerate(pending):
        if ex.manual_priority:
            return idx, "Clinician emergency priority"

    # 2. Routine bounded-displacement
    stop_idx = next((i for i, ex in enumerate(pending) if ex.bypass_count >= cap), -1)
    flagged_idx = next(
        (
            i
            for i, ex in enumerate(pending)
            if is_flagged(ex, threshold) and (stop_idx < 0 or i < stop_idx)
        ),
        -1,
    )

    if flagged_idx >= 0:
        score = pending[flagged_idx].prediction.pneumothorax_score
        return flagged_idx, f"Flagged by model (Pneumothorax {score:.3f} >= {threshold:.2f})"

    chosen_idx = 0
    chosen = pending[chosen_idx]
    if chosen.bypass_count >= cap:
        return chosen_idx, f"Bypass protection reached ({chosen.bypass_count}/{cap})"
    if chosen.needs_manual_review or (chosen.prediction and chosen.prediction.status != "available"):
        return chosen_idx, "Reliability concern — manual review requested"
    return chosen_idx, "Earliest arrival in queue"


def get_ordered_pending(db: Session) -> list[Examination]:
    return (
        db.query(Examination)
        .options(joinedload(Examination.prediction))
        .filter(Examination.review_status == "pending")
        .order_by(Examination.upload_timestamp.asc(), Examination.id.asc())
        .all()
    )


def perform_review(
    db: Session,
    target_id: int,
    action_type: str = "suggested_review",
    custom_reason: Optional[str] = None,
) -> tuple[Examination, ReviewHistory]:
    """
    Atomically review an examination. If `action_type == 'suggested_review'`,
    increment bypass_count on earlier pending examinations overtaken by this selection.
    If `action_type == 'manual_override'`, do not increment bypass_count on others.
    """
    pending = get_ordered_pending(db)
    target_idx = next((i for i, ex in enumerate(pending) if ex.id == target_id), -1)
    if target_idx < 0:
        existing = db.query(Examination).filter(Examination.id == target_id).first()
        if existing is None:
            raise LookupError("Examination not found.")
        raise ValueError(f"Examination {existing.case_code} is already reviewed.")

    cap = settings.VIGIL_BYPASS_CAP
    threshold = settings.VIGIL_FLAG_THRESHOLD

    target = pending[target_idx]
    displaced_codes: list[str] = []

    if action_type == "suggested_review":
        suggested_idx, suggested_reason = select_next_index(pending, cap, threshold)
        # Only count routine displacement if target is the suggested case and not emergency-priority
        if target_idx == suggested_idx and not target.manual_priority:
            for earlier in pending[:target_idx]:
                if not earlier.manual_priority:
                    earlier.bypass_count += 1
                    displaced_codes.append(earlier.case_code)
        reason = custom_reason or suggested_reason
    else:
        reason = custom_reason or "Clinician override"

    now = datetime.now(timezone.utc)
    prior_bypasses = target.bypass_count
    wait_sec = compute_wait_seconds(target, now)

    target.review_status = "reviewed"
    target.reviewed_at = now

    review = ReviewHistory(
        examination_id=target.id,
        action_type=action_type,
        decision_reason=reason,
        displaced_case_codes=displaced_codes,
        prior_bypass_count=prior_bypasses,
        wait_seconds=wait_sec,
        reviewed_at=now,
    )
    db.add(review)
    db.add(
        AuditEvent(
            event_type="examination_reviewed",
            examination_id=target.id,
            case_code=target.case_code,
            details={
                "action_type": action_type,
                "decision_reason": reason,
                "displaced_case_codes": displaced_codes,
                "prior_bypass_count": prior_bypasses,
                "wait_seconds": wait_sec,
            },
        )
    )
    db.commit()
    db.refresh(target)
    db.refresh(review)
    return target, review


def _simulate_policy(
    cases: list[dict],
    cap: Optional[int],
    threshold: float,
) -> tuple[list[str], dict[str, int], dict[str, int]]:
    """
    Replay real recorded examinations under a policy:
    - cap=0 -> FIFO
    - cap=None -> Model flags first (unbounded)
    - cap=N -> VIGIL bounded displacement
    Returns (ordered_case_codes, bypasses_by_code, rank_by_code).
    """
    pool = [dict(c, b=0) for c in cases]
    order: list[str] = []
    bypasses: dict[str, int] = {}
    ranks: dict[str, int] = {}

    while pool:
        # Emergency priority first
        em_idx = next((i for i, x in enumerate(pool) if x["manual_priority"]), -1)
        if em_idx >= 0:
            chosen_idx = em_idx
        elif cap == 0:
            chosen_idx = 0
        else:
            stop_idx = -1 if cap is None else next((i for i, x in enumerate(pool) if x["b"] >= cap), -1)
            flg_idx = next(
                (
                    i
                    for i, x in enumerate(pool)
                    if x["flagged"] and (stop_idx < 0 or i < stop_idx)
                ),
                -1,
            )
            chosen_idx = flg_idx if flg_idx >= 0 else 0
            if not pool[chosen_idx]["manual_priority"]:
                for earlier in pool[:chosen_idx]:
                    if not earlier["manual_priority"]:
                        earlier["b"] += 1

        chosen = pool.pop(chosen_idx)
        code = chosen["case_code"]
        rank = len(order) + 1
        order.append(code)
        bypasses[code] = chosen["b"]
        ranks[code] = rank

    return order, bypasses, ranks


def compare_policies_on_db(db: Session, cap: Optional[int] = None) -> dict:
    effective_cap = settings.VIGIL_BYPASS_CAP if cap is None else max(0, cap)
    threshold = settings.VIGIL_FLAG_THRESHOLD

    exams = (
        db.query(Examination)
        .options(joinedload(Examination.prediction))
        .order_by(Examination.upload_timestamp.asc(), Examination.id.asc())
        .all()
    )

    records = [
        {
            "case_code": ex.case_code,
            "arrival_rank": idx + 1,
            "score": ex.prediction.pneumothorax_score if ex.prediction and ex.prediction.status == "available" else None,
            "flagged": is_flagged(ex, threshold),
            "manual_priority": ex.manual_priority,
            "has_gt": ex.ground_truth_label is not None,
        }
        for idx, ex in enumerate(exams)
    ]

    if not records:
        return {
            "total_cases": 0,
            "bypass_cap": effective_cap,
            "flag_threshold": threshold,
            "has_ground_truth": False,
            "policies": [],
            "rows": [],
        }

    fifo_order, fifo_b, fifo_r = _simulate_policy(records, 0, threshold)
    flags_order, flags_b, flags_r = _simulate_policy(records, None, threshold)
    vigil_order, vigil_b, vigil_r = _simulate_policy(records, effective_cap, threshold)

    def summarize(name: str, order: list[str], bmap: dict[str, int], rmap: dict[str, int], c_limit: Optional[int]) -> dict:
        flagged_ranks = [rmap[r["case_code"]] for r in records if r["flagged"]]
        mean_flagged = round(sum(flagged_ranks) / len(flagged_ranks), 2) if flagged_ranks else None
        max_disp = max((abs(rmap[r["case_code"]] - r["arrival_rank"]) for r in records), default=0)
        prot_cnt = 0 if c_limit is None else sum(1 for v in bmap.values() if v >= c_limit and c_limit > 0)
        return {
            "policy_name": name,
            "order": order,
            "max_bypasses": max(bmap.values(), default=0),
            "protected_count": prot_cnt,
            "max_displacement": max_disp,
            "flagged_mean_rank": mean_flagged,
        }

    rows = [
        {
            "case_code": r["case_code"],
            "arrival_rank": r["arrival_rank"],
            "fifo_rank": fifo_r[r["case_code"]],
            "flags_first_rank": flags_r[r["case_code"]],
            "vigil_rank": vigil_r[r["case_code"]],
            "vigil_bypasses": vigil_b[r["case_code"]],
            "pneumothorax_score": r["score"],
            "is_flagged": r["flagged"],
            "is_protected": effective_cap > 0 and vigil_b[r["case_code"]] >= effective_cap,
        }
        for r in records
    ]

    return {
        "total_cases": len(records),
        "bypass_cap": effective_cap,
        "flag_threshold": threshold,
        "has_ground_truth": any(r["has_gt"] for r in records),
        "policies": [
            summarize("Arrival order (FIFO)", fifo_order, fifo_b, fifo_r, 0),
            summarize("Model flags first", flags_order, flags_b, flags_r, None),
            summarize(f"VIGIL · cap {effective_cap}", vigil_order, vigil_b, vigil_r, effective_cap),
        ],
        "rows": rows,
    }
