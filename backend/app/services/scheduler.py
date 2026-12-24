from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import text
from .queue_policy import QueueCase, choose, displaced_indices, protection
from .clinical_priority import effective_level
from ..ml.model_agreement import evaluate_queue_eligibility
from ..ml.region_policy import chest_route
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


def session_eligibility_mode(db: Optional[Session]) -> str:
    if db is not None and getattr(db, "info", None) and db.info.get("vigil_mode") == "research":
        return "research_calibrated_pneumo"
    return "live_global"


def examination_eligibility(exam: Examination, threshold: float, mode: str = "live_global") -> dict:
    pred = exam.prediction
    ev = (pred.model_evidence if pred else None) or {}
    cal = ev.get("calibrated") or {}
    return evaluate_queue_eligibility(
        pneumothorax_score=pred.pneumothorax_score if pred else None,
        threshold=threshold,
        prediction_status=pred.status if pred else "unavailable",
        region_confirmed_chest=chest_route(exam.body_part, exam.region_source),
        quality_warnings=exam.quality_warnings,
        shift_status=pred.shift_status if pred else "Within reference",
        model_evidence=pred.model_evidence if pred else None,
        needs_manual_review=bool(exam.needs_manual_review),
        mode=mode,
        calibrated_primary=cal.get("primary_score"),
        calibrated_secondary=cal.get("secondary_score"),
        calibrated_primary_threshold=cal.get("primary_threshold"),
        calibrated_secondary_threshold=cal.get("secondary_threshold"),
    )


def is_flagged(exam: Examination, threshold: float, mode: str = "live_global") -> bool:
    return bool(examination_eligibility(exam, threshold, mode=mode)["ai_promotion_eligible"])


def queue_case(exam: Examination, threshold: float, bypasses: Optional[int] = None, mode: str = "live_global") -> QueueCase:
    level = effective_level(exam.priority_level, exam.manual_priority)
    elig = examination_eligibility(exam, threshold, mode=mode)
    return QueueCase(
        code=exam.case_code, arrival=_ensure_utc(exam.upload_timestamp).timestamp(),
        flagged=elig["ai_promotion_eligible"], emergency=level == "emergency", urgent=level == "urgent",
        bypasses=exam.bypass_count if bypasses is None else bypasses,
        manual_review=elig["manual_review_required"],
    )


def protection_reason(exam: Examination, now: Optional[datetime] = None, mode: str = "live_global") -> Optional[str]:
    if exam.review_status != "pending":
        return None
    return protection(queue_case(exam, settings.VIGIL_FLAG_THRESHOLD, mode=mode),
                      (now or datetime.now(timezone.utc)).timestamp(),
                      settings.VIGIL_BYPASS_CAP, settings.VIGIL_WAIT_PROTECTION_SECONDS)


def decision_reason(reason: str, item: QueueCase) -> str:
    return {
        "emergency": "Clinician emergency priority",
        "urgent": "Clinician urgent priority",
        "flagged": "Eligible model flag — routine AI promotion",
        "bypass": f"Bypass protection reached ({item.bypasses})",
        "waiting_time": "Waiting-time protection reached",
        "manual_review": "Reliability concern — manual review requested",
        "fifo": "Earliest arrival in queue",
    }[reason]


def select_next_index(pending: list[Examination], cap: int, threshold: float,
                      now: Optional[datetime] = None, mode: str = "live_global") -> tuple[int, str]:
    if not pending:
        return -1, "Queue is empty"
    cases = [queue_case(ex, threshold, mode=mode) for ex in pending]
    idx, reason = choose(cases, (now or datetime.now(timezone.utc)).timestamp(),
                         "vigil", cap, settings.VIGIL_WAIT_PROTECTION_SECONDS)
    return idx, decision_reason(reason, cases[idx])


def preview_order(pending: list[Examination], now: datetime, mode: str = "live_global") -> list[tuple[Examination, str]]:
    """Replay at a single clock instant; no future arrivals or persisted changes."""
    exams = list(pending)
    cases = [queue_case(ex, settings.VIGIL_FLAG_THRESHOLD, mode=mode) for ex in exams]
    output = []
    while cases:
        idx, reason = choose(cases, now.timestamp(), "vigil", settings.VIGIL_BYPASS_CAP,
                             settings.VIGIL_WAIT_PROTECTION_SECONDS)
        output.append((exams.pop(idx), decision_reason(reason, cases[idx])))
        for i in displaced_indices(cases, idx, reason):
            cases[i].bypasses += 1
        cases.pop(idx)
    return output


