# Model Agreement & Inference Audit (Phase 1)

**Date**: 2026-12-23  
**Diagnostic Script**: `backend/scripts/diagnose_model_agreement.py`  
**Diagnostic CSV**: `docs/technical/model_agreement_diagnostics.csv`  
**Installed Library**: `torchxrayvision==1.5.7`

---

## 1. Model Verification (`densenet121-res224-chex` vs `resnet50-res512-all`)

| Property | Primary Model (`densenet121-res224-chex`) | Secondary Model (`resnet50-res512-all`) |
|---|---|---|
| **Architecture** | `xrv.models.DenseNet` | `xrv.models.ResNet` |
| **Weights File** | `chex-densenet121-d121-tw-lr001-rot45-tr15-sc15-seed0-best.pt` | `pc-nih-rsna-siim-vin-resnet50-test512-e400-state.pt` |
| **Training Datasets** | CheXpert (Stanford) | PadChest, NIH ChestX-ray8, RSNA, SIIM, VinDr |
| **Input Resolution** | `224 × 224` (square center-crop, grayscale `[-1024, 1024]`) | `512 × 512` (square center-crop, grayscale `[-1024, 1024]`) |
| **Output Activation** | `sigmoid(logit)` → `op_norm(prob, op_threshs)` | `sigmoid(logit)` → `op_norm(prob, op_threshs)` (`apply_sigmoid=False`, `op_threshs is not None`) |
| **Double Sigmoid?** | **No** (applied once inside `forward()`) | **No** (applied once inside `forward()`) |
| **Pneumothorax `op_thresh`** | **`0.0531`** | **`0.5072`** |
| **Effusion `op_thresh`** | **`0.2721`** | **`0.5186`** |
| **Edema `op_thresh`** | **`0.1435`** | **`0.5025`** |

### Root Cause of Excessive Disagreement (12 / 14 Cases)
1. **Incompatible `op_norm` Scaling Between Checkpoints**:
   - TorchXRayVision's `op_norm()` maps `[0, op_thresh]` → `[0, 0.50]` and `[op_thresh, 1]` → `[0.50, 1.0]`.
   - Because `densenet121-res224-chex` has very low `op_threshs` (`0.0531` for Pneumothorax, `0.1435` for Edema, `0.2721` for Effusion), small raw sigmoids are stretched **3.5×–9.4× upward** (e.g., `ieee_ARDSSevere.png`: raw Pneumothorax sigmoid `0.0643` → `0.5059`; `xrv_00000001_000.png`: raw Edema sigmoid `0.2491` → `0.5616`).
   - Conversely, `resnet50-res512-all` has `op_threshs` near `0.50` (`0.5072`, `0.5025`, `0.5186`), so its raw sigmoids (`0.0000`–`0.0511` for Pneumothorax) are scaled `~0.98×` and remain near zero.
   - **Neither model has an indexing bug, preprocessing bug, or double-sigmoid bug.** Both checkpoints produce valid outputs on their respective operating scales, which are **not** directly comparable calibrated probabilities.
2. **Overly Broad Global Disagreement Gate (`model_agreement.py`)**:
   - `build_model_evidence()` checks all 3 findings (`Pneumothorax`, `Pleural Effusion`, `Edema`) and places any disagreement into `review_reasons`, which sets `needs_manual_review = True` and blocks routine **Pneumothorax** promotion.
   - Across the 14 sample radiographs:
     - **Global agreement (all 3 findings)**: **2 / 14** (`xrv_00027426_000.png`, `ieee_SARS-...-day7.jpeg`).
     - **Pneumothorax-only agreement**: **10 / 14** (`8` cases that agreed on Pneumothorax were blocked solely by `Edema` or `Pleural Effusion` disagreement).
3. **Why `EX-0022` and `EX-0029` Disagreed on Pneumothorax**:
   - `EX-0022` (`ieee_ARDSSevere.png`, severe ARDS): DenseNet logit `-2.6777` (sig `0.0643` → `0.5059`) vs ResNet50 logit `-9.4344` (sig `0.0001` → `0.0001`).
   - `EX-0029` (`ieee_1-s2.0-S0140673620303706-fx1_lrg.jpg`, `2563×1148` multi-panel figure): DenseNet logit `-1.4479` (sig `0.1903` → `0.5724`) vs ResNet50 logit `-24.0343` (sig `0.0000` → `0.0000`).

---

## 2. Manual-Review Gating Separation (Experimental vs Live)

`backend/app/ml/model_agreement.py` now separates 7 distinct reliability flags via `classify_reliability_gates()`:
- `image_quality_issue`
- `region_ineligible`
- `distribution_unfamiliar`
- `missing_prediction_evidence`
- `pneumothorax_disagreement`
- `other_pathology_disagreement`
- `clinician_requested_review`

And provides `experimental_finding_specific_eligible()` (not activated in the live scheduler):
- **Live global gate**: `2 / 14` pass agreement (`0 / 14` eligible for Pneumothorax promotion).
- **Experimental Pneumothorax-specific gate**: `10 / 14` pass Pneumothorax agreement, while `EX-0022` and `EX-0029` still remain blocked (`0 / 14` eligible for promotion) because both also have `pneumothorax_disagreement` and `distribution_unfamiliar`.
- **Conclusion**: The global gate is overly restrictive for *unrelated* findings (`Edema`/`Effusion` blocking Pneumothorax on 8 low-score cases), **and** even under the finding-specific gate, `EX-0022` and `EX-0029` are still legitimately gated for manual review.
