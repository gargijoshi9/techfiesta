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
        "distribution_unfamiliar": shift_status == "Unfamiliarity warning",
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
