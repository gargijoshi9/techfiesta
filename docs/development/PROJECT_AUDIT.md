# VIGIL — Comprehensive Technical & Functional Audit
**Project**: VIGIL (Uncertainty-Aware Medical Imaging Triage with Patient Delay Protection)  
**Event / Problem**: PICT TechFiesta 2027 · HC-05 (AI-Powered Medical Imaging Triage)  
**Audit Date**: 2026-12-22  
**Audit Scope**: Read-only verification of source code, ML pipeline, datasets, live SQLite records, tests, and documentation (no source code, weights, datasets, or database records were modified).

---

## 1. Executive Summary & Completion Breakdown

VIGIL is a working end-to-end research prototype combining a FastAPI + SQLite backend, a pretrained TorchXRayVision DenseNet121 inference pipeline running on Apple Silicon (`mps`), coordinate-aligned Grad-CAM attribution, intensity-only Test-Time Augmentation (TTA), a k-NN cosine-distance unfamiliarity monitor, a deterministic bounded-displacement scheduler, and a React + TypeScript + Tailwind workstation.

*(Updated 2026-12-23 Phase 1 ML Audit: see `docs/technical/MODEL_AGREEMENT_AUDIT.md` and `docs/technical/REFERENCE_DATASET_REPORT.md` for `densenet121-res224-chex` vs `resnet50-res512-all` `op_norm` root-cause analysis and the 100-image `reference_v2` dataset.)*

### Completion Checklist & Calculation
Completion percentages are calculated strictly from verifiable checklist items below (no guesswork):

| Domain | Checklist Items | Verified Complete | Partial | Missing | Completion % |
|---|---:|---:|---:|---:|---:|
| **Backend & Persistence** | 8 | 8 | 0 | 0 | **100%** (8 / 8) |
| **Scheduling Engine** | 6 | 5 | 1 | 0 | **91.7%** (5.5 / 6) |
| **Frontend Workstation** | 8 | 7 | 1 | 0 | **93.8%** (7.5 / 8) |
| **ML & CV Pipeline** | 8 | 5 | 2 | 1 | **75.0%** (6 / 8) |
| **Dataset & Clinical Evaluation** | 6 | 2 | 1 | 3 | **41.7%** (2.5 / 6) |
| **Overall Prototype** | **36** | **27** | **5** | **4** | **81.9%** (29.5 / 36) |

*(Scoring rule: Complete = 1.0, Partial = 0.5, Missing = 0.0.)*

---

## 2. Alignment with Hackathon Problem Statement (HC-05)

| HC-05 Requirement | Status | Audit Assessment |
|---|---|---|
| **1. Image preprocessing** | ✅ Implemented & verified | PNG/JPEG decoding, EXIF transpose, grayscale conversion, center-crop + 224×224 bilinear resize, `[-1024, 1024]` normalization (`backend/app/ml/preprocessing.py`). DICOM (`pydicom`) is not implemented. |
| **2. Abnormality detection** | ✅ Implemented & verified | Real pretrained `densenet121-res224-chex` extracts 6 trained CheXpert pathologies (`Pneumothorax` primary + 5 secondary). No fine-tuning or custom training performed. |
| **3. Triage prioritization** | ✅ Implemented & verified | Bounded-displacement scheduler (`cap = 2`) with clinician emergency precedence and atomic review logging (`backend/app/services/scheduler.py`). |
| **4. Heatmap / visual explanation** | 🟡 Partially implemented | Genuine Grad-CAM implemented (`backend/app/ml/gradcam.py`), aligned to original coordinates, using `np.abs(cam)` (so positive vs. negative evidence is not separated). No quantitative localization evaluation (no expert masks). |
| **5. Confidence score** | 🟡 Partially implemented | Raw uncalibrated scores `[0, 1]` + 5-pass TTA stability proxy (`Stable` / `Moderate variability` / `Unstable`). No probability calibration (Platt/isotonic/temperature scaling) fitted. |
| **6. Case dashboard** | ✅ Implemented & verified | 4-tab React workstation (Worklist, Examination Studio, Queue Policy, Model Reliability) with local Inter font, tooltips, pagination, zoom/pan/windowing. |
| **7. Dataset-shift awareness** | 🟡 Partially implemented | k-NN (`k=3`) cosine distance on 1024-d penultimate embeddings against 8 reference CXRs (`LOO 95th-pct = 0.3198`). Reference size (8) is too small for clinical shift claims. |
| **Evaluation Focus (Sens/Spec/AUROC/ECE)** | ❌ Missing | No labelled Pneumothorax evaluation dataset (`data/evaluation/` is empty). Operational latency (`~19–94 ms`) is measured; clinical accuracy metrics are `Evaluation pending`. |

