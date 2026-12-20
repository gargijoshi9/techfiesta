"""
Build L2-normalized penultimate-layer reference embeddings from data/reference/
and compute leave-one-out k-NN cosine distance threshold (95th percentile).
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings
from app.services.distribution_shift import KNN_K, MIN_REFERENCE_COUNT
from app.services.inference import model_service
from app.services.preprocessing import preprocess_radiograph


def prepare() -> None:
    ref_dir = settings.VIGIL_DATA_DIR / "reference"
    out_file = ref_dir / "reference_embeddings.npz"
    image_files = sorted(
        p for p in ref_dir.iterdir()
        if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg"}
    )

    if len(image_files) < MIN_REFERENCE_COUNT:
        print(f"Reference data insufficient ({len(image_files)} < {MIN_REFERENCE_COUNT}). Skipping.")
        return

    model_service.load()
    if not model_service.loaded:
        print(f"Model unavailable: {model_service.load_error}")
        return

    embs = []
    names = []
    for p in image_files:
        try:
            with Image.open(p) as img:
                prep = preprocess_radiograph(img.convert("L"))
            inf = model_service.predict(prep)
            if inf.status == "available" and inf.embedding is not None:
                vec = inf.embedding.numpy().astype(np.float32)
                norm = float(np.linalg.norm(vec))
                if norm > 1e-8:
                    embs.append(vec / norm)
                    names.append(p.name)
        except Exception as exc:
            print(f"[SKIP] {p.name}: {exc}")

    if len(embs) < MIN_REFERENCE_COUNT:
        print(f"Valid reference embeddings insufficient ({len(embs)} < {MIN_REFERENCE_COUNT}).")
        return

    mat = np.vstack(embs).astype(np.float32)
    n = mat.shape[0]
    k = min(KNN_K, n - 1)
    loo_dists = []
    for i in range(n):
        others = np.delete(mat, i, axis=0)
        sims = others @ mat[i]
        dists = np.clip(1.0 - sims, 0.0, 2.0)
        loo_dists.append(float(np.mean(np.sort(dists)[:k])))

    threshold = float(np.percentile(loo_dists, 95))
    np.savez(
        out_file,
        embeddings=mat,
        filenames=np.array(names),
        loo_distances=np.array(loo_dists, dtype=np.float32),
        threshold=np.array([threshold], dtype=np.float32),
    )
    print(f"Saved {n} reference embeddings to {out_file}. LOO 95th-pct threshold = {threshold:.4f}")


if __name__ == "__main__":
    prepare()
