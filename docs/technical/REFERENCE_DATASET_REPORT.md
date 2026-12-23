# Reference Dataset & Distribution Shift Report (Phase 1)

**Date**: 2026-12-23  
**Script**: `backend/scripts/build_reference_dataset.py`  
**Baseline Embeddings (Preserved)**: `data/reference/reference_embeddings.npz` (`n = 8`)  
**Versioned Embeddings (New)**: `data/reference_v2/reference_embeddings_v2.npz` (`n = 100`)

---

## 1. Dataset Composition & Quality Filtering
- **Source**: `ieee8023/covid-chestxray-dataset` (`metadata.csv`), filtered strictly to `modality == X-RAY` and frontal views (`PA` / `AP`).
- **Patient-Disjoint Separation**: Excluded all `original_id` filenames, `sha256` hashes, and `patientid` values present in `data/samples/` and `data/reference/`.
- **Quality & Artifact Filtering**: Excluded multi-panel figures (`aspect > 1.75`), low-resolution (`min(w, h) < 224`), low-contrast (`std < 12.0`), and duplicate images (`100` kept, `0` rejected among the first 100 eligible patient-disjoint frontal candidates).
- **Manifest**: Stored in `data/reference_v2/manifest.json` with `filename`, `source_url`, `patient_id`, `view`, `ground_truth_label`, `license`, `sha256`, `width`, `height`, and `split = "reference_v2"`.

---

## 2. Baseline (`v1`, `n=8`) vs. Expanded (`v2`, `n=100`) Comparison

| Metric | Baseline `v1` (`n = 8`) | Expanded `v2` (`n = 100`) |
|---|---|---|
| **Embedding Model** | `densenet121-res224-chex` (1024-d, L2-normalized) | `densenet121-res224-chex` (1024-d, L2-normalized) |
| **k-NN Metric** | Mean cosine distance (`k = 3`) | Mean cosine distance (`k = 3`) |
| **LOO 95th-pct Threshold** | `0.3198` | `0.1601` (`min=0.0299, median=0.0791, max=0.2445`) |
| **Threshold Stability (50-sample bootstrap)** | Not feasible (`n=8`) | `mean = 0.1947`, `std = 0.0298` |
| **Sample Warning Rate (on 14 samples)** | `4 / 14` | `2 / 14` |

### Sample-Level Shift Behaviour
- Under `v2`, single-panel frontal CXRs that previously triggered false-positive unfamiliarity warnings against the 8-image baseline (`ieee_ARDSSevere.png`: `0.3285 → 0.1060`; `ieee_SARS-...-Fig8a-day0.jpeg`: `0.4948 → 0.0816`; `ieee_SARS-...-Fig7a-day5.jpeg`: `0.4215 → 0.0678`) fell cleanly within the reference distribution (`<= 0.1601`).
- The `2563×1148` multi-panel journal figure (`ieee_1-s2.0-S0140673620303706-fx1_lrg.jpg`, `d = 0.2267`) remained flagged as unfamiliar.
- **Limitation**: `v2` is still drawn from a single COVID-era repository (`ieee8023`) and has not yet been externally validated on a multi-site OOD benchmark (e.g., CheXpert + non-CXR + paediatric datasets). It cannot be claimed as clinically validated OOD detection.