---

## 3. Feature Completion Audit

| Feature | Status | Actual Implementation | Evidence | Missing Functionality | Priority |
|---|---|---|---|---|---|
| **Worklist & Queue API** | ✅ Implemented & verified | SQLite-backed pending/reviewed list, deterministic replay order without mutating DB on read | `backend/app/api/routes/queue.py:20-65`, `frontend/src/pages/WorklistPage.tsx:100-116` | None for local demo | P2 |
| **Bounded-Displacement Scheduler** | ✅ Implemented & verified | Emergency precedence + first flagged (`>=0.50`) before first protected (`b>=2`), atomic bypass increment | `backend/app/services/scheduler.py:37-159` | Waiting time & uncertainty do not affect ranking | P1 |
| **Single & Batch Upload** | ✅ Implemented & verified | Multipart upload, SHA-256 deduplication, format/size/pixel validation (`413`/`415`/`422`) | `backend/app/api/routes/cases.py:16-55`, `backend/app/utils/image_validation.py:26-84` | DICOM ingestion | P3 |
| **Real Sample Import** | ✅ Implemented & verified | Imports 14 public CXRs from `data/samples/manifest.json` through full ML pipeline | `backend/app/api/routes/cases.py:58-100`, `backend/scripts/download_samples.py` | Labelled Pneumothorax evaluation cohort | P0 |
| **Pretrained ML Inference** | ✅ Implemented & verified | `xrv.models.DenseNet(weights="densenet121-res224-chex")` on `mps`/`cuda`/`cpu` | `backend/app/ml/inference.py:36-160` | Probability calibration | P1 |
| **Grad-CAM Attribution** | 🟡 Partially implemented | Pre-sigmoid logit gradients on `F.relu(model.features(x))`, `np.abs(cam)`, mapped to original crop | `backend/app/ml/gradcam.py:12-91` | Signed positive/negative separation; IoU/pointing-game eval; stale DB rows from pre-`72a1f68` | P0 |
| **TTA Uncertainty Proxy** | 🟡 Partially implemented | 5 intensity/contrast perturbations (no flips), mean/std, experimental thresholds (`0.03`, `0.08`) | `backend/app/ml/uncertainty.py:16-74` | Does not route/prioritize queue; thresholds unvalidated | P1 |
| **Distribution Shift Monitor** | 🟡 Partially implemented | k-NN (`k=3`) cosine distance vs `8` reference embeddings (`data/reference/reference_embeddings.npz`) | `backend/app/ml/distribution_shift.py:19-83`, `backend/scripts/prepare_reference.py` | Larger diverse reference set (e.g. 200+ normal/abnormal CXRs) | P1 |
| **Examination Studio Viewer** | 🔵 Implemented, browser-unverified | Dark canvas, zoom (100–400%), pan, brightness/contrast, Original/Heatmap toggle, opacity slider | `frontend/src/pages/StudioPage.tsx:1-340` | Live browser visual test (Playwright unavailable) | P0 |
| **Queue Policy Comparison** | ✅ Implemented & verified | Replays recorded DB cases across FIFO, AI priority, VIGIL (`cap 0..6`) + Recharts bar chart | `backend/app/services/scheduler.py:162-292`, `frontend/src/pages/SimulatorPage.tsx` | Reading-time model when real review durations exist | P2 |
| **Model Reliability Centre** | ✅ Implemented & verified | Live device, processed count, avg latency, TTA stability bars, `Evaluation pending`, human-readable audit table | `frontend/src/pages/ReliabilityPage.tsx:1-225` | Real held-out metrics once `data/evaluation/` is populated | P0 |
| **Model Evaluation (`evaluate_model.py`)** | ❌ Missing data | Script exists (`accuracy/sens/spec/F1/AUROC`) but `data/evaluation/manifest.json` does not exist | `backend/scripts/evaluate_model.py:1-74` | Labelled Pneumothorax test set (e.g. SIIM-ACR) | P0 |
| **Automated Frontend Tests** | ❌ Missing | `npm run build` (`tsc -b && vite build`) runs; no Vitest/Jest/Playwright suite for React app | `frontend/package.json:6-10` | Component/E2E tests for React UI | P1 |
| **Archived Offline Prototype** | ✅ Implemented & verified | Standalone `index.html` + `test.cjs` (`node archive/prototype/test.cjs` passes) | `archive/prototype/index.html`, `archive/prototype/test.cjs` | None | P3 |

