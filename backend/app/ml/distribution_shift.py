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


def _reference_file() -> Path:
    return settings.VIGIL_DATA_DIR / "reference" / "reference_embeddings.npz"


def check_distribution_shift(embedding: Optional[torch.Tensor]) -> ShiftResult:
    """
    Compare L2-normalized penultimate-layer embedding against reference
    embeddings using k-NN cosine distance.
    """
    ref_path = _reference_file()
    if embedding is None or not ref_path.exists():
        return ShiftResult(
            status="Reference data insufficient",
            distance=None,
            reference_size=0,
            threshold=None,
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
        )

    ref_size = int(ref_embs.shape[0])
    if ref_size < MIN_REFERENCE_COUNT:
        return ShiftResult(
            status="Reference data insufficient",
            distance=None,
            reference_size=ref_size,
            threshold=threshold,
        )

    vec = embedding.detach().cpu().numpy().astype(np.float32)
    norm = float(np.linalg.norm(vec))
    if norm <= 1e-8:
        return ShiftResult(
            status="Reference data insufficient",
            distance=None,
            reference_size=ref_size,
            threshold=threshold,
        )
    vec = vec / norm

    # Cosine similarity -> cosine distance = 1 - sim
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
    )
