"""Research-only cross-model agreement. No clinical probability or urgency claims."""
import math

FINDINGS = ("Pneumothorax", "Pleural Effusion", "Edema")


def valid_score(value):
    return isinstance(value, (int, float)) and math.isfinite(value) and 0 <= value <= 1


def build_model_evidence(primary, secondary, threshold=0.5, max_spread=0.25):
    """Compare operating-point scores without averaging incompatible checkpoints."""
    if not 0 < threshold < 1 or not 0 < max_spread <= 1:
        raise ValueError("Invalid research comparison thresholds")
    models = [
        {**m, "scores": {name: float(value) for name, value in m.get("scores", {}).items()
                         if valid_score(value)} if m["status"] == "available" else {}}
        for m in [primary, *secondary]
    ]
    if len({m["name"] for m in models}) != len(models):
        raise ValueError("Model identifiers must be unique")
    results = {}
    reasons = []
    for finding in FINDINGS:
        scores = {
            m["name"]: float(m["scores"][finding])
            for m in models
            if m["status"] == "available" and valid_score(m.get("scores", {}).get(finding))
        }
        spread = max(scores.values()) - min(scores.values()) if len(scores) >= 2 else None
        disagreement = len(scores) >= 2 and (
            len({s >= threshold for s in scores.values()}) > 1 or spread >= max_spread
        )
        status = "disagreement" if disagreement else (
            "agreement" if len(scores) == len(models) and len(scores) >= 2 else "insufficient_models"
        )
        if status != "agreement":
            reasons.append(f"{finding}: {status.replace('_', ' ')}")
        results[finding] = {
            "scores": scores, "spread": round(spread, 4) if spread is not None else None,
            "status": status,
        }
    return {
        "models": models, "findings": results, "review_reasons": reasons,
        "comparison_threshold": threshold, "spread_threshold": max_spread,
        "score_semantics": "Uncalibrated checkpoint-specific scores; agreement is an experimental heuristic.",
    }


def classify_reliability_gates(
    *,
    quality_warnings: list[str] | None,
    region_confirmed_chest: bool,
    shift_status: str,
    model_evidence: dict | None,
    prediction_status: str,
    clinician_requested: bool = False,
) -> dict[str, bool]:
    """
    Separate reliability concerns into distinct flags without altering
    examination-level safety behaviour.
    """
    findings = (model_evidence or {}).get("findings") or {}
    pneumo_status = (findings.get("Pneumothorax") or {}).get("status")
    other_disagree = any(
        (findings.get(f) or {}).get("status") == "disagreement"
        for f in FINDINGS
        if f != "Pneumothorax"
    )
    missing_evidence = (
        prediction_status != "available"
        or not model_evidence
        or pneumo_status == "insufficient_models"
    )
    return {
        "image_quality_issue": bool(quality_warnings),
        "region_ineligible": not region_confirmed_chest,
        "distribution_unfamiliar": shift_status in ("Unfamiliarity warning", "Unavailable"),
        "missing_prediction_evidence": missing_evidence,
        "pneumothorax_disagreement": pneumo_status == "disagreement",
        "other_pathology_disagreement": other_disagree,
        "clinician_requested_review": clinician_requested,
    }


def experimental_finding_specific_eligible(
    *,
    pneumothorax_score: float | None,
    threshold: float,
    gates: dict[str, bool],
) -> bool:
    """
    Experimental gate: only Pneumothorax-specific reliability (plus quality,
    region, shift, missing evidence, and clinician request) blocks routine
    Pneumothorax promotion; unrelated Edema/Effusion disagreement does not.
    Not activated in the live scheduler.
    """
    if pneumothorax_score is None or pneumothorax_score < threshold:
        return False
    blocking = (
        gates["image_quality_issue"]
        or gates["region_ineligible"]
        or gates["distribution_unfamiliar"]
        or gates["missing_prediction_evidence"]
        or gates["pneumothorax_disagreement"]
        or gates["clinician_requested_review"]
    )
    return not blocking


def compare_calibrated_pneumothorax(
    primary_prob: float | None,
    secondary_prob: float | None,
    primary_threshold: float,
    secondary_threshold: float,
    max_spread: float = 0.25,
) -> tuple[str, float | None]:
    """
    Compare independently calibrated Pneumothorax probabilities using each
    model's own frozen threshold (never raw TorchXRayVision op_norm scales).
    Returns (status, spread).
    """
    if not valid_score(primary_prob) or not valid_score(secondary_prob):
        return "insufficient_models", None
    spread = round(abs(float(primary_prob) - float(secondary_prob)), 4)
    same_side = (float(primary_prob) >= primary_threshold) == (float(secondary_prob) >= secondary_threshold)
    if same_side and spread < max_spread:
        return "agreement", spread
    return "disagreement", spread