---

## 4. Machine Learning & Computer Vision Audit

### Model
- **Architecture**: DenseNet-121 (`torchxrayvision.models.DenseNet`, 1024-dim penultimate pooled features, 18-class linear classifier).
- **Checkpoint**: `densenet121-res224-chex` (`chex-densenet121-d121-tw-lr001-rot45-tr15-sc15-seed0-best.pt`) from `torchxrayvision==1.5.7` (Apache-2.0).
- **Training Provenance**: Pretrained on **CheXpert** (Stanford). **Zero training or fine-tuning was performed by our team.**
- **Trained Outputs**: 18 CheXpert labels (including empty slots `''`); VIGIL extracts 6 trained pathologies (`inference.py:12-19`): `Pneumothorax` (primary), `Pleural Effusion` (`Effusion`), `Edema`, `Lung Opacity`, `Cardiomegaly`, `Consolidation`.

### Preprocessing (`backend/app/ml/preprocessing.py`)
- **Supported Formats**: PNG and JPEG only (`ALLOWED_FORMATS = {"PNG", "JPEG"}`, max `10 MB`, min `64×64` px, max `25 MP` in `image_validation.py:10-58`). **DICOM (`pydicom`) is not supported.**
- **Pipeline**: EXIF transpose → 8-bit grayscale (`L`) → largest centered square crop `(crop_top, crop_left, crop_side)` → bilinear resize to `224×224` → `xrv.datasets.normalize(resized, 255)` mapping `[0, 255]` to `[-1024, 1024]`.
- **Quality Checks**: Computes `contrast_std` (warns if `< 12.0`) and aspect ratio (warns if `> 2.5`). Does **not** verify whether an arbitrary image is actually a chest radiograph.

### Inference (`backend/app/ml/inference.py`)
- **Activation**: TorchXRayVision `DenseNet.forward()` applies `op_threshs` / sigmoid internally; `inference.py:114-116` explicitly avoids double-sigmoid.
- **Calibration & Threshold**: `calibrated = False`. Experimental flag threshold `VIGIL_FLAG_THRESHOLD = 0.50` (`config.py:24`) was chosen as a heuristic, not via ROC/Youden optimization.
- **Device & Latency**: Automatically selects `cuda` → `mps` → `cpu` with forward-pass verification (`inference.py:67-76`). Observed on Apple Silicon `mps` across 14 DB cases: **18.27 ms – 93.64 ms** (first call warmup 93.64 ms; steady-state ~19–25 ms).

### Explainability (`backend/app/ml/gradcam.py`)
- **Implementation**: Genuine Grad-CAM targeting `act_tensor = F.relu(model.features(x), inplace=False)` and backpropagating the pre-sigmoid `logits[0, target_idx]` for `Pneumothorax`.
- **Coordinate Alignment**: Resizes `7×7` CAM to `(crop_side, crop_side)` and places it into `(crop_top:crop_top+crop_side, crop_left:crop_left+crop_side)` of the original `(H, W)` image.
- **Important Caveat (Commit `72a1f68`)**: Line 61 uses `cam = np.abs(cam)` instead of `np.maximum(cam, 0.0)` because negative-only class contributions caused `12/14` sample radiographs to have `heatmap_status = 'unavailable'`. Consequently, the heatmap shows **magnitude of sensitivity** without distinguishing regions that increase vs. decrease the Pneumothorax score.
- **DB State Mismatch**: The 14 cases currently in `data/database/vigil.db` were imported *before* commit `72a1f68`, so only `EX-0009` and `EX-0014` currently have stored heatmaps (`12/14` show `unavailable` until re-imported).
- **Segmentation / Localization Eval**: Neither segmentation nor mask-overlap evaluation (e.g., IoU / pointing game) is implemented.

