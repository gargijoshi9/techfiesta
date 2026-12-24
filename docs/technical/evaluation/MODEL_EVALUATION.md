# VIGIL Model Calibration & Held-Out Evaluation Report

**Evaluated at:** 2026-12-23  
**Primary model:** `densenet121-res224-chex` (CheXpert-trained)  
**Secondary model (exploratory):** `resnet50-res512-all` (trained on multi-dataset including NIH ChestX-ray8)  
**Dataset:** NIH ChestX-ray14 (`BahaaEldin0/NIH-Chest-Xray-14`), patient-disjoint frontal PA/AP splits  

> [!IMPORTANT]
> **Research & Dataset Limitations**
> - **Enriched prevalence:** Calibration (`200` images, `38` positive = `19.0%`), held-out evaluation (`500` images, `94` positive = `18.8%`), and demonstration (`40` images, `8` positive = `20.0%`) were selectively sampled. Calibrated probabilities reflect this ~19% cohort prevalence and **do not** represent general clinical prevalence.
> - **Label quality:** NIH ChestX-ray14 labels are NLP report-derived rather than independently adjudicated clinical ground truth.
> - **Training overlap:** `densenet121-res224-chex` is trained on CheXpert (external to NIH), whereas `resnet50-res512-all` includes NIH ChestX-ray8 in its training mixture; ResNet50 metrics are therefore reported as **exploratory**.
> - **Live behaviour unchanged:** Platt calibration and experimental thresholds are saved as versioned artifacts (`data/artifacts/calibration/calibration_v1.json`) and have **not** replaced the live queue threshold (`0.50` `op_norm`).

---

## 1. Calibration Development (n = 200, 38 Pos / 162 Neg)

Using pre-normalization raw logits and 5-fold stratified cross-validation on the `200`-image calibration split:

| Model | Method | CV NLL | CV Brier | CV ECE | CV AUROC |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `densenet121-res224-chex` | Uncalibrated sigmoid | 0.6605 | 0.1703 | 0.1591 | 0.7164 |
| `densenet121-res224-chex` | Temperature scaling | 0.4477 | 0.1416 | 0.0272 | 0.7151 |
| `densenet121-res224-chex` | **Platt scaling (selected)** | **0.4379** | **0.1377** | 0.0501 | 0.7152 |
| `resnet50-res512-all` | Uncalibrated sigmoid | 0.4366 | 0.1304 | 0.1228 | 0.8973 |
| `resnet50-res512-all` | Temperature scaling | 0.3515 | 0.1123 | 0.0786 | 0.8852 |
| `resnet50-res512-all` | **Platt scaling (selected)** | **0.3241** | **0.1001** | **0.0613** | 0.8845 |

- **DenseNet121 Platt parameters:** `coef = 0.741584`, `intercept = 1.337465`.
- **ResNet50 Platt parameters:** `coef = 0.964253`, `intercept = 1.768146`.
- **Selected out-of-fold (OOF) experimental thresholds (DenseNet121 calibrated):**
  - Youden's J (and >=90% sensitivity target): `0.1217` (OOF Sens `92.1%`, Spec `42.6%`, `93` FP)
  - Max F1: `0.1357` (OOF Sens `84.2%`, Spec `50.0%`, `81` FP)
  - >=95% sensitivity target: `0.0807` (OOF Sens `97.4%`, Spec `23.5%`, `124` FP)

---

## 2. Held-Out Evaluation Results (n = 500, 94 Pos / 406 Neg)

All `500` held-out images completed inference (`failed_inference_count = 0`) on `mps`.

| Configuration | Threshold | Sens (95% CI) | Spec (95% CI) | Prec | F1 | AUROC (95% CI) | AUPRC | Brier | ECE |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **DenseNet121 `op_norm` (Live Baseline)** | `0.5000` | 0.4043 (0.3131–0.5091) | 0.8645 (0.8313–0.8971) | 0.4086 | 0.4064 | 0.7288 (0.6743–0.7854) | 0.4347 | 0.1430 | 0.0558 |
| DenseNet121 raw sigmoid | `0.5000` | 0.0000 | 1.0000 | 0.0000 | 0.0000 | 0.7288 | 0.4347 | 0.1691 | 0.1574 |
| DenseNet121 Platt calibrated | `0.5000` | 0.0532 (0.0115–0.1023) | 0.9951 (0.9876–1.0000) | 0.7143 | 0.0990 | 0.7288 | 0.4347 | **0.1347** | **0.0279** |
| **DenseNet121 Platt (Youden / 90% target)** | `0.1217` | **0.8404** (0.7647–0.9157) | 0.4384 (0.3910–0.4862) | 0.2573 | 0.3940 | 0.7288 | 0.4347 | **0.1347** | **0.0279** |
| DenseNet121 Platt (Max-F1) | `0.1357` | 0.8298 (0.7527–0.9082) | 0.4926 (0.4453–0.5412) | 0.2746 | 0.4127 | 0.7288 | 0.4347 | **0.1347** | **0.0279** |
| ResNet50 `op_norm` (Exploratory) | `0.5000` | 0.1383 (0.0723–0.2136) | 0.9975 (0.9923–1.0000) | 0.9286 | 0.2407 | 0.8733 (0.8320–0.9092) | 0.6724 | 0.1281 | 0.1220 |
| ResNet50 Platt (Exploratory Youden) | `0.1299` | 0.8511 (0.7742–0.9184) | 0.7167 (0.6675–0.7583) | 0.4103 | 0.5536 | 0.8733 | 0.6724 | 0.0972 | 0.0185 |

