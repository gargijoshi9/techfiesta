# VIGIL Test Results

## 1. Automated Test Suites (Verified)
- **Offline Scheduling Regression (`node test.cjs`)**: **PASSED** (`Queue checks passed`).
- **Backend API & Scheduler Pytest (`backend/.venv/bin/pytest backend/tests -v`)**: **3 passed** in 8.99s:
  - `test_health_and_model_status` — PASSED
  - `test_invalid_file_rejection` — PASSED (`415`/`422` on non-image/empty uploads)
  - `test_upload_batch_queue_and_bypass_cap` — PASSED (batch upload of 4 images, queue ordering, manual override, `409 Conflict` duplicate-review guard, policy comparison, dashboard stats, audit trail)
- **Frontend Production Build (`cd frontend && npm run build`)**: **PASSED** (`tsc -b && vite build` in 1.99s, zero TypeScript errors).

## 2. Real ML & Dataset Verification
- **Dataset Acquisition (`backend/scripts/download_samples.py`)**: Downloaded **22** real de-identified frontal chest radiographs (`14` sample radiographs, `8` patient-disjoint reference radiographs, `0` failures).
- **Model Verification (`backend/scripts/verify_model.py`)**:
  - Checkpoint: `torchxrayvision-1.5.7:densenet121-res224-chex` on Apple `mps` (`cuda: False, mps: True, cpu: True`).
  - `ieee_1-s2.0-S0140673620303706-fx1_lrg.jpg` (`2563×1148`): Pneumothorax `0.5724`, latency `35.0 ms`, Grad-CAM `available` (`2563×1148`), TTA `mean=0.5705, std=0.0097, Stable`.
  - `ieee_ARDSSevere.png` (`790×631`): Pneumothorax `0.5059`, latency `26.39 ms`, Grad-CAM `unavailable` (zero-valued CAM safely suppressed), TTA `mean=0.506, std=0.0028, Stable`.
  - `ieee_SARS-10.1148rg.242035193-g04mr34g0-Fig8a-day0.jpeg` (`1692×1474`): Pneumothorax `0.1880`, latency `25.63 ms`, Grad-CAM `available` (`1692×1474`), TTA `mean=0.1816, std=0.0166, Stable`.
- **Reference Distribution (`backend/scripts/prepare_reference.py`)**: Built `8` normalized penultimate-layer reference embeddings; leave-one-out k-NN 95th-percentile cosine distance threshold = `0.3198`.
- **End-to-End Sample Import (`POST /api/cases/import-samples`)**: Imported all `14` sample radiographs (`0` errors), average inference latency `25.42 ms` on `mps`, `4` distribution unfamiliarity warnings, `13` Stable / `1` Moderate variability TTA results, and verified atomic displacement logging (`EX-0007` displaced `EX-0001..EX-0006`).

## 3. Skipped Checks
- **Browser Automation (`smoke.py` / Chrome DevTools)**: Skipped in this environment because `playwright` is not installed in Python and Chrome remote debugging (`DevToolsActivePort`) was unavailable.
- **Held-out Labelled Evaluation (`evaluate_model.py`)**: Pending — no separate labelled SIIM-ACR evaluation dataset is present locally (`~/.kaggle` credentials not configured).