### Uncertainty (`backend/app/ml/uncertainty.py`)
- **Method**: 5-pass Test-Time Augmentation using small intensity/contrast perturbations (`*0.95`, `*1.05`, `+40`, `-40` in `[-1024, 1024]` space) — preserves anatomical laterality (no flips).
- **Thresholds**: Experimental `std <= 0.03` (`Stable`), `<= 0.08` (`Moderate variability`), `> 0.08` (`Unstable`). Unstable predictions set `needs_manual_review = True`, but **do not** alter queue ranking.

### Dataset Shift (`backend/app/ml/distribution_shift.py`)
- **Method**: L2-normalized 1024-dim penultimate embeddings compared via `k=3` nearest-neighbor cosine distance against `data/reference/reference_embeddings.npz` (`8` images, LOO 95th-percentile threshold = `0.3198`).
- **Limitation**: With only `8` reference images (all from `ieee8023/covid-chestxray-dataset`), `4/14` imported samples (`EX-0007`, `EX-0009`, `EX-0012`, `EX-0014`) triggered `Unfamiliarity warning`. This measures **embedding unfamiliarity relative to 8 images**, not clinically validated out-of-distribution detection.

---

## 5. Dataset Audit

- **Local Files**: `22` real, de-identified frontal chest radiographs (`14` in `data/samples/`, `8` in `data/reference/`, `0` in `data/evaluation/`).
- **Sources**:
  1. `4` TorchXRayVision public test samples (`mlmed/torchxrayvision`, Apache-2.0 / NIH ChestX-ray8) — `ground_truth_label = null`.
  2. `18` IEEE8023 public CXRs (`ieee8023/covid-chestxray-dataset`, filtered to `modality == X-RAY`, `view in (PA, AP)`, patient-disjoint between `10` sample and `8` reference images).
- **Ground Truth & Class Distribution**:
  - `4` unlabelled (`None`)
  - `18` labelled with Pneumonia/COVID-19/SARS (`Pneumonia/Viral/COVID-19`, `Pneumonia`, `Pneumonia/Viral/SARS`)
  - **0 verified Pneumothorax-positive ground-truth labels.**
- **Duplicates & Leakage**: SHA-256 deduplication prevents duplicate files (`0` duplicates). Reference and sample splits are patient-disjoint (`patientid` checked in `download_samples.py:92`). No CheXpert training overlap for IEEE8023; NIH ChestX-ray8 samples are distinct from CheXpert.
- **Explicit Answers**:
  - *Are we using real medical images?* **Yes** (22 real de-identified public CXRs).
  - *Are any images or labels synthetic?* **No** in the main app (synthetic fixtures exist only in `archive/prototype/`).
  - *Can we calculate meaningful Pneumothorax metrics right now?* **No** — zero Pneumothorax-positive ground truth labels exist in `data/samples/` or `data/evaluation/`.
  - *What additional dataset is required?* A labelled frontal CXR Pneumothorax dataset (e.g., **SIIM-ACR Pneumothorax Segmentation** or **CheXpert/NIH Pneumothorax subset**) placed in `data/evaluation/` with both positive and negative cases.

---

## 6. VIGIL Scheduling Algorithm Audit

- **Actual Implementation (`backend/app/services/scheduler.py:37-70`)**:
  1. If any pending case has `manual_priority == True`, select the earliest one (`Clinician emergency priority`).
  2. Otherwise, find `stop_idx` = index of the first pending case with `bypass_count >= cap` (`cap = 2`).
  3. Find the first pending case with `pneumothorax_score >= 0.50` strictly before `stop_idx` (`i < stop_idx`, or anywhere if `stop_idx == -1`).
  4. If found, select it; otherwise select index `0` (earliest pending arrival).
  5. When `perform_review(..., action_type="suggested_review")` runs (`scheduler.py:96-159`), earlier routine pending cases overtaken by the selected case have `bypass_count += 1` atomically, and `ReviewHistory` + `AuditEvent` are persisted. `manual_override` does **not** increment `bypass_count` on other cases.
