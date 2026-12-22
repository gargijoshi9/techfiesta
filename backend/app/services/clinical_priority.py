"""Clinician-controlled prototype priority, independent of model scores."""
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Literal

PriorityLevel = Literal["unassigned", "routine", "urgent", "emergency"]
LEVELS = ("unassigned", "routine", "urgent", "emergency")


@dataclass(frozen=True)
class PriorityState:
    level: PriorityLevel = "unassigned"
    reason: str | None = None
    updated_at: datetime | None = None
    acknowledged_at: datetime | None = None
    version: int = 0


def change_priority(state: PriorityState, level: PriorityLevel, reason: str,
                    now: datetime, expected_version: int) -> PriorityState:
    if expected_version != state.version:
        raise ValueError("Priority changed. Refresh before submitting again.")
    if level not in LEVELS:
        raise ValueError("Unknown priority level.")
    if level == state.level:
        raise ValueError("Select a different priority level.")
    reason = reason.strip()
    if not reason or len(reason) > 500:
        raise ValueError("Enter a reason of 1–500 characters.")
    return PriorityState(level, reason, now, None, state.version + 1)


def acknowledge_emergency(state: PriorityState, now: datetime, expected_version: int) -> PriorityState:
    if expected_version != state.version:
        raise ValueError("Priority changed. Refresh before submitting again.")
    if state.level != "emergency":
        raise ValueError("Only an active emergency can be acknowledged.")
    if state.acknowledged_at is not None:
        raise ValueError("Emergency has already been acknowledged.")
    return replace(state, acknowledged_at=now, version=state.version + 1)


def effective_level(level: str | None, legacy_emergency: bool) -> PriorityLevel:
    # Legacy boolean is preserved as an emergency signal; it is never inferred.
    if legacy_emergency:
        return "emergency"
    return level if level in LEVELS else "unassigned"


def review_advisories(prediction, quality_warnings: list[str] | None,
                      needs_manual_review: bool) -> list[str]:
    """Reliability and model evidence are advisory only; no clinical severity."""
    reasons = [str(w) for w in quality_warnings or []]
    if prediction is None or prediction.status != "available":
        reasons.append("Model prediction unavailable")
    else:
        evidence = prediction.model_evidence
        if not evidence:
            reasons.append("Cross-model evidence unavailable")
        else:
            reasons.extend(str(r) for r in evidence.get("review_reasons", []))
        if prediction.stability_label in (None, "Unstable", "Unavailable"):
            reasons.append("Prediction stability requires review")
        if prediction.shift_status != "Within reference":
            reasons.append("Reference distribution check requires review")
    if needs_manual_review:
        reasons.append("Manual review requested")
    return list(dict.fromkeys(reasons))
