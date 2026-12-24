"""
Selectively download real, de-identified frontal chest radiographs with
documented Pneumothorax labels and Patient IDs from NIH ChestX-ray14
(via Hugging Face Datasets Server API) into data/labelled/raw/.

Never selects samples based on model predictions.
Rerunning is idempotent and skips already-downloaded files.
"""
import argparse
import csv
import hashlib
import io
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import requests
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import REPO_ROOT, settings

HF_ROWS_URL = "https://datasets-server.huggingface.co/rows"
DATASET_ID = "BahaaEldin0/NIH-Chest-Xray-14"
LICENSE_INFO = "NIH Clinical Center ChestX-ray14 (Public Research Dataset / CC0-1.0 mirror)"


def _fetch_page(split: str, offset: int, length: int = 100) -> list[dict]:
    for attempt in range(5):
        resp = requests.get(
            HF_ROWS_URL,
            params={"dataset": DATASET_ID, "config": "default", "split": split, "offset": offset, "length": length},
            timeout=30,
        )
        if resp.status_code == 429:
            wait = 5 * (attempt + 1)
            time.sleep(wait)
            continue
        resp.raise_for_status()
        return resp.json().get("rows", [])
    resp.raise_for_status()
    return []


def _download_one(item: dict, raw_img_dir: Path) -> dict | None:
    out_path = raw_img_dir / item["filename"]
    if out_path.exists() and out_path.stat().st_size > 0:
        raw = out_path.read_bytes()
    else:
        for attempt in range(4):
            r = requests.get(item["image_url"], timeout=30)
            if r.status_code == 429:
                time.sleep(3 * (attempt + 1))
                continue
            r.raise_for_status()
            raw = r.content
            break
        else:
            r.raise_for_status()
        with Image.open(io.BytesIO(raw)) as im:
            im.verify()
        out_path.write_bytes(raw)
    sha = hashlib.sha256(raw).hexdigest()
    return {**item, "sha256": sha, "local_path": str(out_path.relative_to(REPO_ROOT))}


def main(target_pos: int = 140, target_neg: int = 600, max_scan: int = 3500) -> None:
    raw_dir = settings.VIGIL_DATA_DIR / "labelled" / "raw"
    raw_img_dir = raw_dir / "images"
    raw_img_dir.mkdir(parents=True, exist_ok=True)
    raw_manifest_path = raw_dir / "raw_manifest.csv"

    pos_items: list[dict] = []
    neg_items: list[dict] = []
    seen_patients: set[str] = set()

    for split in ("test", "valid"):
        for offset in range(0, max_scan, 100):
            if len(pos_items) >= target_pos and len(neg_items) >= target_neg:
                break
            rows = _fetch_page(split, offset, 100)
            if not rows:
                break
            for entry in rows:
                row = entry["row"]
                view = (row.get("View Position") or "").strip().upper()
                labels = row.get("label") or []
                pid = str(row.get("Patient ID") or "").strip()
                img_obj = row.get("image") or {}
                src_url = img_obj.get("src")

                if view not in ("PA", "AP") or not labels or not src_url or not pid:
                    continue
                if pid in seen_patients:
                    continue

                is_pos = "Pneumothorax" in labels
                if is_pos and len(pos_items) >= target_pos:
                    continue
                if not is_pos and len(neg_items) >= target_neg:
                    continue

                seen_patients.add(pid)
                idx = entry["row_idx"]
                fname = f"nih_{split}_{idx:06d}_p{pid}.png"
                record = {
                    "image_id": f"NIH-{split.upper()}-{idx:06d}",
                    "filename": fname,
                    "dataset_source": f"NIH ChestX-ray14 ({DATASET_ID}, split={split})",
                    "original_label": "|".join(str(x) for x in labels),
                    "pneumothorax_binary": 1 if is_pos else 0,
                    "patient_id": pid,
                    "view_position": view,
                    "image_url": src_url,
                    "license": LICENSE_INFO,
                }
                if is_pos:
                    pos_items.append(record)
                else:
                    neg_items.append(record)
            time.sleep(0.35)

    selected = pos_items + neg_items
    print(f"Selected {len(pos_items)} positive + {len(neg_items)} negative = {len(selected)} unique-patient frontal CXRs.")

    downloaded_rows = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(_download_one, it, raw_img_dir): it for it in selected}
        for fut in as_completed(futures):
            try:
                res = fut.result()
                if res:
                    downloaded_rows.append(res)
            except Exception as exc:
                print(f"[SKIP] {futures[fut]['filename']}: {exc}")

    downloaded_rows.sort(key=lambda r: r["image_id"])
    fieldnames = [
        "image_id", "filename", "dataset_source", "original_label",
        "pneumothorax_binary", "patient_id", "view_position", "sha256",
        "local_path", "license",
    ]
    with raw_manifest_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(downloaded_rows)

    print(f"Saved {len(downloaded_rows)} records to {raw_manifest_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pos", type=int, default=140)
    parser.add_argument("--neg", type=int, default=600)
    parser.add_argument("--max-scan", type=int, default=3500)
    args = parser.parse_args()
    main(target_pos=args.pos, target_neg=args.neg, max_scan=args.max_scan)