- **PRD Weighted Formula Check**: The dynamic weighted formula (combining score + wait time + uncertainty) mentioned in earlier ideation is **NOT implemented**. `wait_seconds` and `tta_std_score` do **not** influence ranking.
- **Edge Cases Verified**:
  - *All cases flagged / No cases flagged / Cap 0 / Cap 1 / Multiple protected / Continuous flagged arrivals*: Handled deterministically; at `cap = 0`, `stop_idx = 0`, reducing strictly to FIFO.
  - *Model unavailable (`status != 'available'`)*: `is_flagged()` returns `False`, so it stays in arrival order and surfaces `"Model unavailable — manual review requested"` when at index `0`.
  - *Duplicate & Concurrent Review*: `perform_review()` checks `review_status == "pending"` and returns `409 Conflict` if already reviewed (`cases.py:165-166`). Note: under high-concurrency multi-worker SQLite writes, row-level `SELECT ... FOR UPDATE` is not used (fine for single-process local demo).
- **What It Guarantees vs. Cannot Guarantee**: Guarantees no waiting examination is overtaken more than `cap` (2) times by routine AI promotions (preventing starvation). **Cannot** guarantee a maximum wall-clock waiting time (no SLA clock guarantee).
- **Why `AI priority` and `VIGIL (limit 2)` Produce Identical Rankings Currently**:
  - In the 14 live DB cases, only **2** cases are flagged (`EX-0007` = `0.5059`, `EX-0014` = `0.5724`).
  - At `cap = 2`, `EX-0007` overtakes `EX-0001..EX-0006` (+1 bypass each), and `EX-0014` overtakes `EX-0001..EX-0013` (+1 bypass each, bringing `EX-0001..EX-0006` to `2/2`). Because no **3rd** flagged case arrives behind them, no flagged case is ever blocked!
  - At `cap = 1` (or with 3+ flagged cases), `VIGIL` diverges from `AI priority` immediately. This is **mathematically expected**, not a bug.

---

## 7. Queue Policy Comparison Audit

- **Data Used (`scheduler.py:216-292`)**: Uses **100% real database examinations**, actual `pneumothorax_score`, and actual arrival order (`upload_timestamp`, `id`). Does **not** invent reading durations or false-negative wait times.
- **Metrics**: `max_bypasses`, `protected_count`, `max_displacement`, `flagged_mean_rank`, and per-case rank (`fifo_rank`, `flags_first_rank`, `vigil_rank`).
- **Honest Pitch Claim**: On the current 14-image cohort at `cap = 2`, `VIGIL` matches `AI priority` on flagged mean rank (`#1.5`) while capping `max_bypasses` at `2`; switching the selector to `Bypass limit = 1` visibly demonstrates bounded-displacement protection blocking the second promotion (`EX-0014`) after `EX-0001..EX-0006` reach `1/1`.

---

## 8. Backend Audit & API Inventory