def evaluate_queue_eligibility(
    *,
    pneumothorax_score: float | None,
    threshold: float,
    prediction_status: str,
    region_confirmed_chest: bool,
    quality_warnings: list[str] | None = None,
    shift_status: str = "Within reference",
    model_evidence: dict | None = None,
    needs_manual_review: bool = False,
    clinician_requested: bool = False,
    mode: str = "live_global",
    calibrated_primary: float | None = None,
    calibrated_secondary: float | None = None,
    calibrated_primary_threshold: float | None = None,
    calibrated_secondary_threshold: float | None = None,
    calibrated_max_spread: float = 0.25,
) -> dict:
    """
    Centralized eligibility evaluator shared by live scheduling, queue comparison,
    and demonstration scripts. Separates reliability gates from AI promotion.
    """
    gates = classify_reliability_gates(
        quality_warnings=quality_warnings,
        region_confirmed_chest=region_confirmed_chest,
        shift_status=shift_status,
        model_evidence=model_evidence,
        prediction_status=prediction_status,
        clinician_requested=clinician_requested,
    )

    if mode == "research_calibrated_pneumo":
        score_used = calibrated_primary if valid_score(calibrated_primary) else None
        th_used = float(calibrated_primary_threshold if calibrated_primary_threshold is not None else threshold)
        if valid_score(calibrated_primary) and valid_score(calibrated_secondary):
            sec_th = float(calibrated_secondary_threshold if calibrated_secondary_threshold is not None else th_used)
            p_status, _ = compare_calibrated_pneumothorax(
                calibrated_primary, calibrated_secondary, th_used, sec_th, calibrated_max_spread
            )
            gates["pneumothorax_disagreement"] = p_status == "disagreement"
            gates["missing_prediction_evidence"] = prediction_status != "available"
        else:
            gates["missing_prediction_evidence"] = True
        manual_review_req = (
            gates["image_quality_failure"]
            if "image_quality_failure" in gates
            else gates["image_quality_issue"]
        )
        manual_review_req = (
            gates["image_quality_issue"]
            or gates["region_ineligible"]
            or gates["distribution_unfamiliar"]
            or gates["missing_prediction_evidence"]
            or gates["pneumothorax_disagreement"]
            or gates["clinician_requested_review"]
        )
    else:
        score_used = float(pneumothorax_score) if valid_score(pneumothorax_score) else None
        th_used = float(threshold)
        manual_review_req = bool(
            needs_manual_review
            or prediction_status != "available"
            or gates["image_quality_issue"]
            or gates["region_ineligible"]
            or gates["distribution_unfamiliar"]
            or gates["pneumothorax_disagreement"]
            or gates["other_pathology_disagreement"]
            or gates["clinician_requested_review"]
        )

    blocked_reason = None
    if gates["region_ineligible"]:
        blocked_reason = "Anatomy not confirmed chest"
    elif gates["missing_prediction_evidence"] or score_used is None:
        blocked_reason = "Missing prediction evidence"
    elif gates["image_quality_issue"]:
        blocked_reason = "Image quality warning"
    elif gates["distribution_unfamiliar"]:
        blocked_reason = (
            "Distribution shift evidence unavailable"
            if shift_status == "Unavailable"
            else "Distribution unfamiliarity warning"
        )
    elif gates["pneumothorax_disagreement"]:
        blocked_reason = "Pneumothorax cross-model disagreement"
    elif mode != "research_calibrated_pneumo" and gates["other_pathology_disagreement"]:
        blocked_reason = "Other finding disagreement (Edema / Pleural Effusion)"
    elif manual_review_req:
        blocked_reason = "Manual review required"
    elif score_used < th_used:
        blocked_reason = f"Score below threshold ({score_used:.3f} < {th_used:.3f})"

    eligible = blocked_reason is None and score_used is not None and score_used >= th_used
    return {
        "ai_promotion_eligible": eligible,
        "blocked_reason": blocked_reason,
        "score_used": round(score_used, 4) if score_used is not None else None,
        "threshold_used": round(th_used, 4),
        "mode": mode,
        "manual_review_required": manual_review_req,
        "gates": gates,
    }
