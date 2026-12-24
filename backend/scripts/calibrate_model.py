"""
Independently calibrate DenseNet121 and ResNet50 for Pneumothorax using
Platt scaling (compared against uncalibrated sigmoid and temperature scaling
via 5-fold stratified CV) strictly on the 200-image calibration split.

Never accesses evaluation or demonstration splits.
"""
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from sklearn.model_selection import StratifiedKFold

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import REPO_ROOT, settings
from app.ml.calibration import (
    apply_calibration,
    compute_classification_metrics,
    fit_platt_scaling,
    fit_temperature_scaling,
    stable_sigmoid,
)


def _select_thresholds_oof(y: np.ndarray, probs: np.ndarray) -> dict[str, dict]:
    candidates = np.unique(np.round(probs, 4))
    best_f1 = {"threshold": 0.5, "f1": -1.0}
    best_youden = {"threshold": 0.5, "j": -1.0}
    best_s90 = None
    best_s95 = None

    for th in candidates:
        pred = (probs >= th).astype(int)
        tp = int(np.sum((pred == 1) & (y == 1)))
        fn = int(np.sum((pred == 0) & (y == 1)))
        tn = int(np.sum((pred == 0) & (y == 0)))
        fp = int(np.sum((pred == 1) & (y == 0)))
        sens = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        spec = tn / (tn + fp) if (tn + fp) > 0 else 0.0
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        f1 = (2 * prec * sens / (prec + sens)) if (prec + sens) > 0 else 0.0
        j = sens + spec - 1.0

        if f1 > best_f1["f1"]:
            best_f1 = {"threshold": float(th), "f1": round(f1, 4), "sens": round(sens, 4), "spec": round(spec, 4), "fp": fp}
        if j > best_youden["j"]:
            best_youden = {"threshold": float(th), "j": round(j, 4), "sens": round(sens, 4), "spec": round(spec, 4), "fp": fp}
        if sens >= 0.90 and (best_s90 is None or spec > best_s90["spec"]):
            best_s90 = {"threshold": float(th), "sens": round(sens, 4), "spec": round(spec, 4), "fp": fp}
        if sens >= 0.95 and (best_s95 is None or spec > best_s95["spec"]):
            best_s95 = {"threshold": float(th), "sens": round(sens, 4), "spec": round(spec, 4), "fp": fp}

    return {
        "max_f1": best_f1,
        "youden_j": best_youden,
        "sens_90": best_s90 or {"threshold": float(candidates.min()), "note": "Target not met"},
        "sens_95": best_s95 or {"threshold": float(candidates.min()), "note": "Target not met"},
    }


def _cv_platt_and_compare(logits: np.ndarray, y: np.ndarray, seed: int = 2027) -> tuple[dict, dict, np.ndarray]:
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
    oof = {
        "uncalibrated_sigmoid": np.zeros_like(logits),
        "temperature_scaling": np.zeros_like(logits),
        "platt_scaling": np.zeros_like(logits),
    }

    for tr_idx, va_idx in skf.split(logits, y):
        tr_l, tr_y = logits[tr_idx], y[tr_idx]
        va_l = logits[va_idx]
        oof["uncalibrated_sigmoid"][va_idx] = stable_sigmoid(va_l)
        t_art = fit_temperature_scaling(tr_l, tr_y)
        oof["temperature_scaling"][va_idx] = apply_calibration(va_l, t_art)
        p_art = fit_platt_scaling(tr_l, tr_y)
        oof["platt_scaling"][va_idx] = apply_calibration(va_l, p_art)

    cv_summary = {}
    for name, probs in oof.items():
        m = compute_classification_metrics(y, probs, threshold=0.50)
        cv_summary[name] = {
            "nll": m["nll"],
            "brier_score": m["brier_score"],
            "ece": m["ece"],
            "auroc": m["auroc"],
        }

    # Refit Platt scaling on complete 200-image calibration split per Phase 1 spec
    platt_art = fit_platt_scaling(logits, y)
    return cv_summary, platt_art, oof["platt_scaling"]


def main() -> None:
    art_dir = settings.VIGIL_DATA_DIR / "artifacts" / "calibration"
    cache_path = art_dir / "cache_calibration.csv"
    if not cache_path.exists():
        raise FileNotFoundError(f"Missing {cache_path}. Run run_batch_inference.py --split calibration first.")

    with cache_path.open("r", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["status"] == "available"]

    y = np.array([int(r["pneumothorax_binary"]) for r in rows], dtype=int)
    dn_logits = np.array([float(r["dn_pneumo_logit"]) for r in rows], dtype=np.float64)
    dn_op = np.array([float(r["dn_pneumo_op_norm"]) for r in rows], dtype=np.float64)
    rn_logits = np.array([float(r["rn_pneumo_logit"]) for r in rows], dtype=np.float64)

    dn_baseline_cal = compute_classification_metrics(y, dn_op, threshold=0.50)
    dn_cv, dn_platt, dn_oof = _cv_platt_and_compare(dn_logits, y)
    rn_cv, rn_platt, rn_oof = _cv_platt_and_compare(rn_logits, y)

    dn_thresholds = _select_thresholds_oof(y, dn_oof)
    rn_thresholds = _select_thresholds_oof(y, rn_oof)

    artifact = {
        "version": "calibration_v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "calibration_sample_count": int(len(y)),
        "calibration_positive_count": int(np.sum(y == 1)),
        "calibration_prevalence": round(float(np.mean(y)), 4),
        "note": "Platt scaling fitted strictly on 200-image NIH ChestX-ray14 calibration split (19.0% pos).",
        "models": {
            "densenet121-res224-chex": {
                "selected_method": "platt_scaling",
                "artifact": dn_platt,
                "cv_summary": dn_cv,
                "experimental_thresholds_oof": dn_thresholds,
            },
            "resnet50-res512-all": {
                "selected_method": "platt_scaling",
                "artifact": rn_platt,
                "cv_summary": rn_cv,
                "experimental_thresholds_oof": rn_thresholds,
            },
        },
        "densenet_baseline_op_norm_calibration": dn_baseline_cal,
    }

    (art_dir / "calibration_v1.json").write_text(json.dumps(artifact, indent=2), encoding="utf-8")
    eval_docs_dir = REPO_ROOT / "docs" / "technical" / "evaluation"
    eval_docs_dir.mkdir(parents=True, exist_ok=True)
    (eval_docs_dir / "calibration_metrics.json").write_text(json.dumps(artifact, indent=2), encoding="utf-8")

    print("Calibration complete (200-case calibration split):")
    print(f"  DenseNet121 op_norm>=0.50: sens={dn_baseline_cal['sensitivity']}, spec={dn_baseline_cal['specificity']}, AUROC={dn_baseline_cal['auroc']}")
    print(f"  DenseNet121 Platt: {dn_platt} | CV={dn_cv['platt_scaling']}")
    print(f"  DenseNet121 OOF thresholds: {dn_thresholds}")
    print(f"  ResNet50 Platt: {rn_platt} | CV={rn_cv['platt_scaling']}")


if __name__ == "__main__":
    main()