| Endpoint | Purpose | Frontend Connected | Working Status | Test Coverage |
|---|---|---|---|---|
| `GET /api/health` | DB & model health | ❌ Unused by UI | ✅ Verified | `test_health_and_model_status` |
| `GET /api/model/status` | Model weights, device, thresholds | ✅ `App.tsx`, `ReliabilityPage` | ✅ Verified | `test_health_and_model_status` |
| `GET /api/model/metrics` | Processed count, latency, TTA, eval | ✅ `App.tsx`, `ReliabilityPage` | ✅ Verified | Verified via TestClient |
| `POST /api/cases/upload` | Single X-ray upload + ML pipeline | ✅ `WorklistPage` | ✅ Verified | `test_invalid_file_rejection` |
| `POST /api/cases/upload-batch` | Multi-file upload | ✅ `WorklistPage` | ✅ Verified | `test_upload_batch_queue_and_bypass_cap` |
| `POST /api/cases/import-samples` | Import `data/samples/manifest.json` | ✅ `WorklistPage` | ✅ Verified | Verified via TestClient (14/14) |
| `GET /api/cases` | List/search/filter examinations | ✅ `App.tsx` | ✅ Verified | Indirectly tested |
| `GET /api/cases/{id}` | Single examination JSON | ❌ Unused by UI | ✅ Working | Not directly tested |
| `GET /api/cases/{id}/image` | Serve raw image | ✅ `WorklistPage`, `StudioPage` | ✅ Verified | Code-inspected |
| `GET /api/cases/{id}/heatmap` | Serve Grad-CAM PNG | ✅ `StudioPage` | ✅ Verified | Code-inspected (`404` if unavail) |
| `POST /api/cases/{id}/review` | Atomic suggested review | ✅ `WorklistPage`, `StudioPage` | ✅ Verified | `test_upload_batch_queue_and_bypass_cap` |
| `POST /api/cases/{id}/override` | Emergency priority / manual review | ✅ `WorklistPage` | ✅ Verified | `test_upload_batch_queue_and_bypass_cap` |
| `DELETE /api/cases/{id}` | Delete single exam + files | ✅ `StudioPage` | ✅ Working | Not directly tested |
| `DELETE /api/cases` | Clear all research data | ✅ `WorklistPage` | ✅ Verified | Fixture cleanup |
| `GET /api/queue` | Deterministic VIGIL queue order | ✅ `App.tsx`, `WorklistPage` | ✅ Verified | `test_upload_batch_queue_and_bypass_cap` |
| `GET /api/queue/next` | Next suggested exam only | ❌ Unused by UI | ✅ Working | Not directly tested |
| `GET /api/queue/compare` | 3-policy retrospective comparison | ✅ `App.tsx`, `SimulatorPage` | ✅ Verified | `test_upload_batch_queue_and_bypass_cap` |
| `GET /api/dashboard/stats` | Live KPI aggregates | ✅ `App.tsx`, `WorklistPage` | ✅ Verified | `test_upload_batch_queue_and_bypass_cap` |
| `GET /api/audit` | Persistent audit trail | ✅ `App.tsx`, `ReliabilityPage` | ✅ Verified | `test_upload_batch_queue_and_bypass_cap` |
| `GET /api/reviews` | Review history list | ✅ `App.tsx`, `WorklistPage` | ✅ Verified | Code-inspected |

---

## 9. Frontend & UX Audit

- **Typography & Design Refinements**: `@fontsource-variable/inter` is bundled locally (`frontend/dist/assets/inter-*.woff2`); `#F5F7F9` canvas, `#102F39` sticky header, `#73DFCA` mint accent, `#E1E7EB` borders, sentence case, `tabular-nums`, and accessible `InfoTooltip` (`hover`, `focus`, `Escape`, `click`) are all implemented.
- **4 Pages**:
  - `WorklistPage.tsx`: Upload dropdown, Import samples, Refresh, Clear all, 6 KPI cards, search/filter/scroll preserved in `App.tsx`, 10-per-page pagination, sticky dark preview, collapsed review history, empty state.
  - `StudioPage.tsx`: `Examination EX-XXXX`, Back/Prev/Next/Selector, Zoom/Pan/Reset, Original/Heatmap toggle, hidden opacity slider when Original active, 3-decimal `AI findings` + `Uncalibrated` badge, collapsed `Technical details`, `Complete review`.
  - `SimulatorPage.tsx`: `Queue comparison`, `Bypass limit` selector, 3 cards (`Arrival order`, `AI priority`, `VIGIL`), Recharts `280px` bar chart, collapsible & paginated table.
  - `ReliabilityPage.tsx`: `Model overview`, `Model evaluation` (`Evaluation pending`), `Prediction stability` horizontal bars, human-readable `Activity history` paginated at 10/page.
- **Gap**: No browser automation (Playwright/Chrome DevTools) ran in this environment; responsive layouts (`1920×1080` down to `390×844`) are implemented via Tailwind grid breakpoints (`grid-cols-1`, `sm:`, `lg:`) and verified by build only.

---

## 10. Model Evaluation Audit

