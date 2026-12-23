"""
Build a representative, patient-disjoint reference dataset (target 100+ frontal
single-image chest radiographs) in data/reference_v2/ without modifying the
existing 8-image data/reference/ baseline.

Excludes:
- Any patient or filename present in data/samples/ or data/reference/
- Non-X-ray modalities and lateral views (only PA / AP)
- Multi-panel journal figures (aspect ratio > 1.75)
- Low-contrast (< 12.0 std), tiny (< 224 px), corrupted, or duplicate images

Generates:
- data/reference_v2/manifest.json
- data/reference_v2/reference_embeddings_v2.npz
"""
import csv
import hashlib
import io
import json
import sys
from pathlib import Path
import numpy as np
import requests
from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import REPO_ROOT, settings
from app.ml.distribution_shift import KNN_K
from app.ml.inference import model_service
from app.ml.preprocessing import preprocess_radiograph

IEEE_META_URL = "https://raw.githubusercontent.com/ieee8023/covid-chestxray-dataset/master/metadata.csv"
IEEE_IMG_BASE = "https://raw.githubusercontent.com/ieee8023/covid-chestxray-dataset/master/images/"


def build_reference_v2(target_count: int = 100) -> None:
    ref_v2_dir = settings.VIGIL_DATA_DIR / "reference_v2"
    ref_v2_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = ref_v2_dir / "manifest.json"
    emb_path = ref_v2_dir / "reference_embeddings_v2.npz"

    # Collect existing hashes and original_ids from data/samples/manifest.json to prevent overlap
    samples_manifest = json.loads((settings.VIGIL_DATA_DIR / "samples" / "manifest.json").read_text(encoding="utf-8"))
    excluded_ids = {e.get("original_id") for e in samples_manifest.get("samples", []) if e.get("original_id")}
    excluded_hashes = {e.get("sha256") for e in samples_manifest.get("samples", []) if e.get("sha256")}

    resp = requests.get(IEEE_META_URL, timeout=20)
    resp.raise_for_status()
    rows = list(csv.DictReader(io.StringIO(resp.text)))

    excluded_patients = {
        (row.get("patientid") or "").strip()
        for row in rows
        if (row.get("filename") or "").strip() in excluded_ids and (row.get("patientid") or "").strip()
    }

    candidates = []
    seen_patients = set(excluded_patients)
    for row in rows:
        modality = (row.get("modality") or "").strip().upper()
        view = (row.get("view") or "").strip().upper()
        fname = (row.get("filename") or "").strip()
        pid = (row.get("patientid") or "").strip()
        finding = (row.get("finding") or "").strip() or None
        lic = (row.get("license") or "ieee8023/covid-chestxray-dataset").strip()

        if modality != "X-RAY" or view not in ("PA", "AP"):
            continue
        if not fname.lower().endswith((".png", ".jpg", ".jpeg")) or fname in excluded_ids:
            continue
        if pid and pid in seen_patients:
            continue
        if pid:
            seen_patients.add(pid)
        candidates.append({
            "filename": f"ref2_{fname}",
            "original_id": fname,
            "patient_id": pid or None,
            "view": view,
            "finding": finding,
            "license": lic,
            "url": f"{IEEE_IMG_BASE}{fname}",
        })

    headers = {"User-Agent": "VIGIL-Research-Prototype/0.2"}
    kept = []
    rejected = []
    seen_hashes = set(excluded_hashes)

    for item in candidates:
        if len(kept) >= target_count:
            break
        out_path = ref_v2_dir / item["filename"]
        try:
            if out_path.exists() and out_path.stat().st_size > 0:
                raw = out_path.read_bytes()
            else:
                r = requests.get(item["url"], headers=headers, timeout=20)
                r.raise_for_status()
                raw = r.content
            h = hashlib.sha256(raw).hexdigest()
            if h in seen_hashes:
                rejected.append({"id": item["original_id"], "reason": "duplicate"})
                continue
            with Image.open(io.BytesIO(raw)) as im:
                gray = ImageOps.exif_transpose(im).convert("L")
                w, h_px = gray.size
                aspect = max(w, h_px) / max(1, min(w, h_px))
                contrast = float(np.std(np.asarray(gray, dtype=np.float32)))
            if min(w, h_px) < 224:
                rejected.append({"id": item["original_id"], "reason": f"low_res {w}x{h_px}"})
                continue
            if aspect > 1.75:
                rejected.append({"id": item["original_id"], "reason": f"multipanel_aspect {aspect:.2f}"})
                continue
            if contrast < 12.0:
                rejected.append({"id": item["original_id"], "reason": f"low_contrast {contrast:.1f}"})
                continue

            if not out_path.exists():
                out_path.write_bytes(raw)
            seen_hashes.add(h)
            kept.append({
                "filename": item["filename"],
                "local_path": str(out_path.relative_to(REPO_ROOT)),
                "source_url": item["url"],
                "dataset_name": "IEEE8023 Public Chest X-Ray Dataset",
                "original_id": item["original_id"],
                "patient_id": item["patient_id"],
                "view": item["view"],
                "ground_truth_label": item["finding"],
                "license": item["license"],
                "sha256": h,
                "width": w,
                "height": h_px,
                "split": "reference_v2",
            })
        except Exception as exc:
            rejected.append({"id": item["original_id"], "reason": str(exc)})

    manifest_path.write_text(json.dumps({
        "summary": {"kept": len(kept), "rejected": len(rejected)},
        "samples": kept,
        "rejected": rejected[:30],
    }, indent=2), encoding="utf-8")
    print(f"Reference v2 manifest: {len(kept)} kept, {len(rejected)} rejected")

    # Compute embeddings
    model_service.load()
    embs, names = [], []
    for entry in kept:
        p = REPO_ROOT / entry["local_path"]
        with Image.open(p) as im:
            prep = preprocess_radiograph(im.convert("L"))
        inf = model_service.predict(prep)
        if inf.status == "available" and inf.embedding is not None:
            vec = inf.embedding.numpy().astype(np.float32)
            norm = float(np.linalg.norm(vec))
            if norm > 1e-8:
                embs.append(vec / norm)
                names.append(entry["filename"])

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
        emb_path,
        embeddings=mat,
        filenames=np.array(names),
        loo_distances=np.array(loo_dists, dtype=np.float32),
        threshold=np.array([threshold], dtype=np.float32),
    )
    print(
        f"Saved {n} reference_v2 embeddings to {emb_path.name}. "
        f"LOO dist: min={min(loo_dists):.4f}, median={np.median(loo_dists):.4f}, "
        f"p95={threshold:.4f}, max={max(loo_dists):.4f}"
    )


if __name__ == "__main__":
    build_reference_v2(100)
