"""
Acquire real, publicly available, de-identified frontal chest radiographs
for VIGIL research prototyping and reference distribution monitoring.

When data/samples/manifest.json is present (committed to the repository),
downloads the exact verified sample and reference files listed in the manifest
and verifies their SHA-256 hashes. Otherwise builds the source list from
TorchXRayVision public test images and IEEE8023 frontal chest X-rays.

Rerunning is idempotent and preserves existing local files.
"""
import csv
import hashlib
import io
import json
from pathlib import Path
import requests
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SAMPLES_DIR = ROOT / "data" / "samples"
REF_DIR = ROOT / "data" / "reference"
MANIFEST_PATH = SAMPLES_DIR / "manifest.json"

XRV_TESTS = [
    {
        "filename": "xrv_00000001_000.png",
        "url": "https://raw.githubusercontent.com/mlmed/torchxrayvision/master/tests/00000001_000.png",
        "dataset_name": "TorchXRayVision Public Test (NIH ChestX-ray8)",
        "original_id": "00000001_000",
        "ground_truth_label": None,
        "license": "NIH Clinical Center public research / TorchXRayVision Apache-2.0",
        "split": "sample",
    },
    {
        "filename": "xrv_00027426_000.png",
        "url": "https://raw.githubusercontent.com/mlmed/torchxrayvision/master/tests/00027426_000.png",
        "dataset_name": "TorchXRayVision Public Test (NIH ChestX-ray8)",
        "original_id": "00027426_000",
        "ground_truth_label": None,
        "license": "NIH Clinical Center public research / TorchXRayVision Apache-2.0",
        "split": "sample",
    },
    {
        "filename": "xrv_16747_3_1.jpg",
        "url": "https://raw.githubusercontent.com/mlmed/torchxrayvision/master/tests/16747_3_1.jpg",
        "dataset_name": "TorchXRayVision Public Test",
        "original_id": "16747_3_1",
        "ground_truth_label": None,
        "license": "TorchXRayVision Apache-2.0 public test sample",
        "split": "sample",
    },
    {
        "filename": "xrv_covid_19_pneumonia_58_prior.jpg",
        "url": "https://raw.githubusercontent.com/mlmed/torchxrayvision/master/tests/covid-19-pneumonia-58-prior.jpg",
        "dataset_name": "TorchXRayVision Public Test",
        "original_id": "covid-19-pneumonia-58-prior",
        "ground_truth_label": None,
        "license": "TorchXRayVision Apache-2.0 public test sample",
        "split": "sample",
    },
]

IEEE_META_URL = "https://raw.githubusercontent.com/ieee8023/covid-chestxray-dataset/master/metadata.csv"
IEEE_IMG_BASE = "https://raw.githubusercontent.com/ieee8023/covid-chestxray-dataset/master/images/"


def _build_source_list(sample_target: int = 10, ref_target: int = 8) -> list[dict]:
    sources = list(XRV_TESTS)
    try:
        resp = requests.get(IEEE_META_URL, timeout=15)
        resp.raise_for_status()
        reader = csv.DictReader(io.StringIO(resp.text))
        used_patients = set()
        sample_added = 0
        ref_added = 0

        for row in reader:
            view = (row.get("view") or "").strip().upper()
            modality = (row.get("modality") or "").strip().upper()
            fname = (row.get("filename") or "").strip()
            pid = (row.get("patientid") or "").strip()
            finding = (row.get("finding") or "").strip() or None
            lic = (row.get("license") or "Public research dataset (ieee8023/covid-chestxray-dataset)").strip()

            if modality != "X-RAY" or view not in ("PA", "AP"):
                continue
            if not fname.lower().endswith((".png", ".jpg", ".jpeg")):
                continue
            if pid and pid in used_patients:
                continue

            if sample_added < sample_target:
                split = "sample"
                sample_added += 1
            elif ref_added < ref_target:
                split = "reference"
                ref_added += 1
            else:
                break

            if pid:
                used_patients.add(pid)

            sources.append({
                "filename": f"{'ref_' if split == 'reference' else ''}ieee_{fname}",
                "url": f"{IEEE_IMG_BASE}{fname}",
                "dataset_name": "IEEE8023 Public Chest X-Ray Dataset",
                "original_id": fname,
                "ground_truth_label": finding,
                "license": lic,
                "split": split,
            })
    except Exception as exc:
        print(f"[WARN] Could not fetch ieee8023 metadata.csv: {exc}")

    return sources


