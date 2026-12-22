from dataclasses import dataclass
import math
from typing import Optional
import numpy as np
import torch

from .inference import VigilModelService
from .preprocessing import PreprocessResult


@dataclass
class UncertaintyResult:
    tta_mean_score: Optional[float]
    tta_std_score: Optional[float]
    tta_passes: int
    stability_label: str


def estimate_uncertainty_tta(
    service: VigilModelService,
    prep: PreprocessResult,
    target_finding: str = "Pneumothorax",
) -> UncertaintyResult:
    """
    Lightweight test-time augmentation (TTA) using small intensity/contrast
    perturbations ONLY (no horizontal flips, preserving anatomical laterality).
    Returns prediction stability proxy, NOT calibrated clinical confidence.
    """
    if not service.ensure_loaded() or service.model is None:
        return UncertaintyResult(None, None, 0, "Unavailable")
    if target_finding not in service.pathologies:
        return UncertaintyResult(None, None, 0, "Unavailable")

    idx = service.pathologies.index(target_finding)
    base = prep.tensor.to(service.device)

    # Documented small intensity perturbations in normalized [-1024, 1024] space
    variants = [
        base,
        torch.clamp(base * 0.95, -1024.0, 1024.0),
        torch.clamp(base * 1.05, -1024.0, 1024.0),
        torch.clamp(base + 40.0, -1024.0, 1024.0),
        torch.clamp(base - 40.0, -1024.0, 1024.0),
    ]

    scores: list[float] = []
    try:
        batch = torch.cat(variants, dim=0)
        with torch.no_grad():
            out = service.model(batch)
        for row in out:
            val = float(row[idx].detach().cpu().item())
            if math.isfinite(val) and 0 <= val <= 1:
                scores.append(val)
    except Exception:
        return UncertaintyResult(None, None, 0, "Unavailable")

    if len(scores) != len(variants):
        return UncertaintyResult(None, None, 0, "Unavailable")

    mean_s = float(np.mean(scores))
    std_s = float(np.std(scores))

    # Experimental stability thresholds (not clinically validated)
    if std_s <= 0.03:
        label = "Stable"
    elif std_s <= 0.08:
        label = "Moderate variability"
    else:
        label = "Unstable"

    return UncertaintyResult(
        tta_mean_score=round(mean_s, 4),
        tta_std_score=round(std_s, 4),
        tta_passes=len(scores),
        stability_label=label,
    )
