"""
Retrospective rank replay on cached real NIH ChestX-ray14 predictions
(40 demonstration images and 500 held-out evaluation images).
Never modifies Neon PostgreSQL and never uses ground-truth labels in scheduling.
"""
import csv
from pathlib import Path
from typing import Optional

from ..core.config import settings
from ..ml.calibration import apply_calibration, load_calibration_artifact
from ..ml.model_agreement import build_model_evidence, evaluate_queue_eligibility
from .queue_policy import QueueCase, choose, displaced_indices
from .scheduler import _simulate_policy


def _load_cached_split(split: str) -> list[dict]:
    if split not in ("demonstration", "evaluation"):
        raise ValueError("Unsupported replay split; choose 'demonstration' or 'evaluation'.")
    cache_path = settings.VIGIL_DATA_DIR / "artifacts" / "calibration" / f"cache_{split}.csv"
    if not cache_path.exists():
        raise FileNotFoundError(
            f"Cached inference file {cache_path.name} not found. Run run_batch_inference.py --split {split}."
        )
    with cache_path.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def compare_real_dataset_replay(
    split: str = "demonstration",
    cap: Optional[int] = None,
    mode: str = "research_calibrated_pneumo",
) -> dict:
    effective_cap = settings.VIGIL_BYPASS_CAP if cap is None else max(0, cap)
    rows_raw = _load_cached_split(split)

    cal_path = settings.VIGIL_DATA_DIR / "artifacts" / "calibration" / "calibration_v1.json"
    cal_art = load_calibration_artifact(cal_path)
    if mode == "research_calibrated_pneumo" and cal_art is None:
        raise FileNotFoundError("Calibration artifact calibration_v1.json not found.")

    dn_art = cal_art["models"]["densenet121-res224-chex"]["artifact"] if cal_art else None
    rs_art = cal_art["models"]["resnet50-res512-all"]["artifact"] if cal_art else None
    dn_th = (
        float(cal_art["models"]["densenet121-res224-chex"]["experimental_thresholds_oof"]["youden_j"]["threshold"])
        if cal_art else settings.VIGIL_FLAG_THRESHOLD
    )
    rs_th = (
        float(cal_art["models"]["resnet50-res512-all"]["experimental_thresholds_oof"]["youden_j"]["threshold"])
        if cal_art else settings.VIGIL_FLAG_THRESHOLD
    )

    records = []
    for idx, r in enumerate(rows_raw):
        dn_op = float(r["dn_pneumo_op_norm"]) if r.get("dn_pneumo_op_norm") else None
        dn_logit = float(r["dn_pneumo_logit"]) if r.get("dn_pneumo_logit") else None
        rs_op = float(r["rn_pneumo_op_norm"]) if r.get("rn_pneumo_op_norm") else None
        rs_logit = float(r["rn_pneumo_logit"]) if r.get("rn_pneumo_logit") else None
        dn_cal = float(apply_calibration([dn_logit], dn_art)[0]) if (dn_art and dn_logit is not None) else None
        rs_cal = float(apply_calibration([rs_logit], rs_art)[0]) if (rs_art and rs_logit is not None) else None

        dn_scores = {
            "Pneumothorax": dn_op,
            "Pleural Effusion": float(r["dn_effusion_op_norm"]) if r.get("dn_effusion_op_norm") else None,
            "Edema": float(r["dn_edema_op_norm"]) if r.get("dn_edema_op_norm") else None,
        }
        rs_scores = {
            "Pneumothorax": rs_op,
            "Pleural Effusion": float(r["rn_effusion_op_norm"]) if r.get("rn_effusion_op_norm") else None,
            "Edema": float(r["rn_edema_op_norm"]) if r.get("rn_edema_op_norm") else None,
        }
        model_ev = build_model_evidence(
            {"name": "densenet121-res224-chex", "status": r.get("status", "available"),
             "scores": {k: v for k, v in dn_scores.items() if v is not None}},
            [{"name": "resnet50-res512-all", "status": r.get("status", "available"),
              "scores": {k: v for k, v in rs_scores.items() if v is not None}}],
        )

        elig = evaluate_queue_eligibility(
            pneumothorax_score=dn_op,
            threshold=settings.VIGIL_FLAG_THRESHOLD,
            prediction_status=r.get("status", "available"),
            region_confirmed_chest=True,
            quality_warnings=[],
            shift_status=r.get("shift_status") or "Unavailable",
            model_evidence=model_ev,
            needs_manual_review=bool(model_ev.get("review_reasons")),
            mode=mode,
            calibrated_primary=dn_cal,
            calibrated_secondary=rs_cal,
            calibrated_primary_threshold=dn_th,
            calibrated_secondary_threshold=rs_th,
        )

        is_pos = int(r["pneumothorax_binary"]) == 1
        records.append({
            "case_code": r["image_id"],
            "arrival_rank": idx + 1,
            "score": dn_op,
            "calibrated_score": round(dn_cal, 4) if dn_cal is not None else None,
            "flagged": elig["ai_promotion_eligible"],
            "blocked_reason": elig["blocked_reason"],
            "manual_review_required": elig["manual_review_required"],
            "clinical_priority": "unassigned",
            "manual_priority": False,
            "urgent": False,
            "has_gt": True,
            "gt_pos": is_pos,
        })

    th_used = dn_th if mode == "research_calibrated_pneumo" else settings.VIGIL_FLAG_THRESHOLD
    fifo_order, fifo_b, fifo_r = _simulate_policy(records, 0, th_used)
    flags_order, flags_b, flags_r = _simulate_policy(records, None, th_used)
    vigil_order, vigil_b, vigil_r = _simulate_policy(records, effective_cap, th_used)

    def summarize(name: str, order: list[str], bmap: dict[str, int], rmap: dict[str, int], c_limit: Optional[int]) -> dict:
        flagged_ranks = [rmap[r["case_code"]] for r in records if r["flagged"]]
        pos_ranks = [rmap[r["case_code"]] for r in records if r["gt_pos"]]
        mean_flagged = round(sum(flagged_ranks) / len(flagged_ranks), 2) if flagged_ranks else None
        mean_pos = round(sum(pos_ranks) / len(pos_ranks), 2) if pos_ranks else None
        max_disp = max((abs(rmap[r["case_code"]] - r["arrival_rank"]) for r in records), default=0)
        prot_cnt = 0 if c_limit is None else sum(1 for v in bmap.values() if v >= c_limit and c_limit > 0)
        return {
            "policy_name": name,
            "order": order,
            "max_bypasses": max(bmap.values(), default=0),
            "protected_count": prot_cnt,
            "max_displacement": max_disp,
            "flagged_mean_rank": mean_flagged,
            "positive_mean_rank": mean_pos,
        }

    # Count how many times VIGIL stopped promotion due to bypass protection
    protection_stops = 0
    pool = [QueueCase(r["case_code"], 0, r["flagged"], False, 0) for r in records]
    while pool:
        idx, reason = choose(pool, 0, "vigil", effective_cap, float("inf"))
        if reason == "bypass":
            protection_stops += 1
        for i in displaced_indices(pool, idx, reason):
            pool[i].bypasses += 1
        pool.pop(idx)

    rows_out = [
        {
            "case_code": r["case_code"],
            "arrival_rank": r["arrival_rank"],
            "fifo_rank": fifo_r[r["case_code"]],
            "flags_first_rank": flags_r[r["case_code"]],
            "vigil_rank": vigil_r[r["case_code"]],
            "positions_gained": fifo_r[r["case_code"]] - vigil_r[r["case_code"]],
            "vigil_bypasses": vigil_b[r["case_code"]],
            "pneumothorax_score": r["score"],
            "calibrated_score": r["calibrated_score"],
            "is_flagged": r["flagged"],
            "is_protected": effective_cap > 0 and vigil_b[r["case_code"]] >= effective_cap,
            "protection_reason": "bypass" if (effective_cap > 0 and vigil_b[r["case_code"]] >= effective_cap) else None,
            "blocked_reason": r["blocked_reason"],
            "manual_review_required": r["manual_review_required"],
            "clinical_priority": "unassigned",
            "ground_truth_positive": r["gt_pos"],
        }
        for r in records
    ]

    pos_promoted = sum(1 for r in rows_out if r["ground_truth_positive"] and r["is_flagged"])
    neg_promoted = sum(1 for r in rows_out if not r["ground_truth_positive"] and r["is_flagged"])

    return {
        "dataset_name": f"NIH ChestX-ray14 ({split}, retrospective rank replay)",
        "split": split,
        "mode": mode,
        "replay_type": "retrospective_rank_replay",
        "total_cases": len(records),
        "bypass_cap": effective_cap,
        "flag_threshold": round(th_used, 4),
        "has_ground_truth": True,
        "eligible_count": sum(1 for r in records if r["flagged"]),
        "positive_count": sum(1 for r in records if r["gt_pos"]),
        "negative_count": sum(1 for r in records if not r["gt_pos"]),
        "positive_promoted_count": pos_promoted,
        "negative_promoted_count": neg_promoted,
        "protection_blocked_displacements": protection_stops,
        "policies": [
            summarize("Arrival order (FIFO)", fifo_order, fifo_b, fifo_r, 0),
            summarize("Model flags first", flags_order, flags_b, flags_r, None),
            summarize(f"VIGIL · cap {effective_cap}", vigil_order, vigil_b, vigil_r, effective_cap),
        ],
        "rows": rows_out,
    }