- **Latency (`mps`):** DenseNet121 median `18.7 ms` (mean `53.68 ms`, p95 `221.0 ms`); ResNet50 mean `106.75 ms` (p95 `266.85 ms`).
- **Confusion Matrix (DenseNet121 Platt @ `0.1217`):** `TP = 79`, `FN = 15`, `FP = 228`, `TN = 178`.
- **Confusion Matrix (Live Baseline `op_norm` @ `0.50`):** `TP = 38`, `FN = 56`, `FP = 55`, `TN = 351`.
- **Key finding:** Platt scaling leaves rank discrimination (`AUROC = 0.7288`) unchanged while reducing DenseNet121 Expected Calibration Error from `0.0558` (`op_norm`) / `0.1574` (raw sigmoid) to `0.0279`.

---

## 3. Cross-Model Agreement Analysis (n = 500)

| Strategy | Manual Review Rate | Eligible Promotions | Positives Blocked | Negatives Promoted | Cohort Eligible Sens |
| :--- | :---: | :---: | :---: | :---: | :---: |
| 1. Global 3-finding raw gate (live) | 76.4% (`382/500`) | 0 (`0.0%`) | 38 | 0 | 0.0% |
| 2. Pneumothorax-only raw gate | 31.8% (`159/500`) | 4 (`0.8%`) | 34 | 0 | 4.3% |
| 3. Independently calibrated Pneumothorax gate | 52.6% (`263/500`) | 96 (`19.2%`) | 45 | 62 | 36.2% |
| 4. Primary-model-only (calibrated Youden) | 0.0% (`0/500`) | 307 (`61.4%`) | 0 | 228 | 84.0% |

The live 3-finding raw `op_norm` agreement gate blocks **100% (`38/38`)** of true positive detections on the held-out set because `densenet121-res224-chex` and `resnet50-res512-all` operate on incompatible raw `op_norm` scales and disagree on unrelated findings (edema/effusion).

---

## 4. Isolated Demonstration Queue Validation (n = 40 Real CXRs, 8 Pos / 32 Neg)

Executed via `backend/scripts/demonstrate_queue_policies.py` in an isolated temporary SQLite database (no Neon changes):

- **Live Global 3-Finding Gate:** `flagged_eligible = 0`, `manual_review = 35`.
  - `FIFO`, `AI Priority`, and `VIGIL` produce **identical** orderings (`max_bypasses = 0`, `mean_pos_rank = 23.62`, positive ranks `[1, 13, 19, 21, 29, 31, 36, 39]`).
- **Experimental Pneumothorax-Only Gate:** `flagged_eligible = 1`, `pneumo_disagree = 16`.
  - `AI Priority` and `VIGIL` promote the eligible positive case from rank `19` to rank `2` (`max_bypasses = 1`, `mean_pos_rank = 21.5`, positive ranks `[1, 2, 14, 20, 29, 31, 36, 39]`).

---

## 5. Generated Evaluation Artifacts

- `docs/technical/evaluation/evaluation_metrics.json`
- `docs/technical/evaluation/calibration_metrics.json`
- `docs/technical/evaluation/model_comparison.csv`
- `docs/technical/evaluation/threshold_comparison.csv`
- `docs/technical/evaluation/roc_curve.png`
- `docs/technical/evaluation/precision_recall_curve.png`
- `docs/technical/evaluation/confusion_matrix.png`
- `docs/technical/evaluation/calibration_curve.png`
- `docs/technical/evaluation/score_distribution.png`
- `docs/technical/evaluation/threshold_tradeoff.png`
- `docs/technical/evaluation/model_comparison.png`