def _sources_from_manifest() -> list[dict] | None:
    if not MANIFEST_PATH.exists():
        return None
    try:
        data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        entries = data.get("samples", [])
        if not entries:
            return None
        return [
            {
                "filename": e["filename"],
                "url": e["source_url"],
                "dataset_name": e.get("dataset_name"),
                "original_id": e.get("original_id"),
                "ground_truth_label": e.get("ground_truth_label"),
                "license": e.get("license"),
                "expected_sha256": e.get("sha256"),
                "split": e.get("split", "sample"),
            }
            for e in entries
        ]
    except Exception:
        return None


def download_all() -> dict:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    REF_DIR.mkdir(parents=True, exist_ok=True)

    sources = _sources_from_manifest() or _build_source_list()
    headers = {"User-Agent": "VIGIL-Research-Prototype/0.2 (TechFiesta-2027-HC05)"}
    manifest_entries = []
    seen_hashes = set()
    downloaded = 0
    skipped = 0
    failed = []

    for item in sources:
        out_dir = REF_DIR if item["split"] == "reference" else SAMPLES_DIR
        out_path = out_dir / item["filename"]

        if out_path.exists() and out_path.stat().st_size > 0:
            raw = out_path.read_bytes()
            h = hashlib.sha256(raw).hexdigest()
            if h not in seen_hashes:
                seen_hashes.add(h)
                manifest_entries.append({
                    "filename": item["filename"],
                    "local_path": str(out_path.relative_to(ROOT)),
                    "source_url": item["url"],
                    "dataset_name": item["dataset_name"],
                    "original_id": item["original_id"],
                    "ground_truth_label": item["ground_truth_label"],
                    "license": item["license"],
                    "sha256": h,
                    "split": item["split"],
                })
                skipped += 1
            continue

        try:
            resp = requests.get(item["url"], headers=headers, timeout=20)
            resp.raise_for_status()
            raw = resp.content
            with Image.open(io.BytesIO(raw)) as img:
                img.verify()
            h = hashlib.sha256(raw).hexdigest()
            expected = item.get("expected_sha256")
            if expected and h != expected:
                print(f"[WARN] Hash mismatch for {item['filename']}: expected {expected[:12]}, got {h[:12]}")
            if h in seen_hashes:
                continue
            seen_hashes.add(h)
            out_path.write_bytes(raw)
            manifest_entries.append({
                "filename": item["filename"],
                "local_path": str(out_path.relative_to(ROOT)),
                "source_url": item["url"],
                "dataset_name": item["dataset_name"],
                "original_id": item["original_id"],
                "ground_truth_label": item["ground_truth_label"],
                "license": item["license"],
                "sha256": h,
                "split": item["split"],
            })
            downloaded += 1
            print(f"[OK] {item['split']}: {item['filename']} ({len(raw)//1024} KB)")
        except Exception as exc:
            failed.append({"filename": item["filename"], "url": item["url"], "error": str(exc)})
            print(f"[SKIP] {item['filename']}: {exc}")

    manifest = {
        "samples": manifest_entries,
        "summary": {
            "total": len(manifest_entries),
            "sample_count": sum(1 for e in manifest_entries if e["split"] == "sample"),
            "reference_count": sum(1 for e in manifest_entries if e["split"] == "reference"),
            "downloaded_now": downloaded,
            "already_present": skipped,
            "failed_count": len(failed),
        },
        "failed": failed,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nManifest saved to {MANIFEST_PATH}: {manifest['summary']}")
    return manifest


if __name__ == "__main__":
    download_all()
