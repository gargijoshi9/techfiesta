# VIGIL Dataset Manifest & Provenance

## Overview
VIGIL uses **real, publicly available, de-identified frontal chest radiographs** acquired via `backend/scripts/download_samples.py`. No synthetic patient records or fabricated medical images are used in the main application.

## Sources
1. **TorchXRayVision Public Test Samples** (`mlmed/torchxrayvision`, Apache-2.0 / NIH Clinical Center ChestX-ray8):
   - 4 public test radiographs (`00000001_000.png`, `00027426_000.png`, `16747_3_1.jpg`, `covid-19-pneumonia-58-prior.jpg`) in `data/samples/`.
2. **IEEE8023 Public Chest X-Ray Dataset** (`ieee8023/covid-chestxray-dataset`):
   - Filtered strictly to `modality == X-RAY` and frontal `view in (PA, AP)`.
   - **Patient-disjoint splits**:
     - `data/samples/`: 10 frontal radiographs (plus 4 TorchXRayVision test radiographs = 14 total sample images).
     - `data/reference/`: 8 patient-disjoint frontal radiographs used solely for k-NN cosine distance distribution shift monitoring (`data/reference/reference_embeddings.npz`).

## Manifest Fields
`data/samples/manifest.json` records for every image:
- `filename` & `local_path`
- `source_url`
- `dataset_name`
- `original_id`
- `ground_truth_label` (preserved as `null` when unknown; never inferred from filenames)
- `license`
- `sha256` hash (used for deduplication)
- `split` (`sample` or `reference`)

## Labelled Pneumothorax Dataset (`data/labelled/`)
- **738** unique-patient frontal (`PA`/`AP`) NIH ChestX-ray14 radiographs selectively acquired via `backend/scripts/download_labelled_dataset.py`, split by `Patient ID` via `backend/scripts/prepare_labelled_dataset.py`, and validated via `backend/scripts/validate_dataset.py`:
  - `calibration`: `200` (`38` pos, `162` neg)
  - `evaluation`: `498` (`94` pos, `404` neg)
  - `demonstration`: `40` (`8` pos, `32` neg)
- See `docs/technical/LABELLED_DATASET_REPORT.md` for full provenance, overlap audit, and validation details.

## Primary Evaluation Dataset Note
SIIM-ACR Pneumothorax Segmentation (`kaggle.com/competitions/siim-acr-pneumothorax-segmentation/data`) requires Kaggle account authentication. Because no Kaggle credentials (`~/.kaggle/kaggle.json`) were configured in this environment, Kaggle downloads were not attempted and no access restrictions were bypassed. If Kaggle credentials are added later, labelled SIIM-ACR samples can be placed in `data/evaluation/` and evaluated with `backend/scripts/evaluate_model.py`.
