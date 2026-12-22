# Model Record | TorchXRayVision DenseNet121 (CheXpert)

## Checkpoint & Source
- **Package**: `torchxrayvision==1.5.7` (`https://github.com/mlmed/torchxrayvision`, Apache-2.0)
- **Weights ID**: `densenet121-res224-chex`
- **Weights URL**: `https://github.com/mlmed/torchxrayvision/releases/download/v1/chex-densenet121-d121-tw-lr001-rot45-tr15-sc15-seed0-best.pt`
- **Runtime Device**: Apple Silicon `mps` verified (`cuda` and `cpu` fallback supported)

## Trained Labels & Target Findings
The checkpoint outputs 18 CheXpert-aligned labels. VIGIL extracts only trained outputs:
- Primary target: `Pneumothorax` (index 3)
- Secondary trained outputs displayed when available: `Pleural Effusion` (`Effusion`, index 7), `Edema` (index 4), `Lung Opacity` (index 16), `Cardiomegaly` (index 10), `Consolidation` (index 1).

## Preprocessing & Coordinate Mapping
1. Decode PNG/JPEG in grayscale (`L`) with EXIF orientation applied.
2. Center-crop to largest square `(crop_top, crop_left, crop_side)` and resize to `224×224` (bilinear).
3. Normalize `[0, 255]` to `[-1024, 1024]` via `xrv.datasets.normalize(resized, 255)`.
4. Grad-CAM maps `7×7` DenseNet121 final feature-block gradients back into `(crop_top:crop_top+crop_side, crop_left:crop_left+crop_side)` of the original radiograph. The displayed map uses absolute class-contribution magnitude so negative-only maps are not incorrectly reported as unavailable. It shows where contributions are strongest, without distinguishing evidence that raises the target score from evidence that lowers it.

## Score Semantics & Limitations
- Scores are **raw uncalibrated model outputs** in `[0, 1]`, not calibrated clinical probabilities.
- A negative or low Pneumothorax score never rules out pathology or labels an exam as normal.
- **Held-out Evaluation**: Pending. No AUROC, sensitivity, specificity, or calibration error (ECE) is claimed without a separate labelled held-out evaluation set.
- **Distribution Shift**: Experimental k-NN cosine distance (`k=3`) against `8` patient-disjoint frontal reference radiographs (`LOO 95th-pct threshold = 0.3198`).

## Regional model adapters (Phase 4)

- Optional region-specific ResNet18 binary abnormality classifiers and separate anatomy suggestion classifier, supervised training via scripts/train_regional.py. Checkpoints must contain matching metadata and compatible weights; metadata is not independently authenticated.
- No trained regional or anatomy weights bundled; missing/wrong weights remain unavailable. No regional score enters the thoracic queue policy. Raw uncalibrated research scores do not diagnose disease, fracture, or severity.
- Regional inputs: letterboxed 224×224 grayscale converted to RGB and ImageNet normalization; image-level labels required. Validation macro F1 selects checkpoint; test accuracy, macro F1 and binary AUROC reported. Patient-disjoint evaluation and exact duplicate check are enforced; near-duplicate and clinical validation remain to be done.
- MURA is upper-extremity study-level abnormality data, not a universal fracture dataset. See docs/guides/ANATOMY_PHASE4.md for data restrictions, training and verification.
