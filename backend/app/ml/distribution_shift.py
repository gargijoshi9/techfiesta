import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
import numpy as np
import torch

from ..core.config import settings


MIN_REFERENCE_COUNT = 5
KNN_K = 3


@dataclass
class ShiftResult:
    status: str  # Reference data insufficient | Within reference | Unfamiliarity warning
    distance: Optional[float]
    reference_size: int
    threshold: Optional[float]
    reference_version: str = "v2"


def active_reference_version(override: Optional[str] = None) -> str:
    ver = (override or os.environ.get("REFERENCE_VERSION") or settings.REFERENCE_VERSION or "v2").strip().lower()
    if ver not in ("v1", "v2"):
        return "v2"
    return ver


def _reference_file(version: Optional[str] = None) -> Path:
    ver = active_reference_version(version)
    if ver == "v1":
        return settings.VIGIL_DATA_DIR / "reference" / "reference_embeddings.npz"
    return settings.VIGIL_DATA_DIR / "reference_v2" / "reference_embeddings_v2.npz"


def get_reference_info(version: Optional[str] = None) -> dict:
    ver = active_reference_version(version)
    ref = _reference_file(ver)
    if not ref.exists():
        return {"version": ver, "size": 0, "threshold": None}
    try:
        data = np.load(ref)
        size = int(data["embeddings"].shape[0])
        threshold = round(float(data["threshold"][0]), 4) if "threshold" in data else None
        return {"version": ver, "size": size, "threshold": threshold}
    except Exception:
        return {"version": ver, "size": 0, "threshold": None}


def check_distribution_shift(
    embedding: Optional[torch.Tensor],
    reference_version: Optional[str] = None,
) -> ShiftResult:
    """
    Compare L2-normalized penultimate-layer embedding against the selected
    reference embedding version (v1 or v2) using k-NN cosine distance.
    """
    ver = active_reference_version(reference_version)
    ref_path = _reference_file(ver)
    if embedding is None or not ref_path.exists():
        return ShiftResult(
            status="Reference data insufficient",
            distance=None,
            reference_size=0,
            threshold=None,
            reference_version=ver,
        )

    try:
        data = np.load(ref_path)
        ref_embs = data["embeddings"].astype(np.float32)  # (N, D) normalized
        threshold = float(data["threshold"][0]) if "threshold" in data else None
    except Exception:
        return ShiftResult(
            status="Reference data insufficient",
            distance=None,
            reference_size=0,
            threshold=None,
            reference_version=ver,
        )

    ref_size = int(ref_embs.shape[0])
    if ref_size < MIN_REFERENCE_COUNT:
        return ShiftResult(
            status="Reference data insufficient",
            distance=None,
            reference_size=ref_size,
            threshold=threshold,
            reference_version=ver,
        )

    vec = embedding.detach().cpu().numpy().astype(np.float32)
    norm = float(np.linalg.norm(vec))
    if norm <= 1e-8:
        return ShiftResult(
            status="Reference data insufficient",
            distance=None,
            reference_size=ref_size,
            threshold=threshold,
            reference_version=ver,
        )
    vec = vec / norm

    sims = ref_embs @ vec
    dists = np.clip(1.0 - sims, 0.0, 2.0)
    k = min(KNN_K, ref_size)
    knn_dist = float(np.mean(np.sort(dists)[:k]))

    if threshold is not None and knn_dist > threshold:
        status = "Unfamiliarity warning"
    else:
        status = "Within reference"

    return ShiftResult(
        status=status,
        distance=round(knn_dist, 4),
        reference_size=ref_size,
        threshold=round(threshold, 4) if threshold is not None else None,
        reference_version=ver,
    )