| Metric | Implemented | Actually Evaluated | Current Measured Value | Sample Size | Evidence | Remaining Work |
|---|---|---|---|---:|---|---|
| **Accuracy / Sensitivity / Specificity / Precision / Recall / F1 / AUROC / AUPRC / Confusion Matrix** | ✅ Script (`evaluate_model.py`) | ❌ No | `Evaluation pending` | 0 | `data/evaluation/` is empty | Acquire labelled Pneumothorax dataset (`data/evaluation/manifest.json`) & run `evaluate_model.py` |
| **Expected Calibration Error / Brier Score** | ❌ No | ❌ No | Not measured | 0 | `calibrated = False` in `inference.py:134` | Fit Platt/temperature scaling on calibration split & compute ECE/Brier |
| **Inference Latency** | ✅ Yes | ✅ Yes | `18.27 – 93.64 ms` (avg `~25.4 ms` steady-state on `mps`) | 14 | `vigil.db` `model_predictions.inference_latency_ms` | Benchmark CPU vs MPS across larger batch |
| **Grad-CAM Localization Quality** | ❌ No | ❌ No | Not measured | 0 | Visual overlay only (`gradcam.py`) | Compute pointing-game / IoU against SIIM-ACR segmentation masks |
| **Dataset-Shift Detection Performance** | 🟡 Proxy only | ❌ No | `4/14` warnings (`LOO 95th-pct = 0.3198`) | 8 ref / 14 test | `prepare_reference.py`, `vigil.db` | Build 200+ CXR reference set & test AUROC on OOD (non-CXR / rotated / paediatric) |
| **Prediction Stability (TTA)** | ✅ Yes | ✅ Yes | `13 Stable`, `1 Moderate variability`, `0 Unstable` | 14 | `vigil.db` `model_predictions.stability_label` | Validate correlation between TTA std and model error on labelled data |
| **Queue Displacement / Protected Count** | ✅ Yes | ✅ Yes | `max_bypasses = 2` (at `cap=2` on 14 cases) | 14 | `scheduler.py:216-292` | Test with 3+ flagged cases & recorded reading durations |
| **False-Negative Wait / Positive Avg Wait** | ✅ Archive only | ❌ Live DB | Live DB: not computed (no GT); Archive: `9 min` / `11.4 min` (`cap=2`) | 0 live / 12 synthetic | `archive/prototype/test.cjs` | Evaluate on labelled cohort with simulated or recorded service times |

---

## 11. Testing & Working Status (Observed Results)

| Check | Command | Result | Notes |
|---|---|---|---|
| **Archived Prototype Tests** | `node archive/prototype/test.cjs` | **PASSED** (`Queue checks passed`) | Verifies deterministic bounded-displacement math (`cap=0..12`). |
| **Backend Pytest Suite** | `VIGIL_DB_URL=.../tmp/vigil_audit_test.db pytest backend/tests -v` | **3 PASSED** in `11.63s` | Ran against isolated temp DB/storage so live `vigil.db` stayed untouched. |
| **Frontend Production Build** | `cd frontend && npm run build` | **PASSED** in `1.98s` | `tsc -b && vite build` succeeded with 0 TypeScript errors. |
| **Frontend Unit / Component Tests** | — | **0 tests (Missing)** | No Vitest/Jest test suite configured. |
| **Browser E2E / Visual QA** | `archive/prototype/smoke.py` / DevTools | **Skipped** | `playwright` not installed; Chrome DevTools port unavailable. |

---

## 12. TechFiesta Competitive Readiness (Strict Judge Assessment)

| Criterion | Score / 10 | Evidence-Based Justification |
|---|---:|---|
| **Problem Statement Alignment (HC-05)** | **8.5 / 10** | Addresses triage prioritization, detection, explainability, uncertainty, shift awareness, and human oversight in one cohesive app. |
| **Innovation** | **8.0 / 10** | Bounded-displacement starvation protection (`cap = 2`) with atomic bypass tracking and policy comparison is a genuine, defensible systems contribution beyond a basic classifier. |
| **Computer Vision & ML Depth** | **6.5 / 10** | Real TorchXRayVision DenseNet121, coordinate-aligned Grad-CAM, and TTA are solid, but off-the-shelf weights only (no fine-tuning, no calibration, `abs(cam)` caveat). |
| **Explainability** | **6.5 / 10** | Real gradients + original-coordinate mapping, but `np.abs(cam)` mixes positive/negative evidence and lacks mask-overlap validation. |
| **Dataset Quality** | **4.5 / 10** | Real de-identified CXRs, but 0 verified Pneumothorax-positive ground-truth labels and only 8 reference images. |
| **Measurable Results** | **4.0 / 10** | Latency and operational stats are real, but zero classification metrics (AUROC, Sensitivity, Specificity, ECE) are evaluated yet. |
| **User Experience & Demo Readiness** | **8.5 / 10** | Clean clinical workstation UI, dark viewer with zoom/pan/windowing, tooltips, pagination, and one-command startup (`./scripts/run_dev.sh`). |
| **Reproducibility** | **8.5 / 10** | Cross-platform `setup.sh`/`setup.ps1`, `manifest.json` with SHA-256 hashes, CWD-independent `config.py`. |