def get_ordered_pending(db: Session, for_update: bool = False) -> list[Examination]:
    q = (
        db.query(Examination)
        .options(joinedload(Examination.prediction))
        .filter(Examination.review_status == "pending")
        .order_by(Examination.upload_timestamp.asc(), Examination.id.asc())
    )
    if for_update and db.get_bind().dialect.name == "postgresql":
        q = q.with_for_update(of=Examination)
    return q.all()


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
    # Serialize review transactions: BEGIN IMMEDIATE on SQLite, FOR UPDATE row locks on PostgreSQL
    if db.in_transaction():
        db.rollback()
    dialect = db.get_bind().dialect.name
    if dialect == "sqlite":
        db.execute(text("BEGIN IMMEDIATE"))
    pending = get_ordered_pending(db, for_update=(dialect == "postgresql"))
    target_idx = next((i for i, ex in enumerate(pending) if ex.id == target_id), -1)
    if target_idx < 0:
        existing = db.query(Examination).filter(Examination.id == target_id).first()
        code = existing.case_code if existing else None
        db.rollback()
        if existing is None:
            raise LookupError("Examination not found.")
        raise ValueError(f"Examination {code} is already reviewed.")

    cap = settings.VIGIL_BYPASS_CAP
    threshold = settings.VIGIL_FLAG_THRESHOLD

    target = pending[target_idx]
    displaced_codes: list[str] = []

    now = datetime.now(timezone.utc)
    mode = session_eligibility_mode(db)
    if action_type == "suggested_review":
        cases = [queue_case(ex, threshold, mode=mode) for ex in pending]
        suggested_idx, reason_code = choose(cases, now.timestamp(), "vigil", cap,
                                           settings.VIGIL_WAIT_PROTECTION_SECONDS)
        if target_idx != suggested_idx:
            db.rollback()
            raise ValueError("Queue suggestion changed. Refresh, or use an explicit clinician override.")
        for i in displaced_indices(cases, target_idx, reason_code):
            pending[i].bypass_count += 1
            displaced_codes.append(pending[i].case_code)
        reason = decision_reason(reason_code, cases[target_idx])
        if custom_reason:
            reason += f" — {custom_reason}"
    elif action_type == "manual_override":
        reason = custom_reason or "Clinician override"
    else:
        db.rollback()
        raise ValueError("Invalid review action.")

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
                "priority_level_at_review": effective_level(target.priority_level, target.manual_priority),
                "emergency_acknowledged": target.emergency_acknowledged_at is not None,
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
    pool = [QueueCase(c["case_code"], 0, c["flagged"], c["manual_priority"], urgent=c.get("urgent", False)) for c in cases]
    order: list[str] = []
    bypasses: dict[str, int] = {}
    ranks: dict[str, int] = {}
    policy = "flags" if cap is None else ("fifo" if cap == 0 else "vigil")
    while pool:
        idx, reason = choose(pool, 0, policy, cap or 0, float("inf"))
        for i in displaced_indices(pool, idx, reason):
            pool[i].bypasses += 1
        chosen = pool.pop(idx)
        order.append(chosen.code)
        bypasses[chosen.code] = chosen.bypasses
        ranks[chosen.code] = len(order)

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

    mode = session_eligibility_mode(db)
    records = []
    for idx, ex in enumerate(exams):
        elig = examination_eligibility(ex, threshold, mode=mode)
        level = effective_level(ex.priority_level, ex.manual_priority)
        records.append({
            "case_code": ex.case_code,
            "arrival_rank": idx + 1,
            "score": ex.prediction.pneumothorax_score if chest_route(ex.body_part, ex.region_source) and ex.prediction and ex.prediction.status == "available" else None,
            "flagged": elig["ai_promotion_eligible"],
            "blocked_reason": elig["blocked_reason"],
            "manual_review_required": elig["manual_review_required"],
            "clinical_priority": level,
            "manual_priority": level == "emergency",
            "urgent": level == "urgent",
            "has_gt": ex.ground_truth_label is not None,
        })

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
            "positions_gained": fifo_r[r["case_code"]] - vigil_r[r["case_code"]],
            "vigil_bypasses": vigil_b[r["case_code"]],
            "pneumothorax_score": r["score"],
            "is_flagged": r["flagged"],
            "is_protected": effective_cap > 0 and vigil_b[r["case_code"]] >= effective_cap,
            "protection_reason": "bypass" if (effective_cap > 0 and vigil_b[r["case_code"]] >= effective_cap) else None,
            "blocked_reason": r["blocked_reason"],
            "manual_review_required": r["manual_review_required"],
            "clinical_priority": r["clinical_priority"],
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
