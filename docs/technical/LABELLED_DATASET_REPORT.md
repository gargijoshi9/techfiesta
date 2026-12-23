# Labelled Pneumothorax Dataset Report (Step 3)

**Date**: 2026-12-23  
**Scripts**:
- `backend/scripts/download_labelled_dataset.py`
- `backend/scripts/prepare_labelled_dataset.py`
- `backend/scripts/validate_dataset.py`

---

## 1. Selected Dataset & Provenance
- **Dataset**: **NIH ChestX-ray14** (selectively acquired from Hugging Face Datasets Server `BahaaEldin0/NIH-Chest-Xray-14`, `test` split, filtered strictly to `View Position in ('PA', 'AP')` and unique `Patient ID`s).
- **Source URL**: `https://huggingface.co/datasets/BahaaEldin0/NIH-Chest-Xray-14` (originally NIH Clinical Center ChestX-ray14).
- **Licence**: Public research dataset (NIH Clinical Center / CC0-1.0 mirror).
- **Reason**: Provides full-resolution `1024×1024` frontal radiographs, documented `Pneumothorax` and multi-label annotations, and explicit `Patient ID`s for patient-disjoint splitting — without requiring Kaggle credentials or downloading a 45 GB archive on a disk with 13 GiB free.

---

## 2. Acquisition, Splits & Disk Usage
- **Total Downloaded & Validated**: **738** unique-patient frontal radiographs (`140` Pneumothorax-positive, `598` Pneumothorax-negative; `2` of `740` initial requests timed out and were skipped; `0` rejected on quality checks).
- **Disk Space Consumed**: **`99 MB`** total under `data/labelled/` (`49 MB` raw, `13 MB` calibration, `33 MB` evaluation, `2.5 MB` demonstration).

| Split | Total Images | Positive (`1`) | Negative (`0`) | Unique Patients | Directory |
|---|---:|---:|---:|---:|---|
| **Calibration** | **200** | 38 (19.0%) | 162 | 200 | `data/labelled/calibration/` |
| **Evaluation** | **498** | 94 (18.9%) | 404 | 498 | `data/labelled/evaluation/` |
| **Demonstration** | **40** | 8 (20.0%) | 32 | 40 | `data/labelled/demonstration/` |
| **Combined** | **738** | **140** | **598** | **738** | `data/labelled/manifest.csv` |

*(Sampling strategy: unique-patient stratified sampling from the official `test` split; 18.9%–20.0% positive prevalence chosen to provide sufficient positive cases for calibration and ROC/PR evaluation without synthetic oversampling.)*

---

## 3. Overlap, Integrity & Pretrained Model Provenance
- **Duplicate & Patient Overlap**: **0** SHA-256 duplicates across splits, **0** `Patient ID` overlaps across `calibration` / `evaluation` / `demonstration`, and **0** hash overlaps with `data/samples/`, `data/reference/` (`v1`), or `data/reference_v2/` (`v2`).
- **Pretrained Model Training Overlap**:
  - **`densenet121-res224-chex`** (primary model): Trained on Stanford **CheXpert** — **independent** of NIH ChestX-ray14.
  - **`resnet50-res512-all`** (secondary model): Trained on PadChest, **NIH ChestX-ray8**, RSNA, SIIM, and VinDr — **potential training overlap** with NIH ChestX-ray14 images; therefore, `resnet50-res512-all` metrics on this dataset must **not** be claimed as independent external validation.

---

## 4. Verification Results
- **`validate_dataset.py`**: **PASSED** (`738/738` readable, SHA-256 verified, both classes present in all splits).
- **Inference Compatibility (`densenet121-res224-chex` on `mps`)**:
  - `NIH-TEST-000105` (`gt=1, Pneumothorax`): `0.2331` (`69.79 ms`)
  - `NIH-TEST-002237` (`gt=1, Pneumothorax`): `0.3924` (`39.03 ms`)
  - `NIH-TEST-000095` (`gt=0, Effusion`): `0.0456` (`30.18 ms`)
  - `NIH-TEST-000155` (`gt=0, Mass`): `0.1435` (`29.79 ms`)
- **Backend Pytest Suite (isolated SQLite DB)**: **56 passed** in `3.90s`.
- **Readiness for Model Calibration**: **Yes** — `data/labelled/calibration/` (`200` cases: `38` pos, `162` neg) and `data/labelled/evaluation/` (`498` cases: `94` pos, `404` neg) are ready for Step 4 calibration and held-out evaluation of `densenet121-res224-chex`.