- **Strongest Genuine Innovation**: Bounded-displacement queue scheduling that mathematically prevents missed positives (false negatives) from indefinite starvation while retaining AI speedups for flagged cases.
- **Biggest Technical Weakness**: **Zero labelled Pneumothorax evaluation data** — we cannot report Sensitivity, Specificity, AUROC, or Calibration Error on real cases yet.
- **What Judges Will Challenge**:
  1. *"Your sample dataset has 0 Pneumothorax labels — how do you know your 0.50 threshold works?"*
  2. *"In Queue Policy, `AI priority` and `VIGIL (limit 2)` show the exact same order on your 14 cases — why?"*
  3. *"Your Grad-CAM uses `abs(cam)` — how do you distinguish regions supporting vs. opposing Pneumothorax?"*
  4. *"Only 8 reference images for distribution shift — isn't that too small?"*

---

## 13. Remaining Development Roadmap

### P0 — Critical (Required for Technical Credibility)
1. **Acquire Labelled Pneumothorax Evaluation Subset** (`data/evaluation/`): Download a small labelled subset (e.g., 50–100 balanced Pneumothorax+ / Pneumothorax- frontal CXRs from SIIM-ACR or CheXpert/NIH) and run `backend/scripts/evaluate_model.py` so **Model Reliability** displays real Sensitivity, Specificity, F1, AUROC, and Confusion Matrix. *(Effort: 2–3 hrs)*
2. **Re-import Live DB Samples for Updated Grad-CAM**: Clear & re-import the 14 samples in `data/database/vigil.db` (or refresh heatmaps) so all `14/14` live DB rows reflect commit `72a1f68` instead of showing `12/14` unavailable. *(Effort: 5 mins)*
3. **Live Browser Visual Verification**: Run `./scripts/run_dev.sh` and manually verify all 4 pages at `1440×900`, `1280×800`, and `390×844` (including upload, heatmap toggle, tooltips, pagination, and review flow). *(Effort: 20 mins)*

### P1 — High Priority (Competitive Differentiation)
4. **Expand Reference Dataset for Shift Monitoring**: Populate `data/reference/` with 100–200 diverse normal/abnormal frontal CXRs so k-NN cosine distance thresholds are statistically meaningful. *(Effort: 1 hr)*
5. **Signed Grad-CAM / Grad-CAM++ Option**: Preserve positive ReLU (`cam > 0`) as primary evidence and only fall back or separately indicate negative-gradient suppression rather than conflating both in `np.abs(cam)`. *(Effort: 1 hr)*
6. **Probability Calibration (Temperature / Platt Scaling)**: Fit calibration on a held-out calibration split and compute ECE + Brier Score. *(Effort: 2 hrs)*
7. **Demonstrate Divergence in Queue Policy**: Ensure the demo cohort includes >= 3 flagged cases (or default `cap = 1` / show `cap = 1` during pitch) so `VIGIL` visibly diverges from `AI priority`. *(Effort: 15 mins)*

### P2 — Differentiators
8. **Dynamic Priority Integration**: Optionally incorporate waiting time and TTA uncertainty (`needs_manual_review`) into `select_next_index()` as documented in early PRD concepts. *(Effort: 2 hrs)*
9. **Frontend Component Tests (Vitest)**: Add automated tests for `WorklistPage`, `StudioPage`, `SimulatorPage`, and `InfoTooltip`. *(Effort: 2 hrs)*

### P3 — Future Scope
10. **DICOM (`pydicom`) Ingestion, Multi-Finding Calibration, and PACS/HL7 Integration**.
