"""Manifest validation shared by training and lightweight tests."""
import csv
import hashlib
from pathlib import Path
from .region_policy import BODY_PARTS, REGIONS


def load_rows(manifest, root, task, region):
    root = Path(root).resolve()
    if task not in ("anatomy", "abnormality") or (task == "abnormality" and region not in REGIONS):
        raise ValueError("Invalid task/region.")
    groups = {split: [] for split in ("train", "validation", "test")}
    patients, hashes = {}, set()
    with open(manifest, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            part = row["body_part"].strip().lower()
            if part not in BODY_PARTS[1:]:
                raise ValueError("Unknown body part in manifest.")
            if task == "abnormality" and part != region:
                continue
            patient = row["patient_id"].strip()
            split = row["split"].strip().lower()
            if not patient or split not in groups:
                raise ValueError("Missing patient ID or invalid split.")
            if patient in patients and patients[patient] != split:
                raise ValueError("Patient leakage across splits.")
            patients[patient] = split
            path = (root / row["image_path"]).resolve()
            if not path.is_relative_to(root) or not path.is_file():
                raise ValueError("Image path must be an existing file inside dataset root.")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest in hashes:
                raise ValueError("Duplicate image bytes in manifest.")
            hashes.add(digest)
            label = part if task == "anatomy" else {"0": "normal", "1": "abnormal"}.get(row["label"].strip())
            if label is None:
                raise ValueError("Use explicit binary labels 0 (normal), 1 (abnormal).")
            groups[split].append((path, label))
    classes = sorted({label for _, label in groups["train"]}) if task == "anatomy" else ["normal", "abnormal"]
    if len(classes) < 2 or any({label for _, label in rows} != set(classes) for rows in groups.values()):
        raise ValueError("Every split must contain every class; at least two classes required.")
    return groups, classes
