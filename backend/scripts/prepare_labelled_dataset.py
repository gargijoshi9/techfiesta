"""
Validate raw labelled radiographs (including optional DICOM MONOCHROME1 handling),
deduplicate against reference/sample datasets, and create reproducible
patient-level splits:
  - data/labelled/calibration/ (target 200)
  - data/labelled/evaluation/  (target 500)
  - data/labelled/demonstration/ (target 40)
  - data/labelled/manifest.csv
"""
import csv
import hashlib
import json
import random
import shutil
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import REPO_ROOT, settings


def load_image_grayscale(path: Path) -> Image.Image:
    """Decode PNG/JPEG or DICOM (with MONOCHROME1 inversion if pydicom is installed)."""
    if path.suffix.lower() == ".dcm":
        import pydicom

        ds = pydicom.dcmread(str(path))
        arr = ds.pixel_array.astype(np.float32)
        if getattr(ds, "PhotometricInterpretation", "") == "MONOCHROME1":
            arr = arr.max() - arr
        arr = arr - arr.min()
        mx = arr.max()
        if mx > 0:
            arr = (arr / mx) * 255.0
        return Image.fromarray(arr.astype(np.uint8), mode="L")

    with Image.open(path) as im:
        return ImageOps.exif_transpose(im).convert("L")


def _load_existing_hashes() -> set[str]:
    hashes: set[str] = set()
    for mpath in (
        settings.VIGIL_DATA_DIR / "samples" / "manifest.json",
        settings.VIGIL_DATA_DIR / "reference_v2" / "manifest.json",
    ):
        if mpath.exists():
            data = json.loads(mpath.read_text(encoding="utf-8"))
            for item in data.get("samples", []):
                if item.get("sha256"):
                    hashes.add(item["sha256"])
    for p in (settings.VIGIL_DATA_DIR / "reference").glob("*"):
        if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg"}:
            hashes.add(hashlib.sha256(p.read_bytes()).hexdigest())
    return hashes


def main(seed: int = 2027, cal_n: int = 200, eval_n: int = 500, demo_n: int = 40) -> None:
    labelled_dir = settings.VIGIL_DATA_DIR / "labelled"
    raw_manifest_path = labelled_dir / "raw" / "raw_manifest.csv"
    if not raw_manifest_path.exists():
        raise FileNotFoundError(f"Missing {raw_manifest_path}. Run download_labelled_dataset.py first.")

    with raw_manifest_path.open("r", encoding="utf-8") as f:
        raw_rows = list(csv.DictReader(f))

    existing_hashes = _load_existing_hashes()
    seen_hashes: set[str] = set(existing_hashes)
    valid_rows = []
    rejected = 0

    for row in raw_rows:
        src_path = REPO_ROOT / row["local_path"]
        if not src_path.exists():
            rejected += 1
            continue
        sha = row["sha256"]
        if sha in seen_hashes:
            rejected += 1
            continue
        view = (row.get("view_position") or "").strip().upper()
        if view not in ("PA", "AP"):
            rejected += 1
            continue
        if row.get("pneumothorax_binary") not in ("0", "1"):
            rejected += 1
            continue
        try:
            gray = load_image_grayscale(src_path)
            w, h = gray.size
            aspect = max(w, h) / max(1, min(w, h))
            contrast = float(np.std(np.asarray(gray, dtype=np.float32)))
            if min(w, h) < 224 or aspect > 1.75 or contrast < 12.0:
                rejected += 1
                continue
        except Exception:
            rejected += 1
            continue

        seen_hashes.add(sha)
        valid_rows.append({
            **row,
            "width": w,
            "height": h,
            "src_path": src_path,
        })

    pos_rows = [r for r in valid_rows if r["pneumothorax_binary"] == "1"]
    neg_rows = [r for r in valid_rows if r["pneumothorax_binary"] == "0"]

    rng = random.Random(seed)
    rng.shuffle(pos_rows)
    rng.shuffle(neg_rows)

    total_pos = len(pos_rows)
    total_neg = len(neg_rows)
    print(f"Validated {len(valid_rows)} images ({total_pos} pos, {total_neg} neg); rejected {rejected}.")

    # Proportional stratified allocation across calibration (200), evaluation (500), demonstration (40)
    total_target = cal_n + eval_n + demo_n
    cal_pos = min(total_pos, max(1, round(total_pos * (cal_n / total_target))))
    demo_pos = min(total_pos - cal_pos, max(1, round(total_pos * (demo_n / total_target))))
    eval_pos = total_pos - cal_pos - demo_pos

    cal_neg = min(total_neg, cal_n - cal_pos)
    demo_neg = min(total_neg - cal_neg, demo_n - demo_pos)
    eval_neg = min(total_neg - cal_neg - demo_neg, eval_n - eval_pos)

    splits = {
        "calibration": pos_rows[:cal_pos] + neg_rows[:cal_neg],
        "evaluation": pos_rows[cal_pos : cal_pos + eval_pos] + neg_rows[cal_neg : cal_neg + eval_neg],
        "demonstration": pos_rows[cal_pos + eval_pos :] + neg_rows[cal_neg + eval_neg : cal_neg + eval_neg + demo_neg],
    }

    manifest_rows = []
    fieldnames = [
        "image_id", "dataset_source", "original_label", "pneumothorax_binary",
        "patient_id", "width", "height", "view_position", "sha256",
        "split", "local_path", "license",
    ]

    for split_name, items in splits.items():
        rng.shuffle(items)
        split_dir = labelled_dir / split_name
        img_dir = split_dir / "images"
        img_dir.mkdir(parents=True, exist_ok=True)
        # Clear old split symlinks/copies cleanly before regenerating deterministic split
        for old in img_dir.glob("*"):
            if old.is_file():
                old.unlink()

        split_records = []
        for item in items:
            dst = img_dir / item["src_path"].name
            shutil.copy2(item["src_path"], dst)
            rec = {
                "image_id": item["image_id"],
                "dataset_source": item["dataset_source"],
                "original_label": item["original_label"],
                "pneumothorax_binary": item["pneumothorax_binary"],
                "patient_id": item["patient_id"],
                "width": item["width"],
                "height": item["height"],
                "view_position": item["view_position"],
                "sha256": item["sha256"],
                "split": split_name,
                "local_path": str(dst.relative_to(REPO_ROOT)),
                "license": item["license"],
            }
            split_records.append(rec)
            manifest_rows.append(rec)

        with (split_dir / "labels.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            w.writerows(split_records)
        pos_c = sum(1 for r in split_records if r["pneumothorax_binary"] == "1")
        print(f"  Split {split_name:14s}: total={len(split_records):3d} (pos={pos_c}, neg={len(split_records)-pos_c})")

    with (labelled_dir / "manifest.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(manifest_rows)
    print(f"Saved combined manifest: {labelled_dir / 'manifest.csv'} ({len(manifest_rows)} rows)")


if __name__ == "__main__":
    main()
