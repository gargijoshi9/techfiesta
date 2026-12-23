"""
Validate data/labelled/ splits, hashes, patient-level disjointness,
class balance, reference dataset preservation, and inference compatibility.
"""
import csv
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import REPO_ROOT, settings
from app.ml.inference import model_service
from app.ml.preprocessing import preprocess_radiograph


def main() -> None:
    labelled_dir = settings.VIGIL_DATA_DIR / "labelled"
    manifest_path = labelled_dir / "manifest.csv"
    assert manifest_path.exists(), f"Missing {manifest_path}"

    with manifest_path.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) > 0, "Manifest is empty"

    split_hashes: dict[str, set[str]] = defaultdict(set)
    split_patients: dict[str, set[str]] = defaultdict(set)
    split_counts: dict[str, dict[str, int]] = defaultdict(lambda: {"pos": 0, "neg": 0})
    all_hashes: set[str] = set()

    for r in rows:
        p = REPO_ROOT / r["local_path"]
        assert p.exists() and p.is_file(), f"Missing image: {p}"
        sha = hashlib.sha256(p.read_bytes()).hexdigest()
        assert sha == r["sha256"], f"SHA mismatch on {p}"
        assert sha not in all_hashes, f"Duplicate image hash across manifest: {sha}"
        all_hashes.add(sha)

        with Image.open(p) as im:
            im.verify()

        sp = r["split"]
        split_hashes[sp].add(sha)
        split_patients[sp].add(r["patient_id"])
        if r["pneumothorax_binary"] == "1":
            split_counts[sp]["pos"] += 1
        elif r["pneumothorax_binary"] == "0":
            split_counts[sp]["neg"] += 1
        else:
            raise AssertionError(f"Invalid binary label on {r['image_id']}")

    # Check zero patient overlap across splits
    splits = list(split_patients.keys())
    for i in range(len(splits)):
        for j in range(i + 1, len(splits)):
            overlap = split_patients[splits[i]] & split_patients[splits[j]]
            assert not overlap, f"Patient overlap between {splits[i]} and {splits[j]}: {overlap}"

    # Check both classes present in every split
    for sp, counts in split_counts.items():
        assert counts["pos"] > 0 and counts["neg"] > 0, f"Split {sp} missing class: {counts}"

    # Check zero overlap with reference_v2 and samples
    for mpath in (
        settings.VIGIL_DATA_DIR / "samples" / "manifest.json",
        settings.VIGIL_DATA_DIR / "reference_v2" / "manifest.json",
    ):
        data = json.loads(mpath.read_text(encoding="utf-8"))
        ref_hashes = {e["sha256"] for e in data.get("samples", []) if e.get("sha256")}
        assert not (all_hashes & ref_hashes), f"Hash overlap with {mpath.name}"

    print("Dataset validation PASSED:")
    for sp in ("calibration", "evaluation", "demonstration"):
        c = split_counts[sp]
        print(f"  {sp:14s}: total={c['pos']+c['neg']} (pos={c['pos']}, neg={c['neg']}, unique_patients={len(split_patients[sp])})")

    # Small inference compatibility check on 2 pos + 2 neg from evaluation split
    model_service.load()
    eval_rows = [r for r in rows if r["split"] == "evaluation"]
    sample_pos = [r for r in eval_rows if r["pneumothorax_binary"] == "1"][:2]
    sample_neg = [r for r in eval_rows if r["pneumothorax_binary"] == "0"][:2]
    print("\nInference compatibility check (no threshold tuning):")
    for r in sample_pos + sample_neg:
        with Image.open(REPO_ROOT / r["local_path"]) as im:
            prep = preprocess_radiograph(im.convert("L"))
        inf = model_service.predict(prep)
        assert inf.status == "available" and inf.pneumothorax_score is not None
        print(f"  {r['image_id']} (gt={r['pneumothorax_binary']}, label={r['original_label']}): score={inf.pneumothorax_score:.4f}, latency={inf.latency_ms}ms")


if __name__ == "__main__":
    main()
